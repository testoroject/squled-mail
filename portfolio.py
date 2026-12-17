"""Портфолио Squled Studios: проекты, медиа (картинки и видео), партнёры. SQLite + файлы в DATA_DIR/portfolio."""
import json, os, re, secrets, shutil, sqlite3, threading, time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("DATA_DIR") or (ROOT / "data"))
FILES = DATA / "portfolio"
SEED = ROOT / "portfolio_seed"
_lock = threading.RLock()
IMG = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif", "avif": "image/avif"}
VID = {"mp4": "video/mp4", "webm": "video/webm", "mov": "video/quicktime", "m4v": "video/mp4"}
TYPES = {**IMG, **VID}


class PortfolioError(Exception):
    pass


def _db():
    DATA.mkdir(parents=True, exist_ok=True)
    FILES.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DATA / "mail.db", timeout=30, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init():
    with _lock, closing(_db()) as c:
        c.executescript("""
CREATE TABLE IF NOT EXISTS pf_projects(id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL, tagline TEXT,
  description TEXT, tags TEXT, color TEXT, year TEXT, client TEXT, avatar TEXT, cover TEXT, sort INTEGER DEFAULT 0,
  published INTEGER DEFAULT 1, created INTEGER);
CREATE TABLE IF NOT EXISTS pf_media(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL, kind TEXT NOT NULL, file TEXT NOT NULL,
  poster TEXT, caption TEXT, wide INTEGER DEFAULT 0, sort INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS pf_partners(id INTEGER PRIMARY KEY, name TEXT NOT NULL, handle TEXT, url TEXT, logo TEXT,
  label TEXT, sort INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS pf_settings(k TEXT PRIMARY KEY, v TEXT);
""")
        seeded = c.execute("SELECT v FROM pf_settings WHERE k='seeded'").fetchone()
    if not seeded:
        try:
            _seed()
        except Exception:
            import traceback
            traceback.print_exc()
    _clean_v1()


def _clean_v1():
    """Убираем сгенерированные аватарки и старый заголовок (один раз)."""
    with _lock, closing(_db()) as c:
        if c.execute("SELECT v FROM pf_settings WHERE k='clean_v1'").fetchone():
            return
        for fn in ("seed-av-stella-avatar.webp", "seed-av-elara-avatar.webp", "seed-av-xrocket-avatar.webp"):
            c.execute("UPDATE pf_projects SET avatar='' WHERE avatar=?", (fn,))
        c.execute("DELETE FROM pf_settings WHERE k='headline' AND v=?", ("Делаем продукты, которые хочется открывать",))
        c.execute("UPDATE pf_partners SET label='' WHERE name='PGON'")
        c.execute("INSERT INTO pf_settings(k,v) VALUES('clean_v1','1') ON CONFLICT(k) DO UPDATE SET v='1'")
        c.commit()


# ---------------------------------------------------------------- файлы
def kind_of(name):
    ext = (name or "").rsplit(".", 1)[-1].lower()
    if ext in IMG:
        return "image"
    if ext in VID:
        return "video"
    return None


def save_file(name, data):
    ext = (name or "").rsplit(".", 1)[-1].lower()
    if ext not in TYPES:
        raise PortfolioError("Можно загружать только JPG, PNG, WEBP, GIF, AVIF, MP4, WEBM, MOV")
    if not data:
        raise PortfolioError("Пустой файл")
    fn = f"{secrets.token_hex(10)}.{ext}"
    (FILES / fn).write_bytes(data)
    return fn


def file_path(fn):
    if not re.fullmatch(r"[a-f0-9]{20}\.[a-z0-9]{2,5}|seed-[a-z0-9-]+\.[a-z0-9]{2,5}", fn or ""):
        return None, None
    p = FILES / fn
    return (p, TYPES.get(fn.rsplit(".", 1)[-1].lower())) if p.exists() else (None, None)


