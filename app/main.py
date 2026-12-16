# Основной файл сайта DuT: загрузка аудио/видео и отслеживание этапов обработки.

import os
import time
import uuid
import asyncio
from datetime import datetime
from fastapi import FastAPI, File, Form, Request, UploadFile, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from backend import extract, llm, storage, translate, tts

app = FastAPI(title="DuT — распознавание аудио и видео")
templates = Jinja2Templates(directory="frontend/templates")

ALLOWED_EXTENSIONS = {".mp3", ".mp4"}
MAX_FILE_SIZE = 500 * 1024 * 1024
jobs: dict[str, dict] = {}


def check_file(filename: str | None):
    if not filename:
        raise HTTPException(status_code=400, detail="Не удалось определить имя файла.")
    if os.path.splitext(filename)[1].lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Поддерживаются только файлы MP3 и MP4.")


def update_job(job_id: str, **values):
    if job_id in jobs:
        jobs[job_id].update(values)


async def run_job(job_id: str, dialog_id: str, filename: str, data: bytes):
    started = time.monotonic()
    try:
        update_job(job_id, stage="Загрузка модели Whisper", detail="Подготовка модели распознавания", progress=8)
        def on_progress(stage, detail, progress):
            update_job(job_id, stage=stage, detail=detail, progress=progress)

        transcript, language = await run_in_threadpool(
            extract.transcribe_audio, filename, data, on_progress
        )
        if not transcript.strip():
            raise ValueError("В аудиодорожке не удалось обнаружить речь.")

        # Перевод: русский -> английский, английский (и другие языки) -> русский.
        target = translate.target_for(language)
        extra = {"target_language": target}
        update_job(job_id, stage="Перевод текста", detail="ИИ переводит расшифровку", progress=85)
        translation = ""
        try:
            translation = await run_in_threadpool(
                translate.translate_text, transcript, language,
                lambda detail, percent: update_job(job_id, stage="Перевод текста", detail=detail, progress=percent)
            )
            extra["translation"] = translation
        except Exception as error:
            extra["translation_error"] = str(error)

        # Озвучка перевода. Ошибка озвучки не мешает показать текст.
        if translation:
            update_job(job_id, stage="Озвучивание перевода", detail="Создаём аудио с переводом", progress=91)
            try:
                audio_name, audio_note = await run_in_threadpool(tts.synthesize, translation, target)
                extra["audio_url"] = f"/api/audio/{audio_name}"
                extra["audio_note"] = audio_note
            except Exception as error:
                extra["audio_error"] = str(error)

        update_job(job_id, stage="Создание краткого содержания", detail="ИИ анализирует распознанный текст", progress=96)
        summary = await run_in_threadpool(llm.summarize, transcript)
        elapsed = round(time.monotonic() - started, 1)
        doc = storage.save(filename, transcript, language, summary, processing_time=elapsed, dialog_id=dialog_id, **extra)
        update_job(job_id, status="done", stage="Готово", detail="Обработка завершена", progress=100,
                   result=doc, elapsed=elapsed)
    except Exception as error:
        elapsed = round(time.monotonic() - started, 1)
        update_job(job_id, status="error", stage="Ошибка", detail=str(error), elapsed=elapsed)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html", {"documents": storage.list_all()})


@app.get("/api/dialogs")
def get_dialogs():
    return storage.list_dialogs()


@app.post("/api/dialogs")
def new_dialog():
    return storage.create_dialog()


@app.delete("/api/dialogs/{dialog_id}")
def remove_dialog(dialog_id: str):
    if not storage.delete_dialog(dialog_id):
        raise HTTPException(status_code=404, detail="Диалог не найден.")
    return {"ok": True}


@app.post("/api/jobs")
async def create_job(file: UploadFile = File(...), dialog_id: str = Form(...)):
    check_file(file.filename)
    if not storage.dialog_exists(dialog_id):
        raise HTTPException(status_code=404, detail="Диалог не найден. Обновите страницу.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Файл пустой.")
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="Файл слишком большой. Максимум — 500 МБ.")
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "status": "processing", "stage": "Файл загружен", "detail": "Ожидание обработки",
        "progress": 3, "upload_done": True, "created_at": datetime.now().isoformat()
    }
    asyncio.create_task(run_job(job_id, dialog_id, file.filename, data))
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    return job


@app.get("/api/audio/{name}")
def get_audio(name: str):
    path = tts.audio_path(name)
    if not path:
        raise HTTPException(status_code=404, detail="Аудио не найдено.")
    return FileResponse(path, media_type="audio/mpeg", filename="perevod.mp3")


@app.get("/api/documents")
def documents():
    return storage.list_all()
