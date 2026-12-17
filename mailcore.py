"""Работа с почтой Яндекс 360 через IMAP/SMTP. Только стандартная библиотека."""
import email, imaplib, os, re, smtplib, ssl, html
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import getaddresses, parseaddr, parsedate_to_datetime, formataddr, make_msgid, formatdate
from datetime import datetime, timezone, timedelta

IMAP_HOST = os.environ.get("IMAP_HOST", "imap.yandex.ru")
IMAP_PORT = int(os.environ.get("IMAP_PORT", "993"))
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.yandex.ru")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "465"))
TZ = timezone(timedelta(hours=int(os.environ.get("TZ_OFFSET_HOURS", "3"))))

# key -> (special-use flag, fallback name, label)
FOLDERS = [
    ("inbox", None, "INBOX", "Входящие"),
    ("sent", "\\Sent", "Sent", "Отправленные"),
    ("drafts", "\\Drafts", "Drafts", "Черновики"),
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


def connect(login, password):
    try:
        conn = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT, ssl_context=ssl.create_default_context(), timeout=20)
        conn.login(login, password)
        return conn
    except imaplib.IMAP4.error as exc:
        raise MailError("Неверный адрес или пароль. Если включена двухфакторная защита, нужен пароль приложения.") from exc
    except OSError as exc:
        raise MailError("Почтовый сервер недоступен, попробуй ещё раз.") from exc


def check_login(login, password):
    conn = connect(login, password)
    try:
        conn.logout()
    except Exception:
        pass
    return True


def _folder_map(conn):
    found = {}
    typ, data = conn.list()
    for raw in data or []:
        line = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
        m = re.match(r'\((?P<flags>[^)]*)\) (?:"[^"]*"|NIL) (?P<name>.+)$', line)
        if not m:
            continue
        name = m.group("name").strip().strip('"')
        flags = m.group("flags")
        for key, flag, _, _ in FOLDERS:
            if flag and flag.lower() in flags.lower():
                found.setdefault(key, name)
    out = {}
    for key, _, fallback, _ in FOLDERS:
        out[key] = found.get(key, fallback)
    return out


def _q(name):
    return '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _select(conn, key, readonly=True):
    fmap = _folder_map(conn)
    name = fmap.get(key, "INBOX")
    typ, _ = conn.select(_q(name), readonly=readonly)
    if typ != "OK":
        raise MailError("Папка недоступна")
    return fmap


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


def folder_counts(login, password):
    conn = connect(login, password)
    try:
        fmap = _folder_map(conn)
        out = {}
        for key in ("inbox", "drafts", "spam"):
            typ, data = conn.status(_q(fmap[key]), "(UNSEEN MESSAGES)")
            if typ == "OK" and data and data[0]:
                txt = data[0].decode() if isinstance(data[0], bytes) else str(data[0])
                m = re.search(r"UNSEEN (\d+)", txt)
                n = re.search(r"MESSAGES (\d+)", txt)
                out[key] = int(m.group(1)) if key != "drafts" else int(n.group(1)) if n else 0
        return out
    finally:
        _bye(conn)


def _bye(conn):
    try:
        conn.logout()
    except Exception:
        pass


def list_messages(login, password, key="inbox", page=1, per_page=25, query=""):
    conn = connect(login, password)
    try:
        _select(conn, key)
        if query:
            conn.literal = query.encode("utf-8")
            typ, data = conn.uid("SEARCH", "CHARSET", "UTF-8", "TEXT")
        else:
            typ, data = conn.uid("SEARCH", None, "ALL")
        uids = (data[0].split() if typ == "OK" and data and data[0] else [])
        uids.reverse()
        total = len(uids)
        chunk = uids[(page - 1) * per_page: page * per_page]
        items = []
        if chunk:
            typ, data = conn.uid("FETCH", b",".join(chunk).decode(), "(FLAGS RFC822.SIZE BODY.PEEK[]<0.16384>)")
            for i in range(0, len(data)):
                item = data[i]
                if not isinstance(item, tuple):
                    continue
                meta = item[0].decode("utf-8", "replace")
                m = re.search(r"UID (\d+)", meta)
                if not m:
                    continue
                flags = re.search(r"FLAGS \(([^)]*)\)", meta)
                flags = flags.group(1) if flags else ""
                msg = email.message_from_bytes(item[1])
                dt = _parse_date(msg.get("Date"))
                name, addr = parseaddr(_dec(msg.get("From")))
                to_name, to_addr = parseaddr(_dec(msg.get("To")))
                items.append({
                    "uid": m.group(1),
                    "from_name": name or addr,
                    "from_addr": addr,
                    "to_name": to_name or to_addr,
                    "subject": _dec(msg.get("Subject")) or "(без темы)",
                    "snippet": _snippet(msg),
                    "date": _fmt_date(dt),
                    "group": _group(dt),
                    "seen": "\\Seen" in flags,
                    "flagged": "\\Flagged" in flags,
                    "attach": _has_attachments(msg) or "multipart/mixed" in (msg.get("Content-Type") or ""),
                })
            order = {u.decode(): n for n, u in enumerate(chunk)}
            items.sort(key=lambda x: order.get(x["uid"], 0))
        return items, total
    finally:
        _bye(conn)


