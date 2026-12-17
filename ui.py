"""HTML-шаблоны Squled Mail. Всё пользовательское экранируется через e()."""
import html
from urllib.parse import quote
from icons import ICONS, LOGO_PATH
from mailcore import FOLDERS, LABELS

AV_COLORS = ["#8FB0FF", "#FFD66B", "#C3B1FF", "#8FE3C8", "#FFB89A", "#FF9EC4", "#B9BCC8"]


def e(v):
    return html.escape("" if v is None else str(v), quote=True)


def ic(name, size=18, color="#BBBFCC", width=1.7, fill="none"):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="{fill}" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


def logo(size=40):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 40 40" aria-label="Squled"><rect width="40" height="40" rx="12" fill="#1242D2"/>'
            f'<path d="{LOGO_PATH}" fill="#fff" transform="translate(9 9) scale(.22)"/></svg>')


def mark():
    return f'<svg class="mark" viewBox="0 0 100 100" aria-hidden="true"><path d="{LOGO_PATH}" fill="#1242D2"/></svg>'


def initials(name):
    import re as _re
    words = _re.findall(r"[^\W\d_]+", (name or "").split("@")[0], _re.UNICODE)
    skip = {"ооо", "ип", "зао", "оао", "ао", "llc", "inc", "ltd", "team", "команда"}
    words = [w for w in words if w.lower() not in skip] or words
    return ("".join(w[0] for w in words[:2]) or "?").upper()


def avatar(name, seed=""):
    c = AV_COLORS[sum(map(ord, seed or name or "?")) % len(AV_COLORS)]
    return f'<div class="av" style="background:{c}">{e(initials(name))}</div>'


def size_fmt(n):
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.0f} {unit}" if unit == "Б" else f"{n:.1f} {unit}".replace(".0 ", " ")
        n /= 1024


FONTS = ""


def page(title, body, cls=""):
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="dark">
<title>{e(title)} · Squled Mail</title><link rel="icon" href="/static/icon.svg">{FONTS}
<link rel="stylesheet" href="/static/style.css"></head><body class="{cls}">{body}{footer()}</body></html>"""


def footer():
    return ('<footer class="foot"><div class="wrap"><span>© 2026 Squled Studios</span>'
            '<a href="/privacy">Политика конфиденциальности</a>'
            '<span class="dim">Сайт использует только технический cookie для входа. Аналитики и счётчиков нет.</span></div></footer>')


def flash_html(flash):
    if not flash:
        return ""
    kind, text = flash
    return f'<div class="flash {kind}">{ic("check" if kind == "ok" else "x", 16, "#7C9CFF" if kind == "ok" else "#FF6B6B", 2)}{e(text)}</div>'


def header(user, admin=False):
    name = user.get("name") or user["email"]
    if user.get("admin_only"):
        return f"""<header class="top"><div class="wrap"><div class="bar">
<a class="brand" href="/admin">{logo(36)}<div><b>Squled <span>Admin</span></b><small>squled studios</small></div></a>
<div class="acct"><div class="av me">{ic("key", 14, "#fff", 2)}</div><span>Администратор</span></div>
<div class="icons"><form method="post" action="/logout" class="inline"><input type="hidden" name="csrf" value="{e(user["csrf"])}">
<button class="ib" title="Выйти">{ic("logout", 17)}</button></form></div></div></div></header>"""
    right = (f'<a class="ib hide-m" href="/admin" title="Админка">{ic("users", 17)}</a>' if user.get("is_admin") and not admin else "")
    right += (f'<a class="ib" href="/" title="Почта">{ic("mail", 17)}</a>' if admin else
              f'<a class="ib hide-m" href="javascript:location.reload()" title="Обновить">{ic("refresh", 17)}</a>'
              f'<a class="btn" href="/compose">{ic("pen", 16, "#fff", 1.9)}<span class="hide-m">Написать</span></a>')
    right += (f'<form method="post" action="/logout" class="inline"><input type="hidden" name="csrf" value="{e(user["csrf"])}">'
              f'<button class="ib" title="Выйти">{ic("logout", 17)}</button></form>')
    return f"""<header class="top"><div class="wrap"><div class="bar">
