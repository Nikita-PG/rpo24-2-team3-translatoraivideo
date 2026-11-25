# Временное хранение результатов в памяти. После перезапуска история очистится.

from datetime import datetime

_documents: list[dict] = []


def save(filename: str, transcript: str, language: str, summary: str) -> dict:
    doc = {
        "id": len(_documents) + 1,
        "filename": filename,
        "transcript": transcript,
        "language": language,
        "summary": summary,
        "created_at": datetime.now().strftime("%d.%m.%Y %H:%M")
    }
    _documents.append(doc)
    return doc


def list_all() -> list[dict]:
    return list(reversed(_documents))