def _drop_file(fn):
    if fn:
        p, _ = file_path(fn)
        if p:
            try:
                p.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------- настройки
DEFAULTS = {"headline": "Работы Squled Studios",
            "subtitle": "Дизайн финтех-приложений, Telegram Mini Apps, айдентика, 3D и моушн. Работаем с криптокошельками, обменниками и игровыми проектами.",
            "contact_tg": "wesfwceo", "contact_email": "", "partners_title": "Сотрудничаем с крупным криптокошельком"}


def settings():
    with closing(_db()) as c:
        got = {r["k"]: r["v"] for r in c.execute("SELECT k, v FROM pf_settings")}
    return {k: got.get(k, v) for k, v in DEFAULTS.items()}


def set_settings(d):
    with _lock, closing(_db()) as c:
        for k in DEFAULTS:
            if k in d:
                c.execute("INSERT INTO pf_settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, d[k].strip()))


# ---------------------------------------------------------------- проекты
def _p(r):
    d = dict(r)
    d["tags"] = [t.strip() for t in (r["tags"] or "").split(",") if t.strip()]
    return d


def slugify(s):
    tr = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя", ["a","b","v","g","d","e","e","zh","z","i","y","k","l","m","n","o","p","r","s","t","u","f","h","c","ch","sh","sch","","y","","e","yu","ya"]))
    s = "".join(tr.get(ch, ch) for ch in (s or "").lower())
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:48] or secrets.token_hex(3)


def projects(only_published=True):
    q = "SELECT * FROM pf_projects" + (" WHERE published=1" if only_published else "") + " ORDER BY sort, id"
    with closing(_db()) as c:
        rows = [_p(r) for r in c.execute(q)]
        counts = {r["project_id"]: (r["n"], r["v"]) for r in c.execute(
            "SELECT project_id, COUNT(*) n, SUM(kind='video') v FROM pf_media GROUP BY project_id")}
    for p in rows:
        p["media_count"], p["video_count"] = counts.get(p["id"], (0, 0))
    return rows


def project(slug_or_id, only_published=True):
    with closing(_db()) as c:
        r = c.execute("SELECT * FROM pf_projects WHERE slug=? OR id=?", (str(slug_or_id), str(slug_or_id))).fetchone()
        if not r or (only_published and not r["published"]):
            return None
        p = _p(r)
        p["media"] = [dict(m) for m in c.execute("SELECT * FROM pf_media WHERE project_id=? ORDER BY sort, id", (r["id"],))]
    return p


def save_project(pid, f, avatar=None, cover=None):
    title = (f.get("title") or "").strip()
    if not title:
        raise PortfolioError("Нужно название проекта")
    slug = slugify(f.get("slug") or title)
    color = f.get("color", "#1242D2").strip()
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        color = "#1242D2"
    vals = {"slug": slug, "title": title[:80], "tagline": (f.get("tagline") or "").strip()[:200],
            "description": (f.get("description") or "").strip()[:6000], "tags": ",".join(t.strip() for t in (f.get("tags") or "").split(",") if t.strip())[:300],
            "color": color, "year": (f.get("year") or "").strip()[:12], "client": (f.get("client") or "").strip()[:80],
            "published": 1 if f.get("published") == "on" else 0}
    with _lock, closing(_db()) as c:
        clash = c.execute("SELECT id FROM pf_projects WHERE slug=? AND id<>?", (slug, int(pid or 0))).fetchone()
        if clash:
            raise PortfolioError(f"Адрес /portfolio/{slug} уже занят другим проектом")
        if pid:
            old = c.execute("SELECT avatar, cover FROM pf_projects WHERE id=?", (int(pid),)).fetchone()
            if not old:
                raise PortfolioError("Проект не найден")
            if avatar:
                vals["avatar"] = avatar
                _drop_file(old["avatar"])
            if cover:
                vals["cover"] = cover
                _drop_file(old["cover"])
            c.execute(f"UPDATE pf_projects SET {', '.join(k + '=?' for k in vals)} WHERE id=?", list(vals.values()) + [int(pid)])
            return int(pid)
        vals.update(avatar=avatar, cover=cover, created=int(time.time()),
                    sort=(c.execute("SELECT COALESCE(MAX(sort),0)+1 FROM pf_projects").fetchone()[0]))
        cur = c.execute(f"INSERT INTO pf_projects({', '.join(vals)}) VALUES({', '.join('?' * len(vals))})", list(vals.values()))
        return cur.lastrowid


