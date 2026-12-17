"""Своё почтовое хранилище Squled Mail: учётки, письма (SQLite + .eml), приём из Cloudflare, отправка через SMTP-релей."""
import sqlite3, hashlib, hmac, secrets, base64, threading, time
from contextlib import closing
from pathlib import Path
from email.parser import BytesParser
from email import policy
import email, imaplib, os, re, smtplib, ssl, html
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import getaddresses, parseaddr, parsedate_to_datetime, formataddr, make_msgid, formatdate
from datetime import datetime, timezone, timedelta

TZ = timezone(timedelta(hours=int(os.environ.get("TZ_OFFSET_HOURS", "3"))))

# key -> (special-use flag, fallback name, label)
FOLDERS = [
    ("inbox", None, "INBOX", "Входящие"),
    ("sent", "\\Sent", "Sent", "Отправленные"),
    ("drafts", "\\Drafts", "Drafts", "Черновики"),
    ("archive", "\\Archive", "Archive", "Архив"),
    ("spam", "\\Junk", "Spam", "Спам"),
    ("trash", "\\Trash", "Trash", "Корзина"),
]
LABELS = {k: lbl for k, _, _, lbl in FOLDERS}


class MailError(Exception):
    pass


def _dec(value):
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _fmt_date(dt):
    if not dt:
        return ""
    local = dt.astimezone(TZ)
    now = datetime.now(TZ)
    if local.date() == now.date():
        return local.strftime("%H:%M")
    if local.date() == (now - timedelta(days=1)).date():
        return "вчера"
    months = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
    s = f"{local.day} {months[local.month - 1]}"
    if local.year != now.year:
        s += f" {local.year}"
    return s


def _group(dt):
    if not dt:
        return "Раньше"
    local = dt.astimezone(TZ).date()
    today = datetime.now(TZ).date()
    if local == today:
        return "Сегодня"
    if local == today - timedelta(days=1):
        return "Вчера"
    if (today - local).days < 7:
        return "На этой неделе"
    return "Раньше"


def _parse_date(value):
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _text_of(msg, limit=None):
    """Достаём читаемый текст (text/plain, иначе text/html без тегов)."""
    plain, rich = None, None
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        if part.get_filename() or (part.get("Content-Disposition", "").lower().startswith("attachment")):
            continue
        ctype = part.get_content_type()
        try:
            payload = part.get_payload(decode=True) or b""
            text = payload.decode(part.get_content_charset() or "utf-8", "replace")
        except Exception:
            continue
        if ctype == "text/plain" and plain is None:
            plain = text
        elif ctype == "text/html" and rich is None:
            rich = text
    return plain, rich


