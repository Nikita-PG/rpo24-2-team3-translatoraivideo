# Основной файл сайта: загрузка аудио/видео и вывод распознанного текста.

import os
from fastapi import FastAPI, File, Request, UploadFile, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from backend import extract, llm, storage

app = FastAPI(title="Свод — распознавание аудио")
templates = Jinja2Templates(directory="frontend/templates")

ALLOWED_EXTENSIONS = {".mp3", ".mp4"}
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500 МБ


def check_file(filename: str | None):
    if not filename:
        raise HTTPException(status_code=400, detail="Не удалось определить имя файла.")
    extension = os.path.splitext(filename)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Поддерживаются только файлы MP3 и MP4."
        )


async def process_upload(file: UploadFile):
    check_file(file.filename)
    data = await file.read()

    if not data:
        raise HTTPException(status_code=400, detail="Файл пустой.")
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="Файл слишком большой. Максимум — 500 МБ.")

    try:
        # Распознавание запускаем отдельно, чтобы не блокировать обработку запросов сайтом.
        transcript, language = await run_in_threadpool(
            extract.transcribe_audio, file.filename, data
        )
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error))
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Не удалось распознать аудио. Проверьте файл и установку зависимостей. Подробности: {error}"
        )

    if not transcript.strip():
        raise HTTPException(
            status_code=422,
            detail="В аудиодорожке не удалось обнаружить речь."
        )

    # Ollama используется для дополнительной обработки текста.
    summary = await run_in_threadpool(llm.summarize, transcript)
    doc = storage.save(file.filename, transcript, language, summary)
    return doc


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {"documents": storage.list_all(), "last": None, "error": None}
    )


@app.post("/upload", response_class=HTMLResponse)
async def upload(request: Request, file: UploadFile = File(...)):
    try:
        doc = await process_upload(file)
        return templates.TemplateResponse(
            request,
            "index.html",
            {"documents": storage.list_all(), "last": doc, "error": None}
        )
    except HTTPException as error:
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "documents": storage.list_all(),
                "last": None,
                "error": error.detail
            },
            status_code=error.status_code
        )


@app.post("/api/summarize")
async def api_summarize(file: UploadFile = File(...)):
    """API: принимает MP3/MP4 и возвращает распознанный текст в JSON."""
    return await process_upload(file)
