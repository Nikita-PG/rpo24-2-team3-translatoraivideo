# Озвучка перевода через edge-tts (нейронные голоса Microsoft Edge, нужен интернет).

import asyncio
import os
import re
import time
import uuid

import edge_tts

from backend.translate import split_text

AUDIO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "audio_cache")
VOICES = {
    "ru": os.getenv("TTS_VOICE_RU", "ru-RU-SvetlanaNeural"),
    "en": os.getenv("TTS_VOICE_EN", "en-US-AriaNeural"),
}
# Запасные голоса: если основной перегружен на стороне сервиса, пробуем следующий.
FALLBACK_VOICES = {
    "ru": ["ru-RU-DmitryNeural"],
    "en": ["en-US-GuyNeural", "en-GB-SoniaNeural"],
}
CHUNK_CHARS = 1000   # небольшие куски реже обрываются сервисом
CHUNK_ATTEMPTS = 3   # попыток на один кусок
# Ограничение на длину озвучиваемого текста, чтобы длинное видео не озвучивалось часами.
MAX_CHARS = int(os.getenv("TTS_MAX_CHARS", "30000"))
NAME_RE = re.compile(r"^[0-9a-f\-]{36}\.mp3$")

os.makedirs(AUDIO_DIR, exist_ok=True)


def cleanup_old(days: int = 7):
    """Удаляет озвучки старше нескольких дней."""
    limit = time.time() - days * 86400
    for name in os.listdir(AUDIO_DIR):
        path = os.path.join(AUDIO_DIR, name)
        if NAME_RE.match(name) and os.path.getmtime(path) < limit:
            os.remove(path)


def audio_path(name: str) -> str | None:
    if not NAME_RE.match(name):
        return None
    path = os.path.join(AUDIO_DIR, name)
    return path if os.path.exists(path) else None


async def _chunk_audio(chunk: str, voice: str) -> bytes:
    """Озвучивает один кусок текста; при обрыве соединения повторяет с паузой."""
    for attempt in range(1, CHUNK_ATTEMPTS + 1):
        data = bytearray()
        try:
            async for message in edge_tts.Communicate(chunk, voice).stream():
                if message["type"] == "audio":
                    data.extend(message["data"])
            if not data:
                raise RuntimeError("сервис озвучки вернул пустой ответ")
            return bytes(data)
        except Exception:
            if attempt == CHUNK_ATTEMPTS:
                raise
            await asyncio.sleep(2 * attempt)


async def _synthesize(chunks: list[str], voice: str, path: str):
    parts = []
    for chunk in chunks:
        parts.append(await _chunk_audio(chunk, voice))
        await asyncio.sleep(0.4)  # небольшая пауза, чтобы не упереться в ограничение частоты запросов
    with open(path, "wb") as file:
        for part in parts:
            file.write(part)


def synthesize(text: str, lang: str) -> tuple[str, str]:
    """Озвучивает текст. Возвращает (имя mp3-файла, примечание)."""
    note = ""
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS]
        note = "Текст очень длинный, поэтому озвучена только его первая часть."
    primary = VOICES.get(lang, VOICES["ru"])
    voices = [primary] + [v for v in FALLBACK_VOICES.get(lang, []) if v != primary]
    chunks = split_text(text, CHUNK_CHARS)
    name = f"{uuid.uuid4()}.mp3"
    path = os.path.join(AUDIO_DIR, name)
    last_error = None
    for voice in voices:
        try:
            asyncio.run(_synthesize(chunks, voice, path))
            if os.path.getsize(path) == 0:
                raise RuntimeError("сервис озвучки вернул пустой файл")
            if voice != primary:
                note = (note + " " if note else "") + f"Основной голос был недоступен, использован {voice}."
            return name, note
        except Exception as error:
            last_error = error
            if os.path.exists(path):
                os.remove(path)
    raise RuntimeError(
        "Не удалось озвучить перевод. Сервис озвучки сейчас недоступен или ограничивает запросы "
        "(попробуйте позже, смените сеть или отключите VPN, обновите библиотеку: pip install -U edge-tts). "
        f"Подробности: {last_error}"
    )
