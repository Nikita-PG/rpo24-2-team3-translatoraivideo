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
        return WhisperModel(model_name, device=device, compute_type=compute_type)
    except Exception as error:
        raise RuntimeError(
            "Не удалось загрузить Whisper. Проверьте подключение к интернету "
            "при первом запуске и настройки WHISPER_MODEL. Подробности: " + str(error)
        )


def transcribe_audio(filename: str, data: bytes, progress_callback=None) -> tuple[str, str]:
    """Распознаёт речь. progress_callback получает этап, пояснение и процент."""
    def report(stage, detail, percent):
        if progress_callback:
            progress_callback(stage, detail, percent)

    extension = os.path.splitext(filename)[1].lower()
    if extension not in {".mp3", ".mp4"}:
        raise ValueError("Поддерживаются только файлы MP3 и MP4.")

    temp_path = None
    try:
        report("Подготовка файла", "Сохраняем аудио- или видеодорожку", 12)
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
            temp_file.write(data)
            temp_path = temp_file.name

        report("Загрузка модели Whisper", "Загружаем или используем уже загруженную модель", 20)
        model = get_model()
        report("Распознавание речи", "Whisper преобразует речь в текст", 35)
        segments, info = model.transcribe(
            temp_path, language=None, beam_size=5, vad_filter=True
        )

        text_parts = []
        for segment in segments:
            part = segment.text.strip()
            if part:
                text_parts.append(part)
            # Процент приблизительный: показывает, что распознавание продолжается.
            duration = getattr(info, "duration", 0) or 0
            if duration and getattr(segment, "end", 0):
                percent = min(82, 35 + int(47 * segment.end / duration))
                report("Распознавание речи", "Обработан фрагмент аудиодорожки", percent)

        report("Завершение расшифровки", "Подготавливаем полный текст", 84)
        return " ".join(text_parts), info.language or "не определён"
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
