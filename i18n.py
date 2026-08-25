"""Tiny translation layer.

Strings live in translations/<code>.json. The active language is stored in a cookie
('lang'); t(key) looks it up, falling back to English then to the key itself.
"""
import os
import json
from flask import request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TRANS_DIR = os.path.join(BASE_DIR, "translations")

LANGUAGES = {"pl": "Polski", "en": "English", "uz": "O'zbek", "tr": "Türkçe"}
DEFAULT_LANG = "pl"

_cache = {}


def _load(code):
    if code not in _cache:
        path = os.path.join(TRANS_DIR, f"{code}.json")
        with open(path, "r", encoding="utf-8") as f:
            _cache[code] = json.load(f)
    return _cache[code]


def current_lang():
    code = request.cookies.get("lang", DEFAULT_LANG)
    return code if code in LANGUAGES else DEFAULT_LANG


def t(key):
    code = current_lang()
    strings = _load(code)
    if key in strings:
        return strings[key]
    en = _load("en")
    return en.get(key, key)