<a class="brand" href="/">{logo(36)}<div><b>Squled <span>{'Admin' if admin else 'Mail'}</span></b><small>squled studios</small></div></a>
<div class="acct"><div class="av me">{e(initials(name))}</div><span>{e(user['email'])}</span></div>
<div class="icons">{right}</div></div></div></header>"""


def login_page(error="", email="", admin=False, domain="", admin_link=False):
    title = "Вход в админку" if admin else "Вход в почту"
    sub = "Пароль администратора из настроек сервера" if admin else f"Логин или адрес на {domain}" if domain else "Рабочий адрес Squled Studios"
    email_field = "" if admin else f"""<label class="inp"><span>Почта</span>
<input name="email" type="text" autocomplete="username" autocapitalize="none" spellcheck="false" required value="{e(email)}" placeholder="wenry или wenry@{e(domain or 'squled.ru')}"></label>"""
    err = f'<div class="flash err" style="margin:0 0 14px">{e(error)}</div>' if error else ""
    body = f"""<div class="auth">{mark()}
<div class="corner">{logo(34)}<div style="text-align:left"><div class="disp" style="font-size:14px;font-weight:600">Squled Studios</div><div class="mono dim" style="font-size:10.5px">production</div></div></div>
<div class="box"><div style="display:flex;justify-content:center">{logo(60)}</div>
<h1>{title}</h1><p class="sub">{e(sub)}</p>
<form class="form" method="post">{err}{email_field}
<label class="inp"><span>Пароль</span><input name="password" type="password" autocomplete="current-password" required placeholder="••••••••••"></label>
{'' if admin else '<label class="consent"><input type="checkbox" name="consent" required><span>Даю согласие на обработку моих персональных данных в соответствии с <a href="/privacy" target="_blank">Политикой конфиденциальности</a></span></label>'}
<button class="btn lg">Войти {ic("right", 17, "#fff", 2)}</button></form>
<div class="hint">{'Нет доступа? Напиши администратору.' if not admin else '<a href="/login">Вход в почту</a>'}</div></div></div>"""
    return page(title, body, "auth-page")


def tabs(active, counts, q=""):
    out = []
    for key, _, _, label in FOLDERS:
        icon = {"inbox": "inbox", "sent": "send", "drafts": "file", "spam": "shield", "trash": "trash"}[key]
        on = key == active
        n = counts.get(key)
        badge = f'<span class="badge{" y" if key == "inbox" and not on else ""}">{n}</span>' if n else ""
        out.append(f'<a class="tab{" on" if on else ""}" href="/f/{key}">{ic(icon, 16, "#7C9CFF" if on else "#8C90A0")}{label}{badge}</a>')
    search = f"""<form class="search" action="/f/{active}">{ic("search", 15, "#6B6F80")}
<input name="q" value="{e(q)}" placeholder="Поиск по письмам"><span class="kbd hide-m">/</span></form>"""
    return f'<nav class="tabs">{"".join(out)}<div class="spacer"></div>{search}</nav>'


def inbox_page(user, key, items, total, page_n, per_page, counts, q="", flash=None):
    rows, last = [], None
    for m in items:
        if m["group"] != last and not q:
            rows.append(f'<div class="grp">{e(m["group"])}</div>')
            last = m["group"]
        who = m["to_name"] if key in ("sent", "drafts") else m["from_name"]
        icons = ""
        if m["attach"]:
            icons += ic("clip", 15, "#6B6F80")
        if m["flagged"]:
            icons += ic("star", 15, "#FFCC4D", 1.6, "#FFCC4D")
        rows.append(f"""<a class="row{'' if m['seen'] else ' unread'}" href="/m/{key}/{e(m['uid'])}">