def delete_project(pid):
    p = project(pid, only_published=False)
    if not p:
        return
    for m in p["media"]:
        _drop_file(m["file"]); _drop_file(m["poster"])
    _drop_file(p["avatar"]); _drop_file(p["cover"])
    with _lock, closing(_db()) as c:
        c.execute("DELETE FROM pf_media WHERE project_id=?", (p["id"],))
        c.execute("DELETE FROM pf_projects WHERE id=?", (p["id"],))


def _move(table, rid, direction, scope_sql="", scope_args=()):
    with _lock, closing(_db()) as c:
        rows = [r["id"] for r in c.execute(f"SELECT id FROM {table} {scope_sql} ORDER BY sort, id", scope_args)]
        if int(rid) not in rows:
            return
        i = rows.index(int(rid)); j = i + (-1 if direction == "up" else 1)
        if 0 <= j < len(rows):
            rows[i], rows[j] = rows[j], rows[i]
        for n, x in enumerate(rows):
            c.execute(f"UPDATE {table} SET sort=? WHERE id=?", (n, x))


def move_project(pid, direction):
    _move("pf_projects", pid, direction)


def add_media(pid, fname, data, caption="", poster=None):
    k = kind_of(fname)
    if not k:
        raise PortfolioError("Неподдерживаемый формат файла")
    fn = save_file(fname, data)
    with _lock, closing(_db()) as c:
        n = c.execute("SELECT COALESCE(MAX(sort),0)+1 FROM pf_media WHERE project_id=?", (int(pid),)).fetchone()[0]
        c.execute("INSERT INTO pf_media(project_id,kind,file,poster,caption,sort) VALUES(?,?,?,?,?,?)", (int(pid), k, fn, poster, caption[:200], n))


def media_row(mid):
    with closing(_db()) as c:
        return c.execute("SELECT * FROM pf_media WHERE id=?", (int(mid),)).fetchone()


def update_media(mid, caption=None, wide=None):
    with _lock, closing(_db()) as c:
        if caption is not None:
            c.execute("UPDATE pf_media SET caption=? WHERE id=?", (caption[:200], int(mid)))
        if wide is not None:
            c.execute("UPDATE pf_media SET wide=? WHERE id=?", (int(bool(wide)), int(mid)))


def delete_media(mid):
    r = media_row(mid)
    if r:
        _drop_file(r["file"]); _drop_file(r["poster"])
        with _lock, closing(_db()) as c:
            c.execute("DELETE FROM pf_media WHERE id=?", (int(mid),))


def move_media(mid, direction):
    r = media_row(mid)
    if r:
        _move("pf_media", mid, direction, "WHERE project_id=?", (r["project_id"],))


def set_cover_from_media(mid):
    r = media_row(mid)
    if r and r["kind"] == "image":
        fn = save_file(r["file"], (FILES / r["file"]).read_bytes())
        with _lock, closing(_db()) as c:
            old = c.execute("SELECT cover FROM pf_projects WHERE id=?", (r["project_id"],)).fetchone()
            c.execute("UPDATE pf_projects SET cover=? WHERE id=?", (fn, r["project_id"]))
        _drop_file(old["cover"] if old else None)


# ---------------------------------------------------------------- партнёры
def partners():
    with closing(_db()) as c:
        return [dict(r) for r in c.execute("SELECT * FROM pf_partners ORDER BY sort, id")]


