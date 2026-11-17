from app.extract import transcribe_audio
from app.llm import translate_text
from app.storage import save

def process_audio(data: bytes, target_lang: str = "en") -> dict:
    speech = transcribe_audio(data)
    result = translate_text(speech["text"], speech["language"], target_lang)
    return save(result)