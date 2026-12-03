"""Prosty serwer tłumaczenia maszynowego: Emmett + Granian (RSGI) + Argos Translate.

Uruchomienie:
    .venv/bin/granian --interface rsgi --host 0.0.0.0 --port 8000 app:app
"""
import asyncio

import argostranslate.translate
from emmett import App, request, response
from emmett.tools import service

app = App(__name__)

REQUIRED_FIELDS = ("language_from", "language_to", "text")


def _error(status: int, message: str) -> dict:
    response.status = status
    return {"error": message}


def _translate(text: str, lang_from: str, lang_to: str) -> str:
    # Argos sam zrobi pivot przez "en", jeśli nie ma bezpośredniej pary,
    # a zainstalowane są pakiety X->en i en->Y.
    return argostranslate.translate.translate(text, lang_from, lang_to)


def _installed_codes() -> set[str]:
    return {lang.code for lang in argostranslate.translate.get_installed_languages()}


@app.route("/translate", methods=["post"])
@service.json
async def translate():
    try:
        payload = await request.body_params
    except Exception:
        return _error(400, "Niepoprawny JSON")

    data = dict(payload)
    missing = [f for f in REQUIRED_FIELDS if not isinstance(data.get(f), str)]
    if missing:
        return _error(400, f"Brak lub niepoprawny typ pól: {', '.join(missing)}")

    lang_from, lang_to = data["language_from"], data["language_to"]
    codes = _installed_codes()
    if lang_from not in codes or lang_to not in codes:
        return _error(
            422,
            f"Brak zainstalowanego modelu {lang_from}->{lang_to}. "
            f"Uruchom: .venv/bin/python install_models.py {lang_from} {lang_to}",
        )

    if lang_from != lang_to and data["text"]:
        # Tłumaczenie jest CPU-bound i blokujące, więc wykonujemy je w wątku,
        # żeby nie blokować pętli zdarzeń.
        data["text"] = await asyncio.to_thread(
            _translate, data["text"], lang_from, lang_to
        )

    # Wszystkie pozostałe pola wracają bez zmian.
    return data


@app.route("/health", methods=["get"])
@service.json
async def health():
    return {"status": "ok", "languages": sorted(_installed_codes())}