def save_partner(pid, f, logo=None):
    name = (f.get("name") or "").strip()
    if not name:
        raise PortfolioError("Нужно название партнёра")
    handle = (f.get("handle") or "").strip().lstrip("@")[:40]
    url = (f.get("url") or "").strip()[:300]
    if url and not re.match(r"https?://", url):
        url = "https://" + url
    if not url and handle:
        url = f"https://t.me/{handle}"
    vals = {"name": name[:60], "handle": handle, "url": url, "label": (f.get("label") or "").strip()[:120]}
    with _lock, closing(_db()) as c:
        if pid:
            if logo:
                old = c.execute("SELECT logo FROM pf_partners WHERE id=?", (int(pid),)).fetchone()
                vals["logo"] = logo
                _drop_file(old["logo"] if old else None)
            c.execute(f"UPDATE pf_partners SET {', '.join(k + '=?' for k in vals)} WHERE id=?", list(vals.values()) + [int(pid)])
        else:
            vals["logo"] = logo
            vals["sort"] = c.execute("SELECT COALESCE(MAX(sort),0)+1 FROM pf_partners").fetchone()[0]
            c.execute(f"INSERT INTO pf_partners({', '.join(vals)}) VALUES({', '.join('?' * len(vals))})", list(vals.values()))


def delete_partner(pid):
    with _lock, closing(_db()) as c:
        r = c.execute("SELECT logo FROM pf_partners WHERE id=?", (int(pid),)).fetchone()
        c.execute("DELETE FROM pf_partners WHERE id=?", (int(pid),))
    _drop_file(r["logo"] if r else None)


# ---------------------------------------------------------------- стартовое наполнение
def _seed_file(name, prefix="seed-"):
    if not name:
        return None
    src = SEED / name
    if not src.is_file():
        return None
    fn = prefix + re.sub(r"[^a-z0-9.-]", "-", name.lower())
    shutil.copyfile(src, FILES / fn)
    return fn


def _seed():
    spec = SEED / "seed.json"
    with _lock, closing(_db()) as c:
        if spec.exists() and not c.execute("SELECT 1 FROM pf_projects LIMIT 1").fetchone():
            d = json.loads(spec.read_text(encoding="utf-8"))
            for i, p in enumerate(d.get("projects", [])):
                cur = c.execute("""INSERT INTO pf_projects(slug,title,tagline,description,tags,color,year,client,avatar,cover,sort,published,created)
                                   VALUES(?,?,?,?,?,?,?,?,?,?,?,1,?)""",
                                (p["slug"], p["title"], p.get("tagline", ""), p.get("description", ""), ",".join(p.get("tags", [])),
                                 p.get("color", "#1242D2"), p.get("year", ""), p.get("client", ""), _seed_file(p.get("avatar", ""), "seed-av-"),
                                 _seed_file(p.get("cover", ""), "seed-cv-"), i, int(time.time())))
                for j, m in enumerate(p.get("media", [])):
                    fn = _seed_file(m["file"])
                    if fn:
                        c.execute("INSERT INTO pf_media(project_id,kind,file,poster,caption,wide,sort) VALUES(?,?,?,?,?,?,?)",
                                  (cur.lastrowid, kind_of(fn), fn, _seed_file(m.get("poster", ""), "seed-ps-"), m.get("caption", ""), int(m.get("wide", 0)), j))
            for i, pr in enumerate(d.get("partners", [])):
                c.execute("INSERT INTO pf_partners(name,handle,url,logo,label,sort) VALUES(?,?,?,?,?,?)",
                          (pr["name"], pr.get("handle", ""), pr.get("url", ""), _seed_file(pr.get("logo", "")), pr.get("label", ""), i))
        c.execute("INSERT INTO pf_settings(k,v) VALUES('seeded','1') ON CONFLICT(k) DO UPDATE SET v='1'")