<span class="dot"></span>{avatar(who, m['from_addr'])}<span class="from">{e(who)}</span>
<span class="subj"><b>{e(m['subject'])}</b><i>{' — ' + e(m['snippet']) if m['snippet'] else ''}</i></span>
<span class="meta">{icons}<time>{e(m['date'])}</time></span></a>""")
    if not rows:
        rows = [f'<div class="empty">{ic("inbox", 34, "#2A2A36", 1.5)}<h3>{"Ничего не нашлось" if q else "Здесь пока пусто"}</h3>'
                f'<div>{"Попробуй другой запрос" if q else "Новые письма появятся здесь"}</div></div>']
    first = (page_n - 1) * per_page + (1 if total else 0)
    lastn = min(page_n * per_page, total)
    qs = f"&q={quote(q)}" if q else ""
    prev = f'<a class="ib sm" href="/f/{key}?p={page_n-1}{qs}">{ic("left", 15)}</a>' if page_n > 1 else ""
    nxt = f'<a class="ib sm" href="/f/{key}?p={page_n+1}{qs}">{ic("right", 15)}</a>' if lastn < total else ""
    body = f"""{header(user)}<main class="wrap">{flash_html(flash)}{tabs(key, counts, q)}
<div class="card">{''.join(rows)}</div>
<div class="pager"><span>{first}–{lastn} из {total}</span><div>{prev}{nxt}</div></div></main>"""
    return page(LABELS[key], body)


def letter_page(user, key, m, flash=None):
    csrf = e(user["csrf"])
    act = lambda action, icon, title, color="#BBBFCC", fill="none": (
        f'<form method="post" action="/m/{key}/{e(m["uid"])}/{action}" class="inline"><input type="hidden" name="csrf" value="{csrf}">'
        f'<button title="{title}">{ic(icon, 17, color, 1.7, fill)}</button></form>')
    star = act("unstar", "star", "Убрать из важных", "#FFCC4D", "#FFCC4D") if m["flagged"] else act("star", "star", "В важные")
    pill = (act("archive", "archive", "В архив") + act("unread", "mailopen", "Сделать непрочитанным") + star +
            (act("delete", "trash", "В корзину") if key != "trash" else "") + '<span class="sep"></span>' +
            f'<a href="/compose?fwd={key}:{e(m["uid"])}" title="Переслать">{ic("forward", 17)}</a>')
    if m["html"]:
        body = f'<iframe class="htmlmail" sandbox="" referrerpolicy="no-referrer" srcdoc="{e(m["html"])}"></iframe>'
    else:
        body = f'<div class="body">{e(m["text"] or "")}</div>'
    atts = "".join(
        f'<a class="att" href="/a/{key}/{e(m["uid"])}/{a["idx"]}"><div class="ext">{e((a["name"].rsplit(".",1)[-1] if "." in a["name"] else "FILE")[:4].upper())}</div>'
        f'<div class="nm">{e(a["name"])}<small>{size_fmt(a["size"])}</small></div>{ic("download", 16, "#8C90A0")}</a>' for a in m["attachments"])
    to = ", ".join(m["to"] + m["cc"])
    re_subj = m["subject"] if m["subject"].lower().startswith("re:") else "Re: " + m["subject"]
    reply = f"""<form class="reply" method="post" action="/send" enctype="multipart/form-data">
<input type="hidden" name="csrf" value="{csrf}"><input type="hidden" name="to" value="{e(m['from_addr'])}">
<input type="hidden" name="subject" value="{e(re_subj)}"><input type="hidden" name="in_reply_to" value="{e(m['message_id'])}">
<input type="hidden" name="references" value="{e(m['references'])}"><input type="hidden" name="back" value="/m/{key}/{e(m['uid'])}">
<div style="display:flex;align-items:center;gap:10px;margin:0 0 10px 4px">{ic("reply", 16, "#7C9CFF")}<span class="t2">Ответ для <b style="color:var(--text);font-weight:500">{e(m['from_name'])}</b></span></div>
<textarea name="body" placeholder="Напиши ответ…" required></textarea>
<div class="foot"><span class="btn ghost filebtn">{ic("clip", 16)}Файлы<input type="file" name="files" multiple></span>
<div class="spacer"></div><span class="kbd hide-m">Ctrl ↵</span><button class="btn">Отправить {ic("send", 15, "#fff", 1.9)}</button></div></form>"""
    label_chip = f'<span class="chip"><i></i>{e(LABELS[key])}</span>'
    if m["attachments"]:
        label_chip += f'<span class="chip y"><i></i>{len(m["attachments"])} влож.</span>'
    body_html = f"""{header(user)}<main class="wrap">{flash_html(flash)}