def get_message(login, password, key, uid):
    conn = connect(login, password)
    try:
        _select(conn, key, readonly=False)
        typ, data = conn.uid("FETCH", uid, "(FLAGS BODY[])")
        raw = next((d[1] for d in data or [] if isinstance(d, tuple)), None)
        if not raw:
            raise MailError("Письмо не найдено")
        meta = next((d[0] for d in data if isinstance(d, tuple)), b"").decode("utf-8", "replace")
        msg = email.message_from_bytes(raw)
        plain, rich = _text_of(msg)
        atts = []
        for idx, part in enumerate(msg.walk()):
            fn = part.get_filename()
            if fn and part.get_content_maintype() != "multipart":
                payload = part.get_payload(decode=True) or b""
                atts.append({"idx": idx, "name": _dec(fn), "size": len(payload), "type": part.get_content_type()})
        dt = _parse_date(msg.get("Date"))
        name, addr = parseaddr(_dec(msg.get("From")))
        return {
            "uid": uid,
            "subject": _dec(msg.get("Subject")) or "(без темы)",
            "from_name": name or addr,
            "from_addr": addr,
            "to": [a for _, a in getaddresses([_dec(msg.get("To", ""))]) if a],
            "cc": [a for _, a in getaddresses([_dec(msg.get("Cc", ""))]) if a],
            "date": dt.astimezone(TZ).strftime("%d.%m.%Y, %H:%M") if dt else "",
            "text": plain,
            "html": rich,
            "attachments": atts,
            "message_id": msg.get("Message-ID", ""),
            "references": msg.get("References", ""),
            "flagged": "\\Flagged" in meta,
        }
    finally:
        _bye(conn)


def get_attachment(login, password, key, uid, idx):
    conn = connect(login, password)
    try:
        _select(conn, key)
        typ, data = conn.uid("FETCH", uid, "(BODY.PEEK[])")
        raw = next((d[1] for d in data or [] if isinstance(d, tuple)), None)
        msg = email.message_from_bytes(raw or b"")
        for i, part in enumerate(msg.walk()):
            if i == idx and part.get_filename():
                return _dec(part.get_filename()), part.get_content_type(), part.get_payload(decode=True) or b""
        raise MailError("Вложение не найдено")
    finally:
        _bye(conn)


def set_flag(login, password, key, uid, flag, on=True):
    conn = connect(login, password)
    try:
        _select(conn, key, readonly=False)
        conn.uid("STORE", uid, "+FLAGS" if on else "-FLAGS", f"({flag})")
    finally:
        _bye(conn)


def move_to(login, password, key, uid, target):
    conn = connect(login, password)
    try:
        fmap = _select(conn, key, readonly=False)
        dest = _q(fmap[target])
        typ, _ = conn.uid("MOVE", uid, dest)
        if typ != "OK":
            conn.uid("COPY", uid, dest)
            conn.uid("STORE", uid, "+FLAGS", "(\\Deleted)")
            conn.expunge()
    finally:
        _bye(conn)


def send(login, password, display_name, to, cc, subject, body, attachments=(), in_reply_to="", references=""):
    rcpt = [a for _, a in getaddresses([to, cc]) if a]
    if not rcpt:
        raise MailError("Укажи хотя бы одного получателя")
    msg = EmailMessage()
    msg["From"] = formataddr((display_name, login)) if display_name else login
    msg["To"] = to
    if cc:
        msg["Cc"] = cc
    msg["Subject"] = subject or "(без темы)"
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=login.split("@")[-1])
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = (references + " " + in_reply_to).strip()
    msg.set_content(body or "")
    for name, ctype, data in attachments:
        maintype, _, subtype = (ctype or "application/octet-stream").partition("/")
        msg.add_attachment(data, maintype=maintype, subtype=subtype or "octet-stream", filename=name)
    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=ssl.create_default_context(), timeout=30) as s:
            s.login(login, password)
            s.send_message(msg, from_addr=login, to_addrs=rcpt)
    except smtplib.SMTPAuthenticationError as exc:
        raise MailError("Сервер не принял пароль для отправки") from exc
    except (smtplib.SMTPException, OSError) as exc:
        raise MailError(f"Не удалось отправить письмо: {exc}") from exc
