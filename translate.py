"""Перевод текста для Squled Mail без ключей и оплаты.
Основной движок: публичный эндпоинт Google Translate (client=gtx), запасной: MyMemory.
Только стандартная библиотека. Кэш в памяти, разбивка длинного текста на куски."""
import json, os, re, threading, time, urllib.parse, urllib.request
from collections import OrderedDict

LANGS = {"ru": "Русский", "en": "English", "de": "Deutsch", "fr": "Français", "es": "Español", "it": "Italiano",
         "zh-CN": "中文", "ja": "日本語", "ko": "한국어", "tr": "Türkçe", "uk": "Українська", "kk": "Қазақша", "ar": "العربية"}
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
MAX_CHARS = int(os.environ.get("TRANSLATE_MAX_CHARS", "20000"))
MYMEMORY_EMAIL = os.environ.get("MYMEMORY_EMAIL", "")
_cache, _lock = OrderedDict(), threading.Lock()


class TranslateError(Exception):
    pass


def looks_foreign(text, target="ru"):
    """Грубая проверка: стоит ли предлагать перевод на русский."""
    letters = re.findall(r"[^\W\d_]", text or "")
    if len(letters) < 12:
        return False
    cyr = sum(1 for ch in letters if "\u0400" <= ch <= "\u04FF")
    return cyr / len(letters) < 0.3


def _chunks(text, size=4200):
    parts, cur = [], ""
    for para in re.split(r"(\n)", text):
        if len(cur) + len(para) > size and cur:
            parts.append(cur)
            cur = ""
        while len(para) > size:
            cut = para.rfind(". ", 0, size)
            cut = cut + 1 if cut > size // 2 else size
            parts.append(para[:cut])
            para = para[cut:]
        cur += para
    if cur:
        parts.append(cur)
    return parts


def _http(url, data=None, timeout=12):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "application/json"})
    if data is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded;charset=utf-8")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _google(text, target, source="auto"):
    qs = urllib.parse.urlencode({"client": "gtx", "sl": source, "tl": target, "dt": "t", "ie": "UTF-8", "oe": "UTF-8"})
    d = _http("https://translate.googleapis.com/translate_a/single?" + qs, urllib.parse.urlencode({"q": text}).encode())
    out = "".join(seg[0] for seg in (d[0] or []) if seg and seg[0])
    return out, (d[2] if len(d) > 2 and isinstance(d[2], str) else source)


def _mymemory(text, target, source="auto"):
    src = source if source != "auto" else ("ru" if not looks_foreign(text) else "en")
    if src == target:
        src = "en" if target == "ru" else "ru"
    params = {"q": text[:480], "langpair": f"{src}|{target.split('-')[0]}"}
    if MYMEMORY_EMAIL:
        params["de"] = MYMEMORY_EMAIL
    d = _http("https://api.mymemory.translated.net/get?" + urllib.parse.urlencode(params))
    if str(d.get("responseStatus")) != "200":
        raise TranslateError(d.get("responseDetails") or "MyMemory error")
    return d["responseData"]["translatedText"], src


def translate(text, target="ru", source="auto"):
    """-> (перевод, исходный_язык)."""
    text = (text or "").strip("\ufeff")
    if not text.strip():
        return text, source
    if target not in LANGS:
        raise TranslateError("Неизвестный язык")
    if len(text) > MAX_CHARS:
        raise TranslateError(f"Слишком длинный текст для перевода (максимум {MAX_CHARS} символов)")
    key = (target, source, text)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    out, detected, errors = [], source, []
    for part in _chunks(text):
        if not part.strip():
            out.append(part)
            continue
        lead = part[:len(part) - len(part.lstrip())]
        tail = part[len(part.rstrip()):]
        done = None
        for engine in (_google, _mymemory):
            try:
                done, detected = engine(part.strip(), target, source)
                break
            except Exception as exc:  # сеть, лимиты, формат
                errors.append(f"{engine.__name__}: {exc}")
        if done is None:
            raise TranslateError("Переводчик сейчас недоступен, попробуй через минуту")
        out.append(lead + done + tail)
    res = ("".join(out), detected)
    with _lock:
        _cache[key] = res
        while len(_cache) > 500:
            _cache.popitem(last=False)
    return res