<div class="toolbar"><a class="btn ghost" href="/f/{key}">{ic("back", 16)}{e(LABELS[key])}</a><div class="spacer"></div><div class="pill">{pill}</div></div>
<article class="card letter"><h1>{e(m['subject'])}</h1><div class="chips">{label_chip}</div>
<div class="sender">{avatar(m['from_name'], m['from_addr'])}<div class="who"><b>{e(m['from_name'])}</b><span class="mono">{e(m['from_addr'])}</span>
<div class="to">кому: {e(to or user['email'])}</div></div><div class="mono muted" style="font-size:12.5px;text-align:right">{e(m['date'])}</div></div>
{body}{f'<div class="atts">{atts}</div>' if atts else ''}{reply if key not in ("sent", "drafts") else ''}</article><div style="height:50px"></div></main>
<script>document.addEventListener('keydown',function(ev){{if((ev.ctrlKey||ev.metaKey)&&ev.key==='Enter'){{var f=document.activeElement&&document.activeElement.form;if(f)f.requestSubmit();}}}});</script>"""
    return page(m["subject"], body_html)


def compose_page(user, to="", subject="", body="", flash=None):
    csrf = e(user["csrf"])
    html_ = f"""{header(user)}<main class="wrap">{flash_html(flash)}
<div class="toolbar"><a class="btn ghost" href="/">{ic("back", 16)}Входящие</a><div class="spacer"></div></div>
<form class="card" method="post" action="/send" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{csrf}">
<div class="field" style="height:64px"><b style="font-size:17px;font-weight:600">Новое письмо</b></div>
<div class="field"><label>От</label><input value="{e(user.get('name') or '')} <{e(user['email'])}>" disabled></div>
<div class="field"><label>Кому</label><input name="to" value="{e(to)}" placeholder="name@example.com, ещё@адрес.ru" required autofocus></div>
<div class="field"><label>Копия</label><input name="cc" placeholder="необязательно"></div>
<div class="field"><label>Тема</label><input name="subject" value="{e(subject)}" placeholder="О чём письмо"></div>
<textarea name="body" placeholder="Текст письма…">{e(body)}</textarea>
<div class="foot"><span class="btn ghost filebtn">{ic("clip", 16)}Прикрепить<input type="file" name="files" multiple></span>
<div class="spacer"></div><span class="kbd hide-m">Ctrl ↵</span><button class="btn">Отправить {ic("send", 15, "#fff", 1.9)}</button></div></form></main>
<script>document.addEventListener('keydown',function(ev){{if((ev.ctrlKey||ev.metaKey)&&ev.key==='Enter'){{var f=document.querySelector('form.card');if(f)f.requestSubmit();}}}});</script>"""
    return page("Новое письмо", html_)


def admin_page(user, users, domain, configured, flash=None, suggested_pw="", stats=None):
    csrf = e(user["csrf"])
    if not configured:
        rows = f'<div class="empty">{ic("key", 32, "#2A2A36", 1.5)}<h3>Админка не подключена к Яндекс 360</h3><div>Добавь Y360_ORG_ID и Y360_TOKEN в .env на сервере (см. README).</div></div>'
    else:
        trs = []
        for u in users:
            on = u.get("isEnabled", True)
            name = u.get("displayName") or " ".join(filter(None, [u.get("name", {}).get("first"), u.get("name", {}).get("last")])) or u.get("nickname")
            toggle = (f'<form method="post" action="/admin/toggle" class="inline"><input type="hidden" name="csrf" value="{csrf}">'
                      f'<input type="hidden" name="uid" value="{e(u.get("id"))}"><input type="hidden" name="on" value="{0 if on else 1}">'
                      f'<button class="btn {"danger" if on else "ghost"}" style="height:34px;padding:0 14px">{ic("power", 14, "#FF6B6B" if on else "#BBBFCC", 2)}{"Отключить" if on else "Включить"}</button></form>')
            admin_badge = ' <span class="badge y" style="display:inline-grid;margin-left:6px">admin</span>' if u.get("isAdmin") else ""
            reset = (f'<form method="post" action="/admin/reset" class="inline"><input type="hidden" name="csrf" value="{csrf}">'
                     f'<input type="hidden" name="uid" value="{e(u.get("id"))}"><input type="hidden" name="login" value="{e(u.get("nickname"))}">'
                     f'<button class="btn ghost" style="height:34px;padding:0 14px;margin-right:8px">{ic("key", 14, "#BBBFCC", 2)}<span class="hide-m">Новый пароль</span></button></form>')
            trs.append(f"""<tr><td><div style="display:flex;align-items:center;gap:12px">{avatar(name, u.get('email',''))}<div><div style="font-weight:500">{e(name)}{admin_badge}</div>
