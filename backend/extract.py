# Распознавание речи из MP3 и MP4 при помощи faster-whisper.

import os
import tempfile
from functools import lru_cache
from faster_whisper import WhisperModel


@lru_cache(maxsize=1)
def get_model():
    model_name = os.getenv("WHISPER_MODEL", "small")
    device = os.getenv("WHISPER_DEVICE", "cpu")
    compute_type = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

    try:
        return WhisperModel(
            model_name,
            device=device,
            compute_type=compute_type
        )
    except Exception as error:
        raise RuntimeError(
            "Не удалось загрузить Whisper. Проверьте подключение к интернету "
            "при первом запуске и настройки WHISPER_MODEL. "
            f"Подробности: {error}"
        )


def transcribe_audio(filename: str, data: bytes) -> tuple[str, str]:
    """
    Сохраняет загруженный файл во временную папку и распознаёт его речь.
    faster-whisper читает аудиодорожку как из MP3, так и из MP4.
    Возвращает полный текст и определённый язык.
    """
    extension = os.path.splitext(filename)[1].lower()
    if extension not in {".mp3", ".mp4"}:
        raise ValueError("Поддерживаются только MP3 и MP4.")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
            temp_file.write(data)
            temp_path = temp_file.name

        model = get_model()
        segments, info = model.transcribe(
            temp_path,
            language=None,       # автоматическое определение языка
            beam_size=5,
            vad_filter=True      # помогает убрать длинные участки тишины
        )

        text_parts = []
        for segment in segments:
            part = segment.text.strip()
            if part:
                text_parts.append(part)

        full_text = " ".join(text_parts)
        language = info.language or "не определён"
        return full_text, language

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
