"""Яндекс 360 Directory API: список, создание и блокировка сотрудников (ящиков)."""
import json, os, urllib.error, urllib.request

API = os.environ.get("Y360_API", "https://api360.yandex.net")


class ApiError(Exception):
    pass


def _cfg():
    org, token = os.environ.get("Y360_ORG_ID", "").strip(), os.environ.get("Y360_TOKEN", "").strip()
    if not org or not token:
        raise ApiError("Не настроены Y360_ORG_ID и Y360_TOKEN в .env")
    return org, token


def configured():
    return bool(os.environ.get("Y360_ORG_ID") and os.environ.get("Y360_TOKEN"))


def _call(method, path, body=None):
    org, token = _cfg()
    url = f"{API}/directory/v1/org/{org}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"OAuth {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        try:
            detail = json.loads(detail).get("message", detail)
        except Exception:
            pass
        raise ApiError(f"Яндекс 360 ответил {exc.code}: {detail}") from exc
    except OSError as exc:
        raise ApiError("Нет связи с Яндекс 360") from exc


def list_users():
    users, page = [], 1
    while True:
        data = _call("GET", f"/users?page={page}&perPage=100")
        users += data.get("users", [])
        if page >= int(data.get("pages", 1) or 1):
            break
        page += 1
    users = [u for u in users if not u.get("isRobot")]
    users.sort(key=lambda u: (u.get("isEnabled") is False, u.get("email", "")))
    return users


def create_user(nickname, first, last, password, position="", is_admin=False):
    body = {
        "nickname": nickname,
        "name": {"first": first, "last": last},
        "password": password,
        "passwordChangeRequired": False,
        "isAdmin": bool(is_admin),
        "departmentId": 1,
    }
    if position:
        body["position"] = position
    return _call("POST", "/users", body)


def set_enabled(uid, enabled):
    return _call("PATCH", f"/users/{uid}", {"isEnabled": bool(enabled)})


def set_password(uid, password):
    return _call("PATCH", f"/users/{uid}", {"password": password, "passwordChangeRequired": False})
