# ЗАГЛУШКА: вместо базы данных обычный список
_translations = []

def save(translation: dict) -> dict:
    translation["id"] = len(_translations) + 1
    _translations.append(translation)
    return translation

def get_all() -> list[dict]:
    return _translations