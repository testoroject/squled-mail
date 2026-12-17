"""Squled Mail — веб-почта и админка поверх Яндекс 360.
Запуск: python main.py  (порт берётся из SERVER_PORT / PORT, по умолчанию 8080).
Без внешних зависимостей: только стандартная библиотека Python 3.9+.
"""
import os, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent


def _load_env():
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()
sys.path.insert(0, str(ROOT))

import email.parser, email.policy, hmac, http.cookies, json, re, secrets, string, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote

import mailcore as mb
mb.init()
FOLDER_RE = "|".join(mb.LABELS)
INBOUND_SECRET = os.environ.get("INBOUND_SECRET", "")
import ui
import translate as tr
import portfolio as pf
pf.init()
import pfui

DOMAIN = os.environ.get("MAIL_DOMAIN", "squled.ru").strip()
ADMINS = {a.strip().lower() for a in os.environ.get("ADMIN_EMAILS", "").split(",") if a.strip()}
SESSION_HOURS = int(os.environ.get("SESSION_HOURS", "12"))
USER_SESSION_DAYS = int(os.environ.get("USER_SESSION_DAYS", "30"))
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "auto").lower()  # auto | 1 | 0
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
OPERATOR = {
    "name": os.environ.get("OPERATOR_NAME", "Squled Studios"),
    "inn": os.environ.get("OPERATOR_INN", ""),
    "ogrn": os.environ.get("OPERATOR_OGRN", ""),
    "address": os.environ.get("OPERATOR_ADDRESS", ""),
    "email": os.environ.get("OPERATOR_EMAIL", ""),
    "updated": os.environ.get("PRIVACY_UPDATED", "17.12.2026"),
    "hosting": os.environ.get("OPERATOR_HOSTING", ""),
    "relay": os.environ.get("OPERATOR_RELAY", ""),
}
MAX_UPLOAD = int(os.environ.get("MAX_UPLOAD_MB", "20")) * 1024 * 1024
PF_MAX_UPLOAD = int(os.environ.get("PORTFOLIO_MAX_MB", "150")) * 1024 * 1024
STATIC = {"style.css": ("text/css; charset=utf-8", (ROOT / "style.css").read_bytes()),
          "portfolio.css": ("text/css; charset=utf-8", (ROOT / "portfolio.css").read_bytes())}
for _f in ROOT.glob("*.woff2"):
    STATIC[_f.name] = ("font/woff2", _f.read_bytes())
for _f in ROOT.glob("*.png"):
    STATIC[_f.name] = ("image/png", _f.read_bytes())
STATIC["sw.js"] = ("text/javascript; charset=utf-8", (ROOT / "sw.js").read_bytes())
STATIC["manifest.webmanifest"] = ("application/manifest+json", ui.manifest().encode())
STATIC["icon.svg"] = ("image/svg+xml", ui.logo(64).replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1).encode())

SESSIONS, LOCK = {}, threading.Lock()
ATTEMPTS = {}  # ip -> [timestamps]


SERVICE_TOKENS = {}
for _pair in os.environ.get("SERVICE_TOKENS", "").split(","):
    _login, _, _tok = _pair.strip().partition(":")
    if _login and len(_tok) >= 24:
        SERVICE_TOKENS[_tok] = _login.lower()


def service_session(token):
    """Сервисный ключ для ботов (например, рассылка от andrey@). Создаёт ящик, если его нет."""
    if not token or not SERVICE_TOKENS:
        return None
    for tok, login in SERVICE_TOKENS.items():
        if hmac.compare_digest(tok, token):
            u = mb.get_user(login)
            if not u:
                mb.create_user(login, "Андрей", "", secrets.token_urlsafe(18), "Менеджер проектов")
                u = mb.get_user(login)
            if not u or not u["enabled"]:
                return None
            name = " ".join(x for x in (u["first"], u["last"]) if x) or login
            return {"email": f"{login}@{DOMAIN}", "password": "", "name": name, "csrf": "", "is_admin": False,
                    "admin_only": False, "exp": time.time() + 3600, "flash": None, "service": True}
    return None


def new_session(email, password, name, admin_only=False):
    sid = secrets.token_urlsafe(32)
    with LOCK:
        SESSIONS[sid] = {"email": email, "password": "", "name": name, "csrf": secrets.token_urlsafe(24),
                         "is_admin": admin_only or email.lower() in ADMINS, "admin_only": admin_only,
                         "exp": time.time() + (SESSION_HOURS if admin_only else USER_SESSION_DAYS * 24) * 3600, "flash": None}
        mb.session_save(sid, SESSIONS[sid])
    return sid