<div class="mono muted" style="font-size:12px">{e(u.get('email'))}</div></div></div></td><td class="hide-m t2">{e(u.get('position') or '—')}</td>
<td><span class="status{'' if on else ' off'}"><i></i>{'активен' if on else 'отключён'}</span></td><td style="text-align:right;white-space:nowrap">{reset}{toggle}</td></tr>""")
        rows = (f'<table class="table"><tr><th>Сотрудник</th><th class="hide-m">Должность</th><th>Статус</th><th></th></tr>{"".join(trs)}</table>'
                if trs else f'<div class="empty"><h3>Пока нет сотрудников</h3></div>')
    form = f"""<form class="card newbox" method="post" action="/admin/create"><input type="hidden" name="csrf" value="{csrf}">
<h2>Новый ящик</h2><div class="grid2">
<label class="inp"><span>Имя</span><input name="first" required placeholder="Анна"></label>
<label class="inp"><span>Фамилия</span><input name="last" required placeholder="Морозова"></label></div>
<label class="inp"><span>Адрес</span><div class="addr"><input name="nickname" required pattern="[a-z0-9._-]+" placeholder="anna" autocomplete="off"><em>@{e(domain)}</em></div></label>
<div class="grid2"><label class="inp"><span>Пароль (покажем один раз)</span><input name="password" required minlength="10" value="{e(suggested_pw)}" autocomplete="new-password"></label>
<label class="inp"><span>Должность</span><input name="position" placeholder="необязательно"></label></div>
<div style="display:flex;gap:10px;align-items:center;margin-top:4px"><button class="btn">{ic("plus", 16, "#fff", 2)}Создать ящик</button>
<label class="consent" style="margin:0 0 0 6px"><input type="checkbox" name="is_admin"><span>Администратор</span></label>
<span class="dim hide-m" style="font-size:12.5px;margin-left:auto">Вход: логин + пароль на этом сайте.</span></div></form>""" if configured else ""
    body = f"""{header(user, admin=True)}<main class="wrap">{flash_html(flash)}
<div class="toolbar"><div><div style="font:600 22px/1.2 var(--sans)">Сотрудники и ящики</div><div class="muted" style="font-size:13px;margin-top:4px">Домен {e(domain)}</div></div></div>
{form}{_stats(stats)}<div class="card">{rows}</div><div style="height:50px"></div></main>"""
    return page("Админка", body)


def error_page(user, text):
    body = (header(user) if user else "") + f'<main class="wrap"><div class="card empty" style="margin-top:20px">{ic("x", 30, "#FF6B6B", 1.6)}<h3>{e(text)}</h3><div><a class="btn ghost" href="/" style="margin-top:14px">На главную</a></div></div></main>'
    return page("Ошибка", body)


def privacy_page(op, domain):
    name = e(op["name"]); site = e(domain)
    req = lambda v, ph: e(v) if v else f'<mark>{ph}</mark>'
    body = f"""<div class="legal wrap"><a class="brand" href="/login">{logo(36)}<div><b>Squled <span>Mail</span></b><small>squled studios</small></div></a>
