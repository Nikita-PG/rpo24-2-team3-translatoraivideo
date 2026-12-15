# Хранение диалогов и результатов в SQLite.

import os
import sqlite3
import uuid
from datetime import datetime

DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transcriptions.db")

EXTRA_COLUMNS = {
    "translation": "TEXT",
    "target_language": "TEXT",
    "translation_error": "TEXT",
    "audio_url": "TEXT",
    "audio_note": "TEXT",
    "audio_error": "TEXT",
    "processing_time": "REAL",
    "dialog_id": "TEXT",
}


def get_connection():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dialogs (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            transcript TEXT NOT NULL,
            language TEXT,
            summary TEXT,
            created_at TEXT NOT NULL
        )
    """)

    existing = {row["name"] for row in cursor.execute("PRAGMA table_info(documents)")}
    for column, column_type in EXTRA_COLUMNS.items():
        if column not in existing:
            cursor.execute(f"ALTER TABLE documents ADD COLUMN {column} {column_type}")

    # Перенос ранее сохранённых записей в отдельный диалог, чтобы они не пропали.
    old_count = cursor.execute(
        "SELECT COUNT(*) FROM documents WHERE dialog_id IS NULL"
    ).fetchone()[0]

    if old_count:
        legacy_id = "saved-history"
        cursor.execute(
            "INSERT OR IGNORE INTO dialogs (id, title, created_at) VALUES (?, ?, ?)",
            (legacy_id, "Сохранённая история", datetime.now().strftime("%d.%m.%Y %H:%M"))
        )
        cursor.execute(
            "UPDATE documents SET dialog_id = ? WHERE dialog_id IS NULL",
            (legacy_id,)
        )

    conn.commit()
    conn.close()


def create_dialog():
    dialog_id = str(uuid.uuid4())
    created_at = datetime.now().strftime("%d.%m.%Y %H:%M")

    conn = get_connection()
    conn.execute(
        "INSERT INTO dialogs (id, title, created_at) VALUES (?, ?, ?)",
        (dialog_id, "Новый диалог", created_at)
    )
    conn.commit()
    conn.close()

    return {"id": dialog_id, "title": "Новый диалог", "created_at": created_at, "results": []}



def dialog_exists(dialog_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT 1 FROM dialogs WHERE id = ?", (dialog_id,)
    ).fetchone()
    conn.close()
    return row is not None


def delete_dialog(dialog_id):
    conn = get_connection()
    conn.execute("DELETE FROM documents WHERE dialog_id = ?", (dialog_id,))
    cursor = conn.execute("DELETE FROM dialogs WHERE id = ?", (dialog_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


def list_dialogs():
    conn = get_connection()
    dialogs = []

    dialog_rows = conn.execute(
        "SELECT * FROM dialogs ORDER BY rowid DESC"
    ).fetchall()

    for dialog in dialog_rows:
        results = conn.execute(
            "SELECT * FROM documents WHERE dialog_id = ? ORDER BY id ASC",
            (dialog["id"],)
        ).fetchall()

        dialogs.append({
            "id": dialog["id"],
            "title": dialog["title"],
            "created_at": dialog["created_at"],
            "results": [dict(row) for row in results]
        })

    conn.close()
    return dialogs


def save(filename, transcript, language, summary,
         translation=None, target_language=None, translation_error=None,
         audio_url=None, audio_note=None, audio_error=None, processing_time=None,
         dialog_id=None):
    conn = get_connection()
    cursor = conn.cursor()

    if not dialog_id:
        dialog_id = str(uuid.uuid4())
        created_at = datetime.now().strftime("%d.%m.%Y %H:%M")
        cursor.execute(
            "INSERT INTO dialogs (id, title, created_at) VALUES (?, ?, ?)",
            (dialog_id, filename, created_at)
        )

    dialog = cursor.execute(
        "SELECT id, title FROM dialogs WHERE id = ?", (dialog_id,)
    ).fetchone()

    if dialog is None:
        conn.close()
        raise ValueError("Диалог не найден. Обновите страницу и попробуйте снова.")

    # Не добавляем один и тот же файл повторно в рамках одного диалога.
    existing = cursor.execute(
        "SELECT * FROM documents WHERE dialog_id = ? AND filename = ? ORDER BY id DESC LIMIT 1",
        (dialog_id, filename)
    ).fetchone()

    if existing:
        conn.close()
        return dict(existing)

    created_at = datetime.now().strftime("%d.%m.%Y %H:%M")

    cursor.execute("""
        INSERT INTO documents
        (filename, transcript, language, summary, created_at,
         translation, target_language, translation_error,
         audio_url, audio_note, audio_error, processing_time, dialog_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (filename, transcript, language, summary, created_at,
          translation, target_language, translation_error,
          audio_url, audio_note, audio_error, processing_time, dialog_id))

    doc_id = cursor.lastrowid

    if dialog["title"] == "Новый диалог":
        cursor.execute(
            "UPDATE dialogs SET title = ? WHERE id = ?",
            (filename, dialog_id)
        )

    conn.commit()
    conn.close()

    return {
        "id": doc_id,
        "dialog_id": dialog_id,
        "filename": filename,
        "transcript": transcript,
        "language": language,
        "summary": summary,
        "created_at": created_at,
        "translation": translation,
        "target_language": target_language,
        "translation_error": translation_error,
        "audio_url": audio_url,
        "audio_note": audio_note,
        "audio_error": audio_error,
        "processing_time": processing_time,
    }


def list_all():
    conn = get_connection()
    documents = [
        dict(row) for row in conn.execute(
            "SELECT * FROM documents ORDER BY id DESC"
        ).fetchall()
    ]
    conn.close()
    return documents


init_db()
