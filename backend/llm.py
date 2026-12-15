# Дополнительная обработка распознанного текста через Ollama + Qwen.
# Распознавание речи выполняет Whisper, а не языковая модель.

import os
import httpx

# Ollama включена по умолчанию, так как через неё делается перевод. Отключить: USE_OLLAMA=0
USE_OLLAMA = os.getenv("USE_OLLAMA", "1") == "1"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")

SYSTEM_PROMPT = (
    "Ты помощник для обработки расшифровок аудио и видео. "
    "Составь краткое содержание на русском языке в 3–5 предложениях. "
    "Не добавляй факты, которых нет в исходном тексте."
)


def summarize(text: str) -> str:
    if not USE_OLLAMA:
        return "Ollama отключена. Полная расшифровка доступна выше."

    try:
        response = httpx.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": MODEL,
                "stream": False,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": text}
                ]
            },
            timeout=180
        )
        response.raise_for_status()
        return response.json()["message"]["content"]
    except Exception as error:
        # Ошибка Ollama не должна мешать получению расшифровки.
        return f"Не удалось получить краткое содержание через Ollama: {error}"