<h1>Политика обработки персональных данных</h1>
<p class="dim">Редакция от {e(op["updated"])}. Действует для сервиса корпоративной почты на домене {site}.</p>
<h2>1. Оператор</h2>
<p>Оператор персональных данных: {name}. ИНН: {req(op["inn"], "ИНН")}. ОГРН/ОГРНИП: {req(op["ogrn"], "ОГРН")}. Адрес: {req(op["address"], "адрес")}. Связь по вопросам персональных данных: {req(op["email"], "email")}.</p>
<p>Политика составлена в соответствии с Федеральным законом от 27.07.2006 № 152-ФЗ «О персональных данных».</p>
<h2>2. Чьи данные мы обрабатываем</h2>
<p>Сервис предназначен только для сотрудников и подрядчиков {name}, которым выдан рабочий почтовый ящик. Публичной регистрации, форм заказа и подписки нет.</p>
<h2>3. Какие данные и зачем</h2>
<ul>
<li><b>Учётные данные:</b> рабочий адрес электронной почты, фамилия и имя, должность (если указана администратором). Цель: создание и ведение рабочего ящика, вход в сервис.</li>
<li><b>Пароль:</b> хранится только в виде необратимого хеша (PBKDF2-SHA256), сам пароль не хранится и не пишется в журналы.</li>
<li><b>Переписка:</b> письма, вложения, адреса отправителей и получателей. Цель: работа электронной почты. Письма хранятся на сервере сервиса.</li>
<li><b>Технические данные:</b> IP-адрес и время запросов. Цель: защита от подбора пароля и обеспечение безопасности. Хранятся в памяти сервера не дольше 10 минут.</li>
</ul>
<h2>4. Правовые основания</h2>
<p>Согласие субъекта (ст. 9 152-ФЗ), исполнение трудового или гражданско-правового договора с {name} (п. 5 ч. 1 ст. 6 152-ФЗ), законные интересы оператора по обеспечению безопасности информационных систем.</p>
<h2>5. Передача третьим лицам</h2>
<ul>
<li><b>Cloudflare, Inc.</b> (США): приём входящих писем для домена (Email Routing), защищённое соединение и защита от атак. Это трансграничная передача.</li>
<li><b>Сервис отправки писем</b> {req(op.get("relay",""), "наименование и страна сервиса отправки")}: доставка исходящих писем внешним получателям.</li>
<li><b>Хостинг сервиса</b>, на котором работает веб-интерфейс: {req(op.get("hosting",""), "наименование хостинга и страна размещения сервера")}.</li>
</ul>
<p>Данные не продаются и не используются для рекламы. Иным лицам данные передаются только по требованию закона.</p>
<h2>6. Cookie</h2>
<p>Используется один технический cookie <code>sq_sid</code>: он нужен, чтобы вы оставались в почте после входа, и удаляется после выхода. Аналитических и рекламных cookie, счётчиков и пикселей нет.</p>
<h2>7. Сроки хранения</h2>
<p>Учётная запись хранится, пока действует договор с сотрудником, и удаляется или блокируется после его прекращения, если закон не требует хранить дольше. Сессии удаляются при выходе или через 12 часов.</p>
<h2>8. Защита данных</h2>
<p>Шифрование соединения (HTTPS), защита от подделки запросов (CSRF), ограничение попыток входа, изоляция HTML-писем, доступ к администрированию только у уполномоченных лиц, резервное копирование конфигурации сервера.</p>
<h2>9. Ваши права</h2>
<p>Вы вправе узнать, какие данные о вас обрабатываются, потребовать их уточнения, блокирования или удаления, отозвать согласие и обжаловать действия оператора в Роскомнадзоре или суде (ст. 14, 21 152-ФЗ). Запрос направляйте на {req(op["email"], "email")}. Ответим в течение 10 рабочих дней (срок может быть продлён на 5 рабочих дней с уведомлением о причинах).</p>
<h2>10. Изменения</h2>
<p>Актуальная редакция всегда доступна по адресу <a href="/privacy">{site}/privacy</a>.</p></div>"""
    return page("Политика конфиденциальности", body, "legal-page")


def _stats(st):
    if not st:
        return ""
    def pill(ok, on, off):
        return f'<span class="status{"" if ok else " off"}"><i></i>{on if ok else off}</span>'
    return (f'<div class="card" style="display:flex;flex-wrap:wrap;gap:10px 28px;align-items:center;padding:16px 22px;margin-bottom:14px">'
            f'<div><div class="dim" style="font-size:12px">Приём писем</div>{pill(st["inbound"], "подключён", "не настроен")}</div>'
            f'<div><div class="dim" style="font-size:12px">Отправка наружу</div>{pill(st["relay"], "подключена", "не настроена")}</div>'
            f'<div><div class="dim" style="font-size:12px">Отправлено сегодня</div><b class="mono">{st["sent_today"]} / {st["limit"]}</b></div></div>')
