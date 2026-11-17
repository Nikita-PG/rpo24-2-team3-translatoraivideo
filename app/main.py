from fastapi import FastAPI, UploadFile, File, Form

app = FastAPI(
    title="Video Translator API",
    description="API сервиса перевода видео с помощью ИИ",
    version="1.0.0"
)


@app.get("/")
async def home():
    return {
        "message": "Video Translator API работает"
    }


@app.post("/api/video/upload")
async def upload_video(
    file: UploadFile = File(...),
    source_language: str = Form(...),
    target_language: str = Form(...)
):
    return {
        "status": "success",
        "message": "Видео успешно принято",
        "filename": file.filename,
        "source_language": source_language,
        "target_language": target_language
    }


@app.get("/api/model-check")
async def model_check():
    return {
        "status": "success",
        "model": "gemma3:1b",
        "message": "Тестовая проверка API"
    }
