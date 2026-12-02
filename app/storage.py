import sqlite3
from datetime import datetime

DB_NAME = "app/transcriptions.db"


def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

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

    conn.commit()
    conn.close()


def save(filename, transcript, language, summary):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    created_at = datetime.now().strftime("%d.%m.%Y %H:%M")

    cursor.execute("""
        INSERT INTO documents
        (filename, transcript, language, summary, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (filename, transcript, language, summary, created_at))

    doc_id = cursor.lastrowid

    conn.commit()
    conn.close()

    return {
        "id": doc_id,
        "filename": filename,
        "transcript": transcript,
        "language": language,
        "summary": summary,
        "created_at": created_at
    }


def list_all():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM documents ORDER BY id DESC")

    documents = [dict(row) for row in cursor.fetchall()]

    conn.close()

    return documents


init_db()