def strip_html(s):
    s = re.sub(r"(?is)<(script|style|head)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"[ \t\r\f\v]+", " ", s).strip()


def _snippet(msg):
    plain, rich = _text_of(msg)
    text = plain if plain else strip_html(rich or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:160]


def _has_attachments(msg):
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        if part.get_filename():
            return True
    return False




# ---------------------------------------------------------------- хранилище
DOMAIN = os.environ.get("MAIL_DOMAIN", "squled.ru").lower()
DATA = Path(os.environ.get("DATA_DIR") or (Path(__file__).resolve().parent / "data"))
MSGS = DATA / "msgs"
RELAY_HOST = os.environ.get("SMTP_RELAY_HOST", "smtp-relay.brevo.com")
RELAY_PORT = int(os.environ.get("SMTP_RELAY_PORT", "587"))
RELAY_USER = os.environ.get("SMTP_RELAY_USER", "")
RELAY_PASS = os.environ.get("SMTP_RELAY_PASS", "")
DAILY_LIMIT = int(os.environ.get("SEND_DAILY_LIMIT", "300"))
CATCHALL = os.environ.get("CATCHALL_LOGIN", "").strip().lower()
_lock = threading.RLock()


def _db():
    DATA.mkdir(parents=True, exist_ok=True)
    MSGS.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATA / "mail.db", timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.create_function("ulower", 1, lambda v: (v or "").lower(), deterministic=True)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init():
    with _lock, closing(_db()) as c:
        c.executescript("""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, login TEXT UNIQUE NOT NULL, first TEXT, last TEXT,
  position TEXT, pw TEXT NOT NULL, is_admin INTEGER DEFAULT 0, enabled INTEGER DEFAULT 1, created INTEGER);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, folder TEXT NOT NULL,
  from_name TEXT, from_addr TEXT, to_name TEXT, subject TEXT, snippet TEXT, date INTEGER, size INTEGER,
  seen INTEGER DEFAULT 0, flagged INTEGER DEFAULT 0, attach INTEGER DEFAULT 0, path TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_msg ON messages(user_id, folder, date DESC);
CREATE TABLE IF NOT EXISTS sendlog(day TEXT PRIMARY KEY, n INTEGER);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS sessions(sid TEXT PRIMARY KEY, data TEXT NOT NULL, exp INTEGER NOT NULL);
""")
        for r in c.execute("SELECT sid, data FROM sessions").fetchall():
            d = _json.loads(r["data"])
            if d.get("password"):
                d["password"] = ""
                c.execute("UPDATE sessions SET data=? WHERE sid=?", (_json.dumps(d), r["sid"]))
        c.commit()


def kv_get(k, default=None):
    with closing(_db()) as c:
        r = c.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return r["v"] if r else default


def kv_set(k, v):
    with _lock, closing(_db()) as c:
        c.execute("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))


def fmt_ts(ts):
    """Когда было событие: 'сегодня 14:05', 'вчера 09:10', '12.12 18:00'."""
    if not ts:
        return ""
    local = datetime.fromtimestamp(float(ts), TZ)
    now = datetime.now(TZ)
    if local.date() == now.date():
        return "сегодня " + local.strftime("%H:%M")
    if local.date() == (now - timedelta(days=1)).date():
        return "вчера " + local.strftime("%H:%M")
    return local.strftime("%d.%m %H:%M")


# ---------------------------------------------------------------- пароли
def hash_pw(pw):
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 240_000)
    return f"pbkdf2$240000${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def check_pw(pw, stored):
    try:
        _, it, salt, dk = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", pw.encode(), base64.b64decode(salt), int(it))
        return hmac.compare_digest(got, base64.b64decode(dk))
    except Exception:
        return False


def local_part(addr):
    addr = (addr or "").strip().lower()
    if "@" not in addr:
        return addr
    lp, dom = addr.rsplit("@", 1)
    return lp if dom == DOMAIN else None


# ---------------------------------------------------------------- пользователи
def _user_dict(r):
    return {"id": r["id"], "nickname": r["login"], "email": f'{r["login"]}@{DOMAIN}',
            "name": {"first": r["first"] or "", "last": r["last"] or ""},
            "displayName": " ".join(filter(None, [r["first"], r["last"]])) or r["login"],
            "position": r["position"] or "", "isEnabled": bool(r["enabled"]), "isAdmin": bool(r["is_admin"])}


def list_users():
    with closing(_db()) as c:
        return [_user_dict(r) for r in c.execute("SELECT * FROM users ORDER BY is_admin DESC, login")]


def get_user(login):
    with closing(_db()) as c:
        return c.execute("SELECT * FROM users WHERE login=?", (login,)).fetchone()


def create_user(login, first, last, password, position="", is_admin=False):
    if get_user(login):
        raise MailError(f"Адрес {login}@{DOMAIN} уже занят")
    with _lock, closing(_db()) as c:
        c.execute("INSERT INTO users(login,first,last,position,pw,is_admin,enabled,created) VALUES(?,?,?,?,?,?,1,?)",
                  (login, first, last, position, hash_pw(password), int(bool(is_admin)), int(time.time())))


def set_enabled(uid, on):
    with _lock, closing(_db()) as c:
        c.execute("UPDATE users SET enabled=? WHERE id=?", (int(bool(on)), int(uid)))


def set_password(uid, pw):
    with _lock, closing(_db()) as c:
        c.execute("UPDATE users SET pw=? WHERE id=?", (hash_pw(pw), int(uid)))


def set_admin(uid, on):
    with _lock, closing(_db()) as c:
        c.execute("UPDATE users SET is_admin=? WHERE id=?", (int(bool(on)), int(uid)))


def check_login(login, password):
    lp = local_part(login)
    u = get_user(lp) if lp else None
    if not u or not check_pw(password, u["pw"]):
        raise MailError("Неверный логин или пароль")
    if not u["enabled"]:
        raise MailError("Ящик отключён. Обратись к администратору.")
    return _user_dict(u)


def _uid_of(login):
    u = get_user(local_part(login) or "")
    if not u:
        raise MailError("Ящик не найден")
    return u["id"]


# ---------------------------------------------------------------- запись писем
def _store(user_id, folder, raw, seen=False):
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    name, addr = parseaddr(_dec(msg.get("From", "")))
    to_name, to_addr = parseaddr(_dec(msg.get("To", "")))
    dt = _parse_date(msg.get("Date")) or datetime.now(timezone.utc)
    rel = f"{datetime.now():%Y%m}/{secrets.token_hex(12)}.eml"
    path = MSGS / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    with _lock, closing(_db()) as c:
        cur = c.execute("""INSERT INTO messages(user_id,folder,from_name,from_addr,to_name,subject,snippet,date,size,seen,attach,path)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (user_id, folder, name or addr, addr, to_name or to_addr, _dec(msg.get("Subject")) or "(без темы)",
                   _snippet(msg), int(dt.timestamp()), len(raw), int(seen), int(_has_attachments(msg)), rel))
        return cur.lastrowid


_local_delivery = threading.local()
_local_delivery.flag = False


def deliver(raw, rcpts):
    """Входящее письмо из Cloudflare Email Routing. rcpts: адреса из конверта."""
    targets = []
    for r in rcpts:
        lp = local_part(r)
        u = get_user(lp) if lp else None
        if u and u["enabled"]:
            targets.append(u["id"])
    if not targets and CATCHALL:
        u = get_user(CATCHALL)
        if u:
            targets.append(u["id"])
    for uid in dict.fromkeys(targets):
        _store(uid, "inbox", raw)
    if targets and not getattr(_local_delivery, "flag", False):
        kv_set("last_inbound", int(time.time()))
    return len(targets)


# ---------------------------------------------------------------- чтение
def folder_counts(login, password=None):
    uid = _uid_of(login)
    with closing(_db()) as c:
        out = {k: 0 for k in ("inbox", "drafts", "spam")}
        for r in c.execute("SELECT folder, SUM(seen=0) n, COUNT(*) t FROM messages WHERE user_id=? GROUP BY folder", (uid,)):
            if r["folder"] in out:
                out[r["folder"]] = r["t"] if r["folder"] == "drafts" else r["n"]
        return out


def list_messages(login, password=None, key="inbox", page=1, per_page=25, query=""):
    uid = _uid_of(login)
    where, args = "user_id=? AND folder=?", [uid, key]
    if query:
        like = f"%{query.lower()}%"
        where += " AND (ulower(subject) LIKE ? OR ulower(from_name) LIKE ? OR ulower(from_addr) LIKE ? OR ulower(snippet) LIKE ?)"
        args += [like] * 4
    with closing(_db()) as c:
        total = c.execute(f"SELECT COUNT(*) FROM messages WHERE {where}", args).fetchone()[0]
        rows = c.execute(f"SELECT * FROM messages WHERE {where} ORDER BY date DESC LIMIT ? OFFSET ?",
                         args + [per_page, (max(page, 1) - 1) * per_page]).fetchall()
    items = []
    for r in rows:
        dt = datetime.fromtimestamp(r["date"], timezone.utc)
        items.append({"uid": str(r["id"]), "from_name": r["from_name"], "from_addr": r["from_addr"], "to_name": r["to_name"],
                      "subject": r["subject"], "snippet": r["snippet"], "date": _fmt_date(dt), "group": _group(dt),
                      "seen": bool(r["seen"]), "flagged": bool(r["flagged"]), "attach": bool(r["attach"])})
    return items, total


def _row(login, uid_msg):
    uid = _uid_of(login)
    with closing(_db()) as c:
        r = c.execute("SELECT * FROM messages WHERE id=? AND user_id=?", (int(uid_msg), uid)).fetchone()
    if not r:
        raise MailError("Письмо не найдено")
    return r


def _load(r):
    return BytesParser(policy=policy.default).parsebytes((MSGS / r["path"]).read_bytes())


def get_message(login, password=None, key="inbox", uid=""):
    r = _row(login, uid)
    if not r["seen"]:
        with _lock, closing(_db()) as c:
            c.execute("UPDATE messages SET seen=1 WHERE id=?", (r["id"],))
    return _render(r)


def _render(r):
    msg = _load(r)
    plain, rich = _text_of(msg)
    atts, idx = [], 0
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        fn = part.get_filename()
        if fn:
            payload = part.get_payload(decode=True) or b""
            atts.append({"idx": idx, "name": _dec(fn), "size": len(payload), "type": part.get_content_type()})
            idx += 1
    name, addr = parseaddr(_dec(msg.get("From", "")))
    dt = datetime.fromtimestamp(r["date"], timezone.utc)
    return {"uid": str(r["id"]), "subject": r["subject"], "from_name": name or addr, "from_addr": addr,
            "to": [a for _, a in getaddresses([_dec(msg.get("To", ""))]) if a],
            "cc": [a for _, a in getaddresses([_dec(msg.get("Cc", ""))]) if a],
            "date": dt.astimezone(TZ).strftime("%d.%m.%Y, %H:%M"), "text": plain, "html": rich, "attachments": atts,
            "message_id": msg.get("Message-ID", ""), "references": msg.get("References", ""), "flagged": bool(r["flagged"]),
            "folder": r["folder"], "seen": bool(r["seen"]), "size": r["size"]}


def get_attachment(login, password=None, key="inbox", uid="", idx=0):
    msg = _load(_row(login, uid))
    i = 0
    for part in msg.walk():
        if part.get_content_maintype() == "multipart" or not part.get_filename():
            continue
        if i == int(idx):
            return _dec(part.get_filename()), part.get_content_type(), part.get_payload(decode=True) or b""
        i += 1
    raise MailError("Вложение не найдено")


def set_flag(login, password=None, key="inbox", uid="", flag="", on=True):
    r = _row(login, uid)
    col = {"\\Seen": "seen", "\\Flagged": "flagged"}.get(flag)
    if col:
        with _lock, closing(_db()) as c:
            c.execute(f"UPDATE messages SET {col}=? WHERE id=?", (int(bool(on)), r["id"]))


def move_to(login, password=None, key="inbox", uid="", target="trash"):
    r = _row(login, uid)
    with _lock, closing(_db()) as c:
        if r["folder"] == "trash" and target == "trash":
            c.execute("DELETE FROM messages WHERE id=?", (r["id"],))
            try:
                (MSGS / r["path"]).unlink()
            except OSError:
                pass
        else:
            c.execute("UPDATE messages SET folder=? WHERE id=?", (target, r["id"]))


# ---------------------------------------------------------------- отправка
def sent_today():
    with closing(_db()) as c:
        r = c.execute("SELECT n FROM sendlog WHERE day=?", (datetime.now(TZ).strftime("%Y-%m-%d"),)).fetchone()
        return r["n"] if r else 0


def _count_sent(n):
    day = datetime.now(TZ).strftime("%Y-%m-%d")
    with _lock, closing(_db()) as c:
        c.execute("INSERT INTO sendlog(day,n) VALUES(?,?) ON CONFLICT(day) DO UPDATE SET n=n+?", (day, n, n))


def designed(login, display_name, greeting, body, subject="", cta=None):
    """HTML+текст в фирменном шаблоне от имени сотрудника."""
    import mailtpl
    u = get_user(local_part(login) or "")
    return mailtpl.render(greeting, body, display_name or local_part(login), f"{local_part(login)}@{DOMAIN}",
                          (u["position"] if u else "") or "", subject, cta)


def send(login, password, display_name, to, cc, subject, body, attachments=(), in_reply_to="", references="",
         greeting="", design=False, cta=None, headers=None):
    sender_uid = _uid_of(login)
    sender = f"{local_part(login)}@{DOMAIN}"
    rcpt_to = [a for _, a in getaddresses([to or ""]) if a]
    rcpt_cc = [a for _, a in getaddresses([cc or ""]) if a]
    rcpts = list(dict.fromkeys(rcpt_to + rcpt_cc))
    if not rcpts:
        raise MailError("Укажи получателя")
    for a in rcpts:
        if not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", a):
            raise MailError(f"Странный адрес: {a}")
    m = EmailMessage()
    m["From"] = formataddr((display_name or local_part(login), sender))
    m["To"] = ", ".join(rcpt_to)
    if rcpt_cc:
        m["Cc"] = ", ".join(rcpt_cc)
    m["Subject"] = subject or "(без темы)"
    m["Date"] = formatdate(localtime=True)
    m["Message-ID"] = make_msgid(domain=DOMAIN)
    for hk, hv in (headers or {}).items():
        if hk in ("List-Unsubscribe", "X-Squled-Campaign") and hv:
            m[hk] = hv
    if in_reply_to:
        m["In-Reply-To"] = in_reply_to
        m["References"] = (references + " " + in_reply_to).strip()
    if design:
        html_, text = designed(login, display_name, greeting, body, subject, cta)
        m.set_content(text)
        m.add_alternative(html_, subtype="html")
    else:
        m.set_content("\n\n".join(x for x in [(greeting or "").strip(), body or ""] if x))
    for fname, ctype, data in attachments:
        maintype, _, subtype = (ctype or "application/octet-stream").partition("/")
        m.add_attachment(data, maintype=maintype, subtype=subtype or "octet-stream", filename=fname)
    raw = m.as_bytes(policy=policy.SMTP)
    local = [a for a in rcpts if local_part(a)]
    external = [a for a in rcpts if not local_part(a)]
    if external:
        if not RELAY_USER or not RELAY_PASS:
            raise MailError("Отправка наружу ещё не настроена (нет SMTP_RELAY_* в .env)")
        if sent_today() + len(external) > DAILY_LIMIT:
            raise MailError(f"Дневной лимит внешней отправки ({DAILY_LIMIT}) исчерпан, попробуй завтра")
        try:
            with smtplib.SMTP(RELAY_HOST, RELAY_PORT, timeout=30) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(RELAY_USER, RELAY_PASS)
                s.sendmail(sender, external, raw)
        except smtplib.SMTPException as exc:
            kv_set("last_send_error", f"{int(time.time())}|{exc}"[:300])
            raise MailError(f"Сервер отправки отклонил письмо: {exc}") from exc
        except OSError as exc:
            kv_set("last_send_error", f"{int(time.time())}|недоступен: {exc}"[:300])
            raise MailError("Сервер отправки недоступен, попробуй ещё раз") from exc
        _count_sent(len(external))
        kv_set("last_send_ok", int(time.time()))
    if local:
        _local_delivery.flag = True
        try:
            deliver(raw, local)
        finally:
            _local_delivery.flag = False
    _store(sender_uid, "sent", raw, seen=True)
    return True


# ---------------------------------------------------------------- админ: обзор ящиков
def user_stats():
    """id -> {total, inbox, sent, unread, last} для таблицы в админке."""
    out = {}
    with closing(_db()) as c:
        for r in c.execute("""SELECT user_id, COUNT(*) total, SUM(folder='inbox') inbox, SUM(folder='sent') sent,
                              SUM(folder='inbox' AND seen=0) unread, MAX(date) last FROM messages GROUP BY user_id"""):
            out[r["user_id"]] = {"total": r["total"], "inbox": r["inbox"] or 0, "sent": r["sent"] or 0,
                                 "unread": r["unread"] or 0, "last": r["last"]}
    return out


def get_user_by_id(uid):
    with closing(_db()) as c:
        r = c.execute("SELECT * FROM users WHERE id=?", (int(uid),)).fetchone()
    if not r:
        raise MailError("Ящик не найден")
    return _user_dict(r)


def admin_list(user_id, folder="all", query="", page=1, per_page=40):
    where, args = "user_id=?", [int(user_id)]
    if folder in LABELS:
        where += " AND folder=?"
        args.append(folder)
    if query:
        like = f"%{query.lower()}%"
        where += " AND (ulower(subject) LIKE ? OR ulower(from_name) LIKE ? OR ulower(from_addr) LIKE ? OR ulower(to_name) LIKE ? OR ulower(snippet) LIKE ?)"
        args += [like] * 5
    with closing(_db()) as c:
        total = c.execute(f"SELECT COUNT(*) FROM messages WHERE {where}", args).fetchone()[0]
        counts = {r["folder"]: r["n"] for r in c.execute(
            "SELECT folder, COUNT(*) n FROM messages WHERE user_id=? GROUP BY folder", (int(user_id),))}
        rows = c.execute(f"SELECT * FROM messages WHERE {where} ORDER BY date DESC LIMIT ? OFFSET ?",
                         args + [per_page, (max(page, 1) - 1) * per_page]).fetchall()
    items = []
    for r in rows:
        dt = datetime.fromtimestamp(r["date"], timezone.utc)
        items.append({"id": r["id"], "folder": r["folder"], "folder_label": LABELS.get(r["folder"], r["folder"]),
                      "out": r["folder"] in ("sent", "drafts"), "from_name": r["from_name"], "from_addr": r["from_addr"],
                      "to_name": r["to_name"], "subject": r["subject"], "snippet": r["snippet"], "date": _fmt_date(dt),
                      "full_date": dt.astimezone(TZ).strftime("%d.%m.%Y %H:%M"), "seen": bool(r["seen"]),
                      "attach": bool(r["attach"])})
    counts["all"] = sum(counts.values())
    return items, total, counts


def admin_message(msg_id):
    """Письмо для просмотра администратором (не помечает прочитанным)."""
    with closing(_db()) as c:
        r = c.execute("SELECT * FROM messages WHERE id=?", (int(msg_id),)).fetchone()
    if not r:
        raise MailError("Письмо не найдено")
    m = _render(r)
    m["user_id"] = r["user_id"]
    return m, r


def admin_attachment(msg_id, idx):
    with closing(_db()) as c:
        r = c.execute("SELECT * FROM messages WHERE id=?", (int(msg_id),)).fetchone()
    if not r:
        raise MailError("Письмо не найдено")
    msg = _load(r)
    i = 0
    for part in msg.walk():
        if part.get_content_maintype() == "multipart" or not part.get_filename():
            continue
        if i == int(idx):
            return _dec(part.get_filename()), part.get_content_type(), part.get_payload(decode=True) or b""
        i += 1
    raise MailError("Вложение не найдено")


# ---------------------------------------------------------------- черновики
def _build(login, display_name, to, cc, subject, body, attachments=()):
    sender = f"{local_part(login)}@{DOMAIN}"
    m = EmailMessage()
    m["From"] = formataddr((display_name or local_part(login), sender))
    if to:
        m["To"] = to
    if cc:
        m["Cc"] = cc
    m["Subject"] = subject or "(без темы)"
    m["Date"] = formatdate(localtime=True)
    m["Message-ID"] = make_msgid(domain=DOMAIN)
    m.set_content(body or "")
    for fname, ctype, data in attachments:
        maintype, _, subtype = (ctype or "application/octet-stream").partition("/")
        m.add_attachment(data, maintype=maintype, subtype=subtype or "octet-stream", filename=fname)
    return m


def save_draft(login, display_name, to, cc, subject, body, attachments=(), draft_id="", greeting="", design=True):
    uid = _uid_of(login)
    m = _build(login, display_name, to, cc, subject, body, attachments)
    if greeting:
        m["X-Squled-Greeting"] = greeting
    m["X-Squled-Design"] = "1" if design else "0"
    raw = m.as_bytes(policy=policy.SMTP)
    if draft_id:
        delete_message(login, draft_id, only_folder="drafts")
    return _store(uid, "drafts", raw, seen=True)


def delete_message(login, msg_id, only_folder=None):
    try:
        r = _row(login, msg_id)
    except MailError:
        return
    if only_folder and r["folder"] != only_folder:
        return
    with _lock, closing(_db()) as c:
        c.execute("DELETE FROM messages WHERE id=?", (r["id"],))
    try:
        (MSGS / r["path"]).unlink()
    except OSError:
        pass


def get_draft(login, msg_id):
    r = _row(login, msg_id)
    if r["folder"] != "drafts":
        raise MailError("Это не черновик")
    msg = _load(r)
    plain, rich = _text_of(msg)
    return {"id": r["id"], "to": _dec(msg.get("To", "")), "cc": _dec(msg.get("Cc", "")),
            "subject": "" if r["subject"] == "(без темы)" else r["subject"], "body": plain or strip_html(rich or ""),
            "greeting": _dec(msg.get("X-Squled-Greeting", "")), "design": msg.get("X-Squled-Design", "1") != "0"}


# ---------------------------------------------------------------- сессии (переживают перезапуск)
import json as _json


def session_save(sid, data):
    keep = {k: v for k, v in data.items() if k not in ("flash", "password")}
    with _lock, closing(_db()) as c:
        c.execute("INSERT INTO sessions(sid,data,exp) VALUES(?,?,?) ON CONFLICT(sid) DO UPDATE SET data=excluded.data, exp=excluded.exp",
                  (hashlib.sha256(sid.encode()).hexdigest(), _json.dumps(keep), int(data["exp"])))


def session_load(sid):
    with closing(_db()) as c:
        r = c.execute("SELECT data, exp FROM sessions WHERE sid=?", (hashlib.sha256(sid.encode()).hexdigest(),)).fetchone()
    if not r or r["exp"] < time.time():
        return None
    d = _json.loads(r["data"])
    d["flash"] = None
    return d


def session_drop(sid):
    with _lock, closing(_db()) as c:
        c.execute("DELETE FROM sessions WHERE sid=? OR exp<?", (hashlib.sha256(sid.encode()).hexdigest(), int(time.time())))
