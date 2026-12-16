# Перевод расшифровки через Ollama + Qwen: русский -> английский, остальные языки (в т. ч. английский) -> русский.

import re
import httpx

from backend import llm

LANG_NAMES = {"ru": "Russian", "en": "English"}


def target_for(source_lang: str) -> str:
    """Русский переводим на английский, всё остальное — на русский."""
    return "en" if source_lang == "ru" else "ru"


def split_text(text: str, limit: int = 1200) -> list[str]:
    """Делит текст на куски по границам предложений, чтобы модель не теряла части при переводе."""
    sentences = re.split(r"(?<=[.!?…])\s+", text.strip())
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        while len(sentence) > limit:  # очень длинное предложение без знаков препинания
            cut = sentence.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            piece, sentence = sentence[:cut], sentence[cut:].lstrip()
            if current:
                chunks.append(current)
                current = ""
            chunks.append(piece)
        if current and len(current) + 1 + len(sentence) > limit:
            chunks.append(current)
            current = sentence
        else:
            current = (current + " " + sentence).strip()
    if current:
        chunks.append(current)
    return chunks


def _translate_chunk(chunk: str, source: str, target: str) -> str:
    src_name = LANG_NAMES.get(source, "the source language")
    dst_name = LANG_NAMES[target]
    system_prompt = (
        f"You are a professional translator. Translate the user's text from {src_name} to {dst_name}. "
        "Keep the meaning, tone and names. Do not summarize, do not add comments or explanations. "
        "Output only the translation."
    )
    response = httpx.post(
        f"{llm.OLLAMA_URL}/api/chat",
        json={
            "model": llm.MODEL,
            "stream": False,
            "options": {"temperature": 0.2},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": chunk},
            ],
        },
        timeout=300,
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


def translate_text(text: str, source_lang: str, on_progress=None) -> str:
    """Переводит весь текст по частям. on_progress(detail, percent) — для полосы прогресса (85–90%)."""
    if not llm.USE_OLLAMA:
        raise RuntimeError(
            "Перевод выполняется через Ollama, а она отключена. "
            "Запустите сайт с USE_OLLAMA=1 (см. README)."
        )
    target = target_for(source_lang)
    chunks = split_text(text)
    parts = []
    try:
        for index, chunk in enumerate(chunks, start=1):
            if on_progress:
                percent = 85 + int(5 * (index - 1) / max(1, len(chunks)))
                on_progress(f"Переводим часть {index} из {len(chunks)}", percent)
            parts.append(_translate_chunk(chunk, source_lang, target))
    except Exception as error:
        raise RuntimeError(f"Не удалось выполнить перевод через Ollama: {error}")
    return "\n\n".join(parts)