def too_many(ip):
    now = time.time()
    with LOCK:
        hits = [t for t in ATTEMPTS.get(ip, []) if now - t < 600]
        ATTEMPTS[ip] = hits
        return len(hits) >= 8


def note_fail(ip):
    with LOCK:
        ATTEMPTS.setdefault(ip, []).append(time.time())


def gen_password(n=14):
    alphabet = string.ascii_letters + string.digits
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(n - 2)) + secrets.choice("!#%*+-") + secrets.choice(string.digits)
        if any(c.islower() for c in pw) and any(c.isupper() for c in pw):
            return pw


class App(BaseHTTPRequestHandler):
    server_version = "SquledMail"
    sys_version = ""

    # ---------- helpers ----------
    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.client_ip(), fmt % args))

    def client_ip(self):
        fwd = self.headers.get("CF-Connecting-IP") or self.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        return fwd or self.client_address[0]

    def session(self):
        c = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
        sid = c["sq_sid"].value if "sq_sid" in c else None
        return self.session_by_sid(sid)

    def session_by_sid(self, sid):
        if not sid:
            return None, None
        with LOCK:
            s = SESSIONS.get(sid)
        if s is None:
            s = mb.session_load(sid)
            if s:
                with LOCK:
                    SESSIONS[sid] = s
        if s and s["exp"] < time.time():
            with LOCK:
                SESSIONS.pop(sid, None)
            mb.session_drop(sid)
            s = None
        if s and not s.get("admin_only"):
            u = mb.get_user(mb.local_part(s["email"]) or "")
            if not u or not u["enabled"]:
                with LOCK:
                    SESSIONS.pop(sid, None)
                mb.session_drop(sid)
                s = None
        return sid, s

    def send_html(self, html, status=200, headers=None):
        data = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.security_headers()
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def security_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src * data: blob:; style-src 'self' 'unsafe-inline'; "
                         "font-src 'self'; script-src 'self' 'unsafe-inline'; frame-src 'self' about:; "
                         "form-action 'self'; base-uri 'none'; object-src 'none'")

    def redirect(self, to, cookie=None):
        self.send_response(303)
        self.send_header("Location", to)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.security_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def is_https(self):
        return (self.headers.get("X-Forwarded-Proto", "").lower() == "https"
                or '"scheme":"https"' in self.headers.get("CF-Visitor", "").replace(" ", ""))

    def cookie(self, sid, max_age):
        on = COOKIE_SECURE == "1" or (COOKIE_SECURE == "auto" and self.is_https())
        secure = "; Secure" if on else ""
        return f"sq_sid={sid}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max_age}{secure}"

    def read_form(self):
        length = int(self.headers.get("Content-Length") or 0)
        limit = PF_MAX_UPLOAD if self.path.startswith(("/admin/portfolio", "/admin/partners")) else MAX_UPLOAD
        if length > limit + 1024 * 1024:
            raise mb.MailError(f"Слишком большие файлы (максимум {limit // 1024 // 1024} МБ)")
        raw = self.rfile.read(length) if length else b""
        ctype = self.headers.get("Content-Type", "")
        fields, files = {}, []
        self._named = {}
        if ctype.startswith("multipart/form-data"):
            msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
                b"Content-Type: " + ctype.encode() + b"\r\nMIME-Version: 1.0\r\n\r\n" + raw)
            for part in msg.iter_parts():
                name = part.get_param("name", header="content-disposition")
                fname = part.get_filename()
                payload = part.get_payload(decode=True) or b""
                if fname:
                    if payload:
                        files.append((fname, part.get_content_type(), payload))
                        self._named[name or ""] = (fname, part.get_content_type(), payload)
                elif name:
                    fields[name] = payload.decode("utf-8", "replace")
        else:
            for k, v in parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True).items():
                fields[k] = v[0]
        return fields, files

    def named_files(self):
        return getattr(self, "_named", {})

    def flash(self, s, kind, text):
        if s:
            s["flash"] = (kind, text)

    def pop_flash(self, s):
        f = s.get("flash") if s else None
        if s:
            s["flash"] = None
        return f

    # ---------- routing ----------
    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def route(self, method):
        url = urlparse(self.path)
        path, qs = url.path, {k: v[0] for k, v in parse_qs(url.query).items()}
        sid, s = self.session()
        try:
            if path == "/sw.js":
                ctype, data = STATIC["sw.js"]
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Service-Worker-Allowed", "/")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            if path == "/manifest.webmanifest":
                return self.static("manifest.webmanifest")
            if path == "/offline":
                return self.send_html(ui.offline_page())
            if path.startswith("/static/"):
                return self.static(path[8:])
            if path == "/health":
                return self.send_html("ok")
            if path == "/api/inbound" and method == "POST":
                return self.inbound()
            if path.startswith("/api/v1/"):
                return self.api(method, path[8:], qs)
            if path == "/portfolio" or path == "/portfolio/":
                return self.send_html(pfui.index_page(pf.projects(), pf.partners(), pf.settings()))
            m = re.fullmatch(r"/portfolio/([a-z0-9-]{1,60})/?", path)
            if m:
                return self.pf_project(m.group(1))
            m = re.fullmatch(r"/p/f/([A-Za-z0-9.-]{1,80})", path)
            if m and method in ("GET", "HEAD"):
                return self.pf_file(m.group(1))
            if path == "/privacy":
                return self.send_html(ui.privacy_page(OPERATOR, DOMAIN))
            if path == "/login":
                return self.login(method, s)
            if path == "/admin/login":
                return self.admin_login(method, s)
            if not s:
                return self.redirect("/admin/login" if path.startswith("/admin") else "/login")
            if s.get("admin_only") and not (path.startswith("/admin") or path == "/logout"):
                return self.redirect("/admin")
            if method == "POST":
                fields, files = self.read_form()
                if not hmac.compare_digest(fields.get("csrf", ""), s["csrf"]):
                    return self.send_html(ui.error_page(s, "Сессия устарела, обнови страницу"), 403)
            else:
                fields, files = {}, []
            if path == "/logout" and method == "POST":
                with LOCK:
                    SESSIONS.pop(sid, None)
                mb.session_drop(sid)
                return self.redirect("/admin/login" if s.get("admin_only") else "/login", self.cookie("", 0))
            if path == "/":
                return self.redirect("/f/inbox")
            m = re.fullmatch(r"/f/(" + FOLDER_RE + r")", path)
            if m:
                return self.folder(s, m.group(1), qs)
            m = re.fullmatch(r"/m/(" + FOLDER_RE + r")/(\d+)", path)
            if m:
                return self.letter(s, m.group(1), m.group(2))
            m = re.fullmatch(r"/m/(" + FOLDER_RE + r")/(\d+)/(star|unstar|unread|delete|archive|restore)", path)
            if m and method == "POST":
                return self.action(s, *m.groups())
            m = re.fullmatch(r"/a/(" + FOLDER_RE + r")/(\d+)/(\d+)", path)
            if m:
                return self.attachment(s, m.group(1), m.group(2), int(m.group(3)))
            if path == "/compose":
                return self.compose(s, qs)
            if path == "/translate" and method == "POST":
                return self.translate_api(s, fields)
            if path == "/preview" and method == "POST":
                h, _ = mb.designed(s["email"], s.get("name", ""), fields.get("greeting", ""), fields.get("body", ""), fields.get("subject", ""))
                import mailtpl
                return self.send_html(h.replace(mailtpl.PUBLIC_URL + "/static/", "/static/"))
            if path == "/send" and method == "POST":
                return self.send_mail(s, fields, files)
            if path.startswith("/admin"):
                if not s["is_admin"]:
                    return self.send_html(ui.error_page(s, "Админка доступна только администраторам"), 403)
                if path.startswith(("/admin/portfolio", "/admin/pfmedia", "/admin/partners")):
                    return self.admin_pf(s, path, method, fields, files)
                return self.admin(s, path, method, fields, qs)
            return self.send_html(ui.error_page(s, "Страница не найдена"), 404)
        except mb.MailError as exc:
            return self.send_html(ui.error_page(s, str(exc)), 502)
        except Exception:
            traceback.print_exc()
            return self.send_html(ui.error_page(s, "Что-то пошло не так. Попробуй ещё раз."), 500)

    # ---------- pages ----------
    def static(self, name):
        if name not in STATIC:
            self.send_response(404)
            self.end_headers()
            return
        ctype, data = STATIC[name]
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(data)

    def login(self, method, s):
        if s and method == "GET":
            return self.redirect("/")
        if method == "GET":
            return self.send_html(ui.login_page(domain=DOMAIN))
        ip = self.client_ip()
        fields, _ = self.read_form()
        email_ = (fields.get("email") or "").strip().lower()
        if email_ and "@" not in email_:
            email_ += "@" + DOMAIN
        if too_many(ip):
            return self.send_html(ui.login_page("Слишком много попыток. Подожди 10 минут.", email_, domain=DOMAIN), 429)
        if fields.get("consent") != "on":
            return self.send_html(ui.login_page("Нужно согласие на обработку персональных данных.", email_, domain=DOMAIN), 400)
        try:
            u = mb.check_login(email_, fields.get("password", ""))
        except mb.MailError as exc:
            note_fail(ip)
            return self.send_html(ui.login_page(str(exc), email_, domain=DOMAIN), 401)
        sid = new_session(u["email"], "", u["displayName"])
        if u["isAdmin"]:
            SESSIONS[sid]["is_admin"] = True
            mb.session_save(sid, SESSIONS[sid])
        return self.redirect("/", self.cookie(sid, USER_SESSION_DAYS * 86400))

    def admin_login(self, method, s):
        if not ADMIN_PASSWORD:
            return self.redirect("/login")
        if s and s.get("is_admin") and method == "GET":
            return self.redirect("/admin")
        if method == "GET":
            return self.send_html(ui.login_page(admin=True, domain=DOMAIN))
        ip = self.client_ip()
        if too_many(ip):
            return self.send_html(ui.login_page("Слишком много попыток. Подожди 10 минут.", admin=True, domain=DOMAIN), 429)
        fields, _ = self.read_form()
        if not hmac.compare_digest(fields.get("password", "").encode(), ADMIN_PASSWORD.encode()):
            note_fail(ip)
            return self.send_html(ui.login_page("Неверный пароль администратора", admin=True, domain=DOMAIN), 401)
        sid = new_session("admin", "", "Администратор", admin_only=True)
        return self.redirect("/admin", self.cookie(sid, SESSION_HOURS * 3600))

    def counts(self, s):
        try:
            return mb.folder_counts(s["email"], s.get("password", ""))
        except Exception:
            return {}

    def folder(self, s, key, qs):
        page_n = max(1, int(qs.get("p", "1") or 1)) if str(qs.get("p", "1")).isdigit() else 1
        q = (qs.get("q") or "").strip()[:200]
        items, total = mb.list_messages(s["email"], s.get("password", ""), key, page_n, 25, q)
        return self.send_html(ui.inbox_page(s, key, items, total, page_n, 25, self.counts(s), q, self.pop_flash(s)))

    def letter(self, s, key, uid):
        if key == "drafts":
            return self.redirect(f"/compose?draft={uid}")
        m = mb.get_message(s["email"], s.get("password", ""), key, uid)
        return self.send_html(ui.letter_page(s, key, m, self.pop_flash(s)))

    def action(self, s, key, uid, act):
        e, p = s["email"], s.get("password", "")
        if act == "star":
            mb.set_flag(e, p, key, uid, "\\Flagged", True)
        elif act == "unstar":
            mb.set_flag(e, p, key, uid, "\\Flagged", False)
        elif act == "unread":
            mb.set_flag(e, p, key, uid, "\\Seen", False)
            return self.redirect(f"/f/{key}")
        elif act == "delete":
            mb.move_to(e, p, key, uid, "trash")
            self.flash(s, "ok", "Письмо в корзине")
            return self.redirect(f"/f/{key}")
        elif act == "archive":
            mb.move_to(e, p, key, uid, "archive")
            self.flash(s, "ok", "Письмо в архиве")
            return self.redirect(f"/f/{key}")
        elif act == "restore":
            mb.move_to(e, p, key, uid, "inbox")
            self.flash(s, "ok", "Письмо вернулось во входящие")
            return self.redirect(f"/f/{key}")
        return self.redirect(f"/m/{key}/{uid}")

    def attachment(self, s, key, uid, idx):
        name, ctype, data = mb.get_attachment(s["email"], s.get("password", ""), key, uid, idx)
        safe = re.sub(r'[\r\n"]', "", name) or "file"
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(safe)}")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def compose(self, s, qs):
        to, subject, body, cc, draft_id = qs.get("to", ""), "", "", "", ""
        greeting, design = "Здравствуйте!", True
        if (qs.get("draft") or "").isdigit():
            d = mb.get_draft(s["email"], qs["draft"])
            to, cc, subject, body, draft_id = d["to"], d["cc"], d["subject"], d["body"], str(d["id"])
            greeting, design = d["greeting"], d["design"]
        fwd = qs.get("fwd", "")
        if re.fullmatch(r"(" + FOLDER_RE + r"):\d+", fwd):
            key, uid = fwd.split(":")
            m = mb.get_message(s["email"], s.get("password", ""), key, uid)
            subject = m["subject"] if m["subject"].lower().startswith("fwd:") else "Fwd: " + m["subject"]
            text = m["text"] or mb.strip_html(m["html"] or "")
            body = f"\n\n---------- Пересланное письмо ----------\nОт: {m['from_name']} <{m['from_addr']}>\nДата: {m['date']}\nТема: {m['subject']}\n\n{text}"
        return self.send_html(ui.compose_page(s, to, subject, body, self.pop_flash(s), cc, draft_id, greeting, design))

    def send_mail(self, s, f, files):
        back = f.get("back") if (f.get("back") or "").startswith("/m/") else "/f/sent"
        draft_id = f.get("draft_id", "") if (f.get("draft_id") or "").isdigit() else ""
        if f.get("action") == "draft":
            mb.save_draft(s["email"], s.get("name", ""), f.get("to", ""), f.get("cc", ""), f.get("subject", ""),
                          f.get("body", ""), files, draft_id, f.get("greeting", ""), f.get("design") == "on")
            self.flash(s, "ok", "Черновик сохранён")
            return self.redirect("/f/drafts")
        try:
            mb.send(s["email"], s.get("password", ""), s.get("name", ""), f.get("to", ""), f.get("cc", ""), f.get("subject", ""),
                    f.get("body", ""), files, f.get("in_reply_to", ""), f.get("references", ""),
                    f.get("greeting", ""), f.get("design") == "on")
        except mb.MailError as exc:
            if back.startswith("/m/"):
                self.flash(s, "err", str(exc))
                return self.redirect(back)
            return self.send_html(ui.compose_page(s, f.get("to", ""), f.get("subject", ""), f.get("body", ""), ("err", str(exc)),
                                                  f.get("cc", ""), draft_id, f.get("greeting", ""), f.get("design") == "on"))
        if draft_id:
            mb.delete_message(s["email"], draft_id, only_folder="drafts")
        self.flash(s, "ok", "Письмо отправлено")
        return self.redirect(back if back.startswith("/m/") else "/f/inbox")

    # ------------------------------------------------------------------ API для iOS-приложения
    def api(self, method, ep, qs):
        """JSON API. Авторизация только заголовком Authorization: Bearer <token> (без cookie, CSRF не нужен)."""
        try:
            if ep == "login" and method == "POST":
                return self.api_login()
            auth = self.headers.get("Authorization", "")
            sid = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
            svc = service_session(sid)
            if svc:
                s = svc
            else:
                sid, s = self.session_by_sid(sid)
            if not s or s.get("admin_only"):
                return self.send_json({"error": "Нужно войти заново"}, 401)
            e = s["email"]
            if ep == "logout" and method == "POST":
                if s.get("service"):
                    return self.send_json({"ok": True})
                with LOCK:
                    SESSIONS.pop(sid, None)
                mb.session_drop(sid)
                return self.send_json({"ok": True})
            if ep == "me":
                return self.send_json({"email": e, "name": s.get("name", ""), "is_admin": bool(s.get("is_admin")),
                                       "domain": DOMAIN, "counts": self.counts(s)})
            if ep == "messages":
                key = qs.get("folder", "inbox")
                if key not in mb.LABELS:
                    return self.send_json({"error": "Нет такой папки"}, 400)
                page_n = int(qs.get("page", "1")) if str(qs.get("page", "1")).isdigit() else 1
                items, total = mb.list_messages(e, "", key, max(1, page_n), 30, (qs.get("q") or "").strip()[:200])
                return self.send_json({"items": items, "total": total, "page": page_n, "per_page": 30, "counts": self.counts(s)})
            if ep == "message":
                key, uid = qs.get("folder", "inbox"), qs.get("id", "")
                if key not in mb.LABELS or not uid.isdigit():
                    return self.send_json({"error": "Неверный запрос"}, 400)
                m = mb.get_message(e, "", key, uid)
                m["html"] = ui.mail_html(m["html"]) if m.get("html") else ""
                return self.send_json(m)
            if ep == "draft":
                if not str(qs.get("id", "")).isdigit():
                    return self.send_json({"error": "Неверный запрос"}, 400)
                return self.send_json(mb.get_draft(e, qs["id"]))
            if ep == "att":
                key, uid, idx = qs.get("folder", "inbox"), qs.get("id", ""), qs.get("idx", "0")
                if key not in mb.LABELS or not uid.isdigit() or not idx.isdigit():
                    return self.send_json({"error": "Неверный запрос"}, 400)
                return self.attachment(s, key, uid, int(idx))
            if method != "POST":
                return self.send_json({"error": "Неизвестный запрос"}, 404)
            f, files = self.read_form()
            if ep == "action":
                key, uid, act = f.get("folder", "inbox"), f.get("id", ""), f.get("act", "")
                if key not in mb.LABELS or not uid.isdigit():
                    return self.send_json({"error": "Неверный запрос"}, 400)
                if act in ("star", "unstar"):
                    mb.set_flag(e, "", key, uid, "\\Flagged", act == "star")
                elif act in ("read", "unread"):
                    mb.set_flag(e, "", key, uid, "\\Seen", act == "read")
                elif act == "delete":
                    mb.move_to(e, "", key, uid, "trash")
                elif act == "archive":
                    mb.move_to(e, "", key, uid, "archive")
                elif act == "restore":
                    mb.move_to(e, "", key, uid, "inbox")
                else:
                    return self.send_json({"error": "Неизвестное действие"}, 400)
                return self.send_json({"ok": True, "counts": self.counts(s)})
            if ep == "send":
                draft_id = f.get("draft_id", "") if (f.get("draft_id") or "").isdigit() else ""
                design = f.get("design", "on") in ("on", "1", "true")
                if f.get("action") == "draft":
                    mb.save_draft(e, s.get("name", ""), f.get("to", ""), f.get("cc", ""), f.get("subject", ""), f.get("body", ""),
                                  files, draft_id, f.get("greeting", ""), design)
                    return self.send_json({"ok": True, "draft": True})
                cta = (f.get("cta_text", "")[:60], f.get("cta_url", "")[:300]) if f.get("cta_text") else None
                hdrs = {}
                if f.get("list_unsub") in ("1", "on", "true"):
                    hdrs["List-Unsubscribe"] = f"<mailto:{e}?subject=unsubscribe>"
                if f.get("campaign"):
                    hdrs["X-Squled-Campaign"] = f.get("campaign", "")[:40]
                try:
                    mb.send(e, "", s.get("name", ""), f.get("to", ""), f.get("cc", ""), f.get("subject", ""), f.get("body", ""),
                            files, f.get("in_reply_to", ""), f.get("references", ""), f.get("greeting", ""), design, cta, hdrs)
                except mb.MailError as exc:
                    return self.send_json({"error": str(exc)}, 400)
                if draft_id:
                    mb.delete_message(e, draft_id, only_folder="drafts")
                return self.send_json({"ok": True})
            if ep == "translate":
                return self.translate_api(s, f)
            return self.send_json({"error": "Неизвестный запрос"}, 404)
        except mb.MailError as exc:
            return self.send_json({"error": str(exc)}, 400)

    def api_login(self):
        ip = self.client_ip()
        if too_many(ip):
            return self.send_json({"error": "Слишком много попыток. Подожди 10 минут."}, 429)
        f, _ = self.read_form()
        login = (f.get("login") or "").strip().lower()
        if login and "@" not in login:
            login += "@" + DOMAIN
        if f.get("consent") not in ("on", "1", "true"):
            return self.send_json({"error": "Нужно согласие на обработку персональных данных"}, 400)
        try:
            u = mb.check_login(login, f.get("password", ""))
        except mb.MailError as exc:
            note_fail(ip)
            return self.send_json({"error": str(exc)}, 401)
        sid = new_session(u["email"], "", u["displayName"])
        with LOCK:
            SESSIONS[sid]["exp"] = time.time() + 180 * 86400
            SESSIONS[sid]["is_admin"] = bool(u["isAdmin"])
            SESSIONS[sid]["app"] = True
        mb.session_save(sid, SESSIONS[sid])
        return self.send_json({"token": sid, "email": u["email"], "name": u["displayName"], "is_admin": bool(u["isAdmin"]),
                               "domain": DOMAIN})

    def translate_api(self, s, f):
        now = time.time()
        hits = [t for t in s.get("tr_hits", []) if now - t < 60]
        if len(hits) >= 40:
            return self.send_json({"error": "Слишком часто, подожди минуту"}, 429)
        s["tr_hits"] = hits + [now]
        target = f.get("to", "ru")
        out, src = {}, "auto"
        try:
            for k in ("t0", "t1", "t2", "t3"):
                if k in f:
                    out[k], d = tr.translate(f[k], target)
                    if d and d != "auto" and src == "auto" and f[k].strip():
                        src = d
        except tr.TranslateError as exc:
            return self.send_json({"error": str(exc)}, 502)
        out["src"] = src
        out["src_name"] = tr.LANGS.get(src, src)
        return self.send_json(out)

    # ---------- portfolio ----------
    def pf_project(self, slug):
        p = pf.project(slug)
        if not p:
            return self.send_html(pfui._shell("Не найдено", '<main class="pf-wrap" style="padding:120px 0;text-align:center"><h1>Проект не найден</h1><p><a class="btn" href="/portfolio">Все работы</a></p></main>'), 404)
        lst = pf.projects()
        idx = next((i for i, x in enumerate(lst) if x["id"] == p["id"]), 0)
        nxt = lst[(idx + 1) % len(lst)] if len(lst) > 1 else None
        return self.send_html(pfui.project_page(p, nxt, pf.settings()))

    def pf_file(self, fn):
        path, ctype = pf.file_path(fn)
        if not path:
            self.send_response(404); self.end_headers(); return
        size = path.stat().st_size
        rng = self.headers.get("Range", "")
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
        start, end = 0, size - 1
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1)); end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            end = min(end, size - 1)
            if start > end:
                self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.end_headers(); return
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(path, "rb") as fh:
            fh.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = fh.read(min(256 * 1024, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def admin_pf(self, s, path, method, f, files):
        flash = self.pop_flash(s)
        fmap = {}
        for name, ctype, data in files:
            fmap.setdefault("_list", []).append((name, ctype, data))
        try:
            if path == "/admin/portfolio" and method == "GET":
                return self.send_html(pfui.admin_portfolio_page(s, pf.projects(False), pf.partners(), pf.settings(), flash))
            if path == "/admin/portfolio/settings" and method == "POST":
                pf.set_settings(f)
                self.flash(s, "ok", "Тексты сохранены")
                return self.redirect("/admin/portfolio")
            if path == "/admin/portfolio/new" and method == "POST":
                pid = pf.save_project(None, f)
                self.flash(s, "ok", "Проект создан. Загрузи аватар, обложку и работы")
                return self.redirect(f"/admin/portfolio/{pid}")
            m = re.fullmatch(r"/admin/portfolio/(\d+)", path)
            if m and method == "GET":
                p = pf.project(m.group(1), only_published=False)
                if not p:
                    return self.send_html(ui.error_page(s, "Проект не найден"), 404)
                return self.send_html(pfui.admin_project_page(s, p, flash))
            if m and method == "POST":
                named = self.named_files()
                av = pf.save_file(*named["avatar"][::2]) if "avatar" in named else None
                cv = pf.save_file(*named["cover"][::2]) if "cover" in named else None
                pid = pf.save_project(m.group(1), f, av, cv)
                self.flash(s, "ok", "Сохранено")
                return self.redirect(f"/admin/portfolio/{pid}")
            m = re.fullmatch(r"/admin/portfolio/(\d+)/(delete|move|media)", path)
            if m and method == "POST":
                pid, act = m.groups()
                if act == "delete":
                    pf.delete_project(pid)
                    self.flash(s, "ok", "Проект удалён")
                    return self.redirect("/admin/portfolio")
                if act == "move":
                    pf.move_project(pid, f.get("dir", "up"))
                    return self.redirect("/admin/portfolio")
                if not files:
                    return self.send_json({"error": "Файл не пришёл"}, 400)
                for name, ctype, data in files:
                    pf.add_media(pid, name, data)
                return self.send_json({"ok": True})
            m = re.fullmatch(r"/admin/pfmedia/(\d+)", path)
            if m and method == "POST":
                mid, act = m.group(1), f.get("act")
                r = pf.media_row(mid)
                if not r:
                    return self.send_json({"error": "Файл не найден"}, 404)
                if act == "delete":
                    pf.delete_media(mid)
                elif act in ("up", "down"):
                    pf.move_media(mid, act)
                elif act == "wide":
                    pf.update_media(mid, wide=not r["wide"])
                elif act == "caption":
                    pf.update_media(mid, caption=f.get("caption", ""))
                elif act == "cover":
                    pf.set_cover_from_media(mid)
                return self.send_json({"ok": True})
            m = re.fullmatch(r"/admin/partners/(new|\d+)", path)
            if m and method == "POST":
                pid = None if m.group(1) == "new" else m.group(1)
                if pid and f.get("delete") == "1":
                    pf.delete_partner(pid)
                    self.flash(s, "ok", "Партнёр удалён")
                else:
                    named = self.named_files()
                    lg = pf.save_file(*named["logo"][::2]) if "logo" in named else None
                    pf.save_partner(pid, f, lg)
                    self.flash(s, "ok", "Партнёр сохранён")
                return self.redirect("/admin/portfolio")
        except pf.PortfolioError as exc:
            if path.startswith("/admin/pfmedia") or path.endswith("/media"):
                return self.send_json({"error": str(exc)}, 400)
            self.flash(s, "err", str(exc))
            back = re.match(r"/admin/portfolio/\d+", path)
            return self.redirect(back.group(0) if back and "/delete" not in path else "/admin/portfolio")
        return self.send_html(ui.error_page(s, "Страница не найдена"), 404)

    def send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.security_headers()
        self.end_headers()
        self.wfile.write(data)

    def admin_api(self, path, qs):
        try:
            if path == "/admin/api/box":
                u = mb.get_user_by_id(qs.get("id", "0"))
                p = int(qs.get("p", "1")) if str(qs.get("p", "1")).isdigit() else 1
                items, total, counts = mb.admin_list(u["id"], qs.get("f", "all"), (qs.get("q") or "").strip()[:200], p, 40)
                return self.send_json({"user": u, "items": items, "total": total, "counts": counts, "page": p, "per_page": 40})
            if path == "/admin/api/msg":
                m, r = mb.admin_message(qs.get("id", "0"))
                m["folder_label"] = mb.LABELS.get(r["folder"], r["folder"])
                m["id"] = r["id"]
                return self.send_json(m)
        except (mb.MailError, ValueError) as exc:
            return self.send_json({"error": str(exc)}, 404)
        return self.send_json({"error": "not found"}, 404)

    def admin(self, s, path, method, f, qs=None):
        qs = qs or {}
        if path.startswith("/admin/api/") and method == "GET":
            return self.admin_api(path, qs)
        m = re.fullmatch(r"/admin/att/(\d+)/(\d+)", path)
        if m and method == "GET":
            name, ctype, data = mb.admin_attachment(m.group(1), m.group(2))
            safe = re.sub(r'[\r\n"]', "", name) or "file"
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(safe)}")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)
            return
        flash = self.pop_flash(s)
        if path == "/admin/create" and method == "POST":
            nick = (f.get("nickname") or "").strip().lower()
            if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,39}", nick):
                flash = ("err", "Адрес: только латиница, цифры, точка, дефис")
            elif len(f.get("password", "")) < 10:
                flash = ("err", "Пароль минимум 10 символов")
            else:
                try:
                    mb.create_user(nick, f.get("first", "").strip(), f.get("last", "").strip(), f["password"],
                                   f.get("position", "").strip(), f.get("is_admin") == "on")
                    s["flash"] = ("ok", f"Ящик {nick}@{DOMAIN} создан. Передай пароль сотруднику лично, второй раз не покажем.",
                                  [(f"{nick}@{DOMAIN}", "адрес"), (f["password"], "пароль")])
                    return self.redirect("/admin")
                except mb.MailError as exc:
                    flash = ("err", str(exc))
        elif path == "/admin/toggle" and method == "POST":
            mb.set_enabled(f.get("uid", "0"), f.get("on") == "1")
            self.flash(s, "ok", "Статус обновлён")
            return self.redirect("/admin")
        elif path == "/admin/reset" and method == "POST":
            pw = gen_password()
            mb.set_password(f.get("uid", "0"), pw)
            s["flash"] = ("ok", f"Новый пароль для {f.get('login', '')}@{DOMAIN}. Покажем один раз.", [(pw, "пароль")])
            return self.redirect("/admin")
        elif path != "/admin":
            return self.send_html(ui.error_page(s, "Страница не найдена"), 404)
        err = mb.kv_get("last_send_error", "")
        err_ts, _, err_txt = err.partition("|")
        stats = {"sent_today": mb.sent_today(), "limit": mb.DAILY_LIMIT,
                 "relay": bool(mb.RELAY_USER and mb.RELAY_PASS), "inbound_secret": bool(INBOUND_SECRET),
                 "last_inbound": mb.kv_get("last_inbound"), "last_send_ok": mb.kv_get("last_send_ok"),
                 "last_send_error": err_txt if err_ts and float(err_ts) > float(mb.kv_get("last_send_ok") or 0) else ""}
        return self.send_html(ui.admin_page(s, mb.list_users(), DOMAIN, True, flash, gen_password(), stats, mb.user_stats()))

    def inbound(self):
        secret = self.headers.get("X-Inbound-Secret", "")
        if not INBOUND_SECRET or not hmac.compare_digest(secret, INBOUND_SECRET):
            self.send_response(403); self.end_headers(); return
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 40 * 1024 * 1024:
            self.send_response(413); self.end_headers(); return
        raw = self.rfile.read(n)
        rcpts = [x.strip() for x in (self.headers.get("X-Rcpt-To") or "").split(",") if x.strip()]
        got = mb.deliver(raw, rcpts)
        self.send_response(200 if got else 404)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"ok" if got else b"no such user")


def main():
    port = int(os.environ.get("SERVER_PORT") or os.environ.get("PORT") or 8080)
    srv = ThreadingHTTPServer(("0.0.0.0", port), App)
    srv.daemon_threads = True
    print(f"Squled Mail запущен на порту {port} (домен {DOMAIN})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
