"""Шаблоны раздела /portfolio и админки портфолио."""
import hashlib, html, pathlib, re
from ui import e, ic, logo, page, header, flash_html, CSS_V
import portfolio as pf

PF_V = hashlib.md5((pathlib.Path(__file__).resolve().parent / "portfolio.css").read_bytes()).hexdigest()[:8]


def media_url(fn):
    return f"/p/f/{e(fn)}" if fn else ""


def _paras(text):
    return "".join(f"<p>{e(p).replace(chr(10), '<br>')}</p>" for p in re.split(r"\n\s*\n", text or "") if p.strip())


def _avatar(p, size=56):
    if p.get("avatar"):
        return f'<img class="pav" src="{media_url(p["avatar"])}" width="{size}" height="{size}" alt="" loading="lazy">'
    return f'<span class="pav letter" style="--c:{e(p.get("color") or "#1242D2")};width:{size}px;height:{size}px">{e((p["title"] or "?")[:1])}</span>'


def _shell(title, body, desc="", og_image=""):
    og = (f'<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">'
          f'<meta name="description" content="{e(desc)}"><meta property="og:type" content="website">'
          + (f'<meta property="og:image" content="{e(og_image)}">' if og_image else ""))
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark"><title>{e(title)}</title>{og}<link rel="icon" href="/static/icon.svg">
<link rel="stylesheet" href="/static/style.css?v={CSS_V}"><link rel="stylesheet" href="/static/portfolio.css?v={PF_V}"></head>
<body class="pf">{body}<script>{PUBLIC_JS}</script></body></html>"""


def _nav(st, back=False):
    tg = st.get("contact_tg")
    cta = (f'<a class="btn pf-cta" href="https://t.me/{e(tg)}" target="_blank" rel="noopener">Обсудить проект {ic("right", 15, "#fff", 2)}</a>' if tg else
           (f'<a class="btn pf-cta" href="mailto:{e(st["contact_email"])}">Обсудить проект {ic("right", 15, "#fff", 2)}</a>' if st.get("contact_email") else ""))
    return f"""<header class="pf-nav"><div class="pf-wrap pf-bar">
<a class="brand" href="/portfolio">{logo(36)}<div><b>Squled <span>Studios</span></b><small>portfolio</small></div></a>
<nav class="pf-links">{'<a href="/portfolio">← Все работы</a>' if back else '<a href="#works">Работы</a><a href="#partners">Партнёры</a>'}</nav>
<div class="spacer"></div>{cta}</div></header>"""


def _foot(st):
    tg = st.get("contact_tg")
    return f"""<footer class="pf-foot"><div class="pf-wrap"><div class="pf-foot-in">
<div class="brand">{logo(32)}<div><b>Squled <span>Studios</span></b><small>production</small></div></div>
<div class="spacer"></div>{f'<a href="https://t.me/{e(tg)}" target="_blank" rel="noopener">Telegram @{e(tg)}</a>' if tg else ''}
{f'<a href="mailto:{e(st["contact_email"])}">{e(st["contact_email"])}</a>' if st.get("contact_email") else ''}
<a href="/privacy">Политика конфиденциальности</a><span class="dim">© 2026 Squled Studios</span></div></div></footer>"""


def _partners(st, partners):
    if not partners:
        return ""
    cards = []
    for pr in partners:
        logo_html = (f'<img src="{media_url(pr["logo"])}" alt="{e(pr["name"])}" loading="lazy">' if pr.get("logo")
                     else f'<span class="pl-letter">{e(pr["name"][:1])}</span>')
        href = pr.get("url") or (f"https://t.me/{pr['handle']}" if pr.get("handle") else "")
        tag = "a" if href else "div"
        attrs = f' href="{e(href)}" target="_blank" rel="noopener"' if href else ""
        cards.append(f"""<{tag} class="partner reveal"{attrs}><div class="pl">{logo_html}</div>
<div class="pt"><b>{e(pr['name'])}</b>{f'<span>{e(pr["label"])}</span>' if pr.get('label') else ''}</div>
{f'<span class="handle">@{e(pr["handle"])} {ic("right", 14, "currentColor", 2)}</span>' if pr.get('handle') else ''}</{tag}>""")
    return f"""<section class="pf-partners" id="partners"><div class="pf-wrap">
<div class="eyebrow reveal">Партнёры</div><h2 class="reveal">{e(st['partners_title'])}</h2>
<div class="partners">{''.join(cards)}</div></div></section>"""


def index_page(projects, partners, st):
    tags = []
    for p in projects:
        for t in p["tags"]:
            if t not in tags:
                tags.append(t)
    media_total = sum(p["media_count"] for p in projects)
    cards = []
    for i, p in enumerate(projects):
        cover = (f'<img src="{media_url(p["cover"])}" alt="{e(p["title"])}" loading="{"eager" if i < 2 else "lazy"}">' if p.get("cover")
                 else '<div class="nocover"></div>')
        chips = "".join(f'<span class="chip-t">{e(t)}</span>' for t in p["tags"][:3])
        badge = f'<span class="vbadge">{ic("eye", 12, "#fff", 2)}моушн</span>' if p.get("video_count") else ""
        cards.append(f"""<a class="work reveal{' big' if i == 0 else ''}" href="/portfolio/{e(p['slug'])}" style="--c:{e(p['color'] or '#1242D2')}"
 data-tags="{e('|'.join(p['tags']))}"><div class="wimg">{cover}{badge}</div>
<div class="wmeta">{_avatar(p, 46)}<div class="wt"><b>{e(p['title'])}</b><span>{e(p['tagline'])}</span></div>
<span class="warrow">{ic("right", 18, "currentColor", 2)}</span></div><div class="wchips">{chips}</div></a>""")
    filters = '<button class="flt on" data-f="">Все</button>' + "".join(f'<button class="flt" data-f="{e(t)}">{e(t)}</button>' for t in tags)
    marquee = " ".join(f"<span>{e(t)}</span><i>✦</i>" for t in (tags or ["Design"]) * 3)
    body = f"""{_nav(st)}<main>
<section class="pf-hero"><div class="pf-glow"></div><div class="pf-wrap">
<div class="eyebrow reveal">Портфолио · Squled Studios</div>
<h1 class="reveal">{e(st['headline'])}</h1><p class="lead reveal">{e(st['subtitle'])}</p>
<div class="stats reveal"><div><b data-count="{len(projects)}">{len(projects)}</b><span>проектов</span></div>
<div><b data-count="{media_total}">{media_total}</b><span>работ в кейсах</span></div><div><b>2026</b><span>свежие релизы</span></div></div>
</div></section>
<div class="marquee" aria-hidden="true"><div class="mq">{marquee}{marquee}</div></div>
<section class="pf-wrap" id="works"><div class="filters reveal">{filters}</div><div class="works">{''.join(cards)}</div>
{'' if projects else '<div class="empty"><h3>Скоро здесь будут работы</h3></div>'}</section>
{_partners(st, partners)}</main>{_foot(st)}"""
    og = media_url(projects[0]["cover"]) if projects and projects[0].get("cover") else ""
    return _shell("Портфолио · Squled Studios", body, st["subtitle"], og)


def project_page(p, nxt, st):
    meta = "".join(f'<div><span>{k}</span><b>{e(v)}</b></div>' for k, v in (("Клиент", p.get("client")), ("Год", p.get("year")),
                                                                             ("Направление", ", ".join(p["tags"]))) if v)
    items = []
    for m in p["media"]:
        cap = f'<figcaption>{e(m["caption"])}</figcaption>' if m.get("caption") else ""
        if m["kind"] == "video":
            poster = f' poster="{media_url(m["poster"])}"' if m.get("poster") else ""
            items.append(f"""<figure class="gi reveal{' wide' if m['wide'] else ''} vid"><div class="gv">
<video src="{media_url(m['file'])}"{poster} muted loop playsinline autoplay preload="metadata"></video>
<button type="button" class="vbtn" data-full="{media_url(m['file'])}" title="На весь экран">{ic("eye", 16, "#fff", 2)}</button></div>{cap}</figure>""")
        else:
            items.append(f"""<figure class="gi reveal{' wide' if m['wide'] else ''}"><button type="button" class="gimg" data-lb="{media_url(m['file'])}" data-cap="{e(m.get('caption') or '')}">
<img src="{media_url(m['file'])}" alt="{e(m.get('caption') or p['title'])}" loading="lazy"></button>{cap}</figure>""")
    nxt_html = ""
    if nxt:
        nxt_html = f"""<a class="next reveal" href="/portfolio/{e(nxt['slug'])}" style="--c:{e(nxt['color'] or '#1242D2')}">
<span class="eyebrow">Следующий проект</span><div class="nx">{_avatar(nxt, 64)}<div><b>{e(nxt['title'])}</b><span>{e(nxt['tagline'])}</span></div>
<span class="warrow">{ic("right", 22, "currentColor", 2)}</span></div>{f'<img src="{media_url(nxt["cover"])}" alt="" loading="lazy">' if nxt.get('cover') else ''}</a>"""
    tg = st.get("contact_tg")
    body = f"""{_nav(st, back=True)}<main style="--c:{e(p['color'] or '#1242D2')}">
<section class="case-hero"><div class="pf-glow c"></div><div class="pf-wrap">
<div class="case-head reveal">{_avatar(p, 72)}<div><div class="eyebrow">Кейс</div><h1>{e(p['title'])}</h1></div></div>
<p class="lead reveal">{e(p['tagline'])}</p><div class="case-meta reveal">{meta}</div></div></section>
{f'<div class="pf-wrap"><div class="case-cover reveal"><img src="{media_url(p["cover"])}" alt="{e(p["title"])}"></div></div>' if p.get('cover') else ''}
<section class="pf-wrap case-body"><div class="desc reveal">{_paras(p['description'])}</div></section>
<section class="pf-wrap"><div class="gallery">{''.join(items)}</div></section>
<section class="pf-wrap">{nxt_html}
{f'<div class="case-cta reveal"><h2>Хочешь так же?</h2><a class="btn pf-cta lg" href="https://t.me/{e(tg)}" target="_blank" rel="noopener">Написать в Telegram {ic("right", 16, "#fff", 2)}</a></div>' if tg else ''}</section>
</main>{_foot(st)}<div class="lb" id="lb" hidden><button class="lbx" data-x title="Закрыть">{ic("x", 20, "#fff", 2)}</button>
<button class="lbp" data-p title="Назад">{ic("left", 22, "#fff", 2)}</button><button class="lbn" data-n title="Вперёд">{ic("right", 22, "#fff", 2)}</button>
<div class="lbin"><img alt=""><video controls playsinline></video></div><div class="lbcap"></div></div>"""
    return _shell(f"{p['title']} · Портфолио Squled Studios", body, p.get("tagline") or "", media_url(p.get("cover")))


PUBLIC_JS = r"""
(function(){
var RM=matchMedia('(prefers-reduced-motion: reduce)').matches;
var io=('IntersectionObserver' in window)&&!RM?new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting){x.target.classList.add('in');io.unobserve(x.target)}})},{rootMargin:'0px 0px -8% 0px',threshold:.08}):null;
document.querySelectorAll('.reveal').forEach(function(el,i){if(io){el.style.transitionDelay=(Math.min(i%6,5)*60)+'ms';io.observe(el)}else el.classList.add('in')});
var nav=document.querySelector('.pf-nav');function sc(){nav&&nav.classList.toggle('scrolled',scrollY>10)}addEventListener('scroll',sc,{passive:true});sc();
/* count up */
document.querySelectorAll('[data-count]').forEach(function(b){var n=+b.getAttribute('data-count');if(RM||!n)return;var t0=null;b.textContent='0';
 function step(t){if(!t0)t0=t;var k=Math.min(1,(t-t0)/1100);b.textContent=Math.round(n*(1-Math.pow(1-k,3)));if(k<1)requestAnimationFrame(step)}setTimeout(function(){requestAnimationFrame(step)},350)});
/* filters */
var fl=document.querySelectorAll('.flt');fl.forEach(function(b){b.onclick=function(){fl.forEach(function(x){x.classList.toggle('on',x===b)});var f=b.getAttribute('data-f');
 document.querySelectorAll('.work').forEach(function(w){var ok=!f||w.getAttribute('data-tags').split('|').indexOf(f)>-1;w.classList.toggle('hide',!ok)})}});
/* tilt + spotlight */
if(!RM&&matchMedia('(hover:hover)').matches){document.querySelectorAll('.work,.partner').forEach(function(w){
 w.addEventListener('pointermove',function(ev){var r=w.getBoundingClientRect(),x=(ev.clientX-r.left)/r.width,y=(ev.clientY-r.top)/r.height;
  w.style.setProperty('--mx',(x*100)+'%');w.style.setProperty('--my',(y*100)+'%');w.style.transform='perspective(900px) rotateX('+((.5-y)*4)+'deg) rotateY('+((x-.5)*5)+'deg) translateY(-4px)'});
 w.addEventListener('pointerleave',function(){w.style.transform=''})})}
/* video: click toggles */
document.querySelectorAll('.gv video').forEach(function(v){v.addEventListener('click',function(){v.paused?v.play():v.pause()});
 if(io){var vo=new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting)v.play().catch(function(){});else v.pause()})});vo.observe(v)}});
/* lightbox */
var lb=document.getElementById('lb');if(!lb)return;var img=lb.querySelector('img'),vid=lb.querySelector('video'),cap=lb.querySelector('.lbcap');
var list=[].slice.call(document.querySelectorAll('[data-lb],[data-full]')),cur=0;
function show(i){cur=(i+list.length)%list.length;var el=list[cur],src=el.getAttribute('data-lb')||el.getAttribute('data-full'),isV=el.hasAttribute('data-full');
 img.hidden=isV;vid.hidden=!isV;if(isV){vid.src=src;vid.play().catch(function(){})}else{vid.pause();img.src=src}
 cap.textContent=(el.getAttribute('data-cap')||'')+(list.length>1?'   '+(cur+1)+' / '+list.length:'');lb.hidden=false;document.body.style.overflow='hidden';requestAnimationFrame(function(){lb.classList.add('on')})}
function hide(){lb.classList.remove('on');vid.pause();setTimeout(function(){lb.hidden=true;document.body.style.overflow=''},220)}
list.forEach(function(el,i){el.addEventListener('click',function(){show(i)})});
lb.querySelector('[data-x]').onclick=hide;lb.querySelector('[data-p]').onclick=function(){show(cur-1)};lb.querySelector('[data-n]').onclick=function(){show(cur+1)};
lb.addEventListener('click',function(ev){if(ev.target===lb||ev.target.classList.contains('lbin'))hide()});
addEventListener('keydown',function(ev){if(lb.hidden)return;if(ev.key==='Escape')hide();if(ev.key==='ArrowLeft')show(cur-1);if(ev.key==='ArrowRight')show(cur+1)});
var sx=null;lb.addEventListener('touchstart',function(ev){sx=ev.touches[0].clientX},{passive:true});lb.addEventListener('touchend',function(ev){if(sx==null)return;var dx=ev.changedTouches[0].clientX-sx;if(Math.abs(dx)>50)show(cur+(dx<0?1:-1));sx=null});
})();
"""


# ====================================================================== админка
def admin_tabs(active):
    t = [("/admin", "users", "Сотрудники", "users"), ("/admin/portfolio", "image", "Портфолио", "portfolio")]
    return '<nav class="seg">' + "".join(
        f'<a class="{"on" if k == active else ""}" href="{h}">{ic(i, 15, "currentColor", 1.8)}{lbl}</a>' for h, i, lbl, k in t) + '</nav>'


def _file_input(name, label, current="", accept="image/*", round_=False):
    prev = (f'<img src="{media_url(current)}" alt="">' if current else ic("image", 22, "#5E6273", 1.6))
    return (f'<label class="upl{" round" if round_ else ""}"><span class="upl-prev">{prev}</span><span class="upl-t"><b>{label}</b>'
            f'<small>{"Заменить" if current else "Выбрать файл"}</small></span><input type="file" name="{name}" accept="{accept}" data-preview></label>')


def admin_portfolio_page(user, projects, partners, st, flash=None):
    csrf = e(user["csrf"])
    rows = []
    for i, p in enumerate(projects):
        mv = lambda d, icon, dis: (f'<form method="post" action="/admin/portfolio/{p["id"]}/move" class="inline"><input type="hidden" name="csrf" value="{csrf}">'
                                   f'<input type="hidden" name="dir" value="{d}"><button class="ib sm" {"disabled" if dis else ""} title="{"Выше" if d == "up" else "Ниже"}">{ic(icon, 14)}</button></form>')
        rows.append(f"""<div class="pf-row{'' if p['published'] else ' draft'}"><div class="pr-cover" style="--c:{e(p['color'] or '#1242D2')}">{f'<img src="{media_url(p["cover"])}" alt="">' if p.get('cover') else ''}</div>
<div class="pr-main">{_avatar(p, 40)}<div style="min-width:0"><b>{e(p['title'])}</b>{'' if p['published'] else '<span class="tag">черновик</span>'}
<div class="dim pr-sub">{e(p['tagline'] or '')}</div><div class="pr-stat mono">{p['media_count']} медиа · /portfolio/{e(p['slug'])}</div></div></div>
<div class="pr-act">{mv("up", "up", i == 0)}{mv("down", "down", i == len(projects) - 1)}
<a class="ib sm" href="/portfolio/{e(p['slug'])}" target="_blank" title="Открыть на сайте">{ic("eye", 15)}</a>
<a class="btn ghost sm" href="/admin/portfolio/{p['id']}">{ic("pen", 14)}Редактировать</a></div></div>""")
    prows = []
    for pr in partners:
        prows.append(f"""<form class="pt-row" method="post" action="/admin/partners/{pr['id']}" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{csrf}">
{_file_input("logo", "Лого", pr.get("logo") or "", round_=True)}
<label class="inp"><span>Название</span><input name="name" value="{e(pr['name'])}" required></label>
<label class="inp"><span>Telegram</span><input name="handle" value="{e(pr.get('handle') or '')}" placeholder="pgon"></label>
<label class="inp"><span>Подпись</span><input name="label" value="{e(pr.get('label') or '')}" placeholder="Криптокошелёк"></label>
<label class="inp"><span>Ссылка</span><input name="url" value="{e(pr.get('url') or '')}" placeholder="https://t.me/…"></label>
<div class="pt-btns"><button class="btn sm">Сохранить</button><button class="btn danger sm" name="delete" value="1" formnovalidate data-confirm="Удалить партнёра {e(pr['name'])}?">Удалить</button></div></form>""")
    body = f"""{header(user, admin=True)}<main class="wrap" data-csrf="{csrf}">{flash_html(flash)}
<div class="toolbar">{admin_tabs("portfolio")}<div class="spacer"></div>
<a class="btn ghost" href="/portfolio" target="_blank">{ic("eye", 15)}<span class="hide-m">Открыть /portfolio</span></a>
<button type="button" class="btn" data-open="#newpr">{ic("plus", 16, "#fff", 2)}<span>Новый проект</span></button></div>
<div class="card pf-list">{''.join(rows) or '<div class="empty"><h3>Проектов пока нет</h3><div>Добавь первый кейс</div></div>'}</div>
<div class="sec-h"><h2>Партнёры</h2><span class="dim">Блок внизу страницы портфолио</span></div>
<div class="card pad">{''.join(prows)}
<details class="add-pt"><summary>{ic("plus", 15)}Добавить партнёра</summary>
<form class="pt-row" method="post" action="/admin/partners/new" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{csrf}">
{_file_input("logo", "Лого", round_=True)}<label class="inp"><span>Название</span><input name="name" required placeholder="PGON"></label>
<label class="inp"><span>Telegram</span><input name="handle" placeholder="pgon"></label><label class="inp"><span>Подпись</span><input name="label" placeholder="Криптокошелёк"></label>
<label class="inp"><span>Ссылка</span><input name="url" placeholder="необязательно"></label><div class="pt-btns"><button class="btn sm">Добавить</button></div></form></details></div>
<div class="sec-h"><h2>Тексты страницы</h2></div>
<form class="card pad" method="post" action="/admin/portfolio/settings"><input type="hidden" name="csrf" value="{csrf}">
<label class="inp"><span>Заголовок</span><input name="headline" value="{e(st['headline'])}"></label>
<label class="inp"><span>Подзаголовок</span><textarea class="ta" name="subtitle" rows="3">{e(st['subtitle'])}</textarea></label>
<div class="grid2"><label class="inp"><span>Telegram для связи (без @)</span><input name="contact_tg" value="{e(st['contact_tg'])}"></label>
<label class="inp"><span>Почта для связи</span><input name="contact_email" value="{e(st['contact_email'])}" placeholder="hello@squled.ru"></label></div>
<label class="inp"><span>Заголовок блока партнёров</span><input name="partners_title" value="{e(st['partners_title'])}"></label>
<button class="btn">Сохранить тексты</button></form><div style="height:40px"></div></main>
<dialog class="dlg sm" id="newpr"><form method="post" action="/admin/portfolio/new"><input type="hidden" name="csrf" value="{csrf}">
<div class="dlg-h"><h2>Новый проект</h2><button type="button" class="ib sm" data-close>{ic("x", 16)}</button></div>
<label class="inp"><span>Название</span><input name="title" required placeholder="Stella Wallet"></label>
<label class="inp"><span>Коротко о проекте</span><input name="tagline" placeholder="Премиальный криптокошелёк"></label>
<input type="hidden" name="published" value="on"><input type="hidden" name="color" value="#1242D2">
<button class="btn lg">{ic("plus", 16, "#fff", 2)}Создать и перейти к загрузке</button></form></dialog>
<script>{ADMIN_PF_JS}</script>"""
    return page("Портфолио", body, "admin-page")


def admin_project_page(user, p, flash=None):
    csrf = e(user["csrf"])
    media = []
    for i, m in enumerate(p["media"]):
        thumb = (f'<video src="{media_url(m["file"])}" muted loop playsinline preload="metadata"' + (f' poster="{media_url(m["poster"])}"' if m.get("poster") else "") + '></video>'
                 if m["kind"] == "video" else f'<img src="{media_url(m["file"])}" alt="" loading="lazy">')
        media.append(f"""<div class="md" data-id="{m['id']}"><div class="md-th">{thumb}{'<span class="vbadge">видео</span>' if m['kind'] == 'video' else ''}</div>
<input class="md-cap" value="{e(m.get('caption') or '')}" placeholder="Подпись" data-mid="{m['id']}">
<div class="md-act"><button type="button" class="ib sm" data-mact="up" title="Выше" {"disabled" if i == 0 else ""}>{ic("up", 14)}</button>
<button type="button" class="ib sm" data-mact="down" title="Ниже" {"disabled" if i == len(p['media']) - 1 else ""}>{ic("down", 14)}</button>
<button type="button" class="ib sm{' on' if m['wide'] else ''}" data-mact="wide" title="Во всю ширину">{ic("list", 14)}</button>
{f'<button type="button" class="ib sm" data-mact="cover" title="Сделать обложкой">{ic("star", 14)}</button>' if m['kind'] == 'image' else ''}
<div class="spacer"></div><button type="button" class="ib sm danger-ib" data-mact="delete" title="Удалить">{ic("trash", 14, "#FF6B6B")}</button></div></div>""")
    body = f"""{header(user, admin=True)}<main class="wrap" data-csrf="{csrf}" data-pid="{p['id']}">{flash_html(flash)}
<div class="toolbar"><a class="btn ghost" href="/admin/portfolio">{ic("back", 16)}Портфолио</a><div class="spacer"></div>
<a class="btn ghost" href="/portfolio/{e(p['slug'])}" target="_blank">{ic("eye", 15)}<span class="hide-m">Посмотреть</span></a></div>
<form class="card pad pf-edit" method="post" action="/admin/portfolio/{p['id']}" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{csrf}">
<div class="pe-top">{_file_input("avatar", "Аватар", p.get("avatar") or "", round_=True)}{_file_input("cover", "Обложка / баннер", p.get("cover") or "")}</div>
<div class="grid2"><label class="inp"><span>Название</span><input name="title" value="{e(p['title'])}" required></label>
<label class="inp"><span>Адрес страницы</span><div class="addr"><em style="padding:0 0 0 14px">/portfolio/</em><input name="slug" value="{e(p['slug'])}" style="padding-left:2px"></div></label></div>
<label class="inp"><span>Коротко о проекте</span><input name="tagline" value="{e(p['tagline'] or '')}"></label>
<label class="inp"><span>Описание (пустая строка = новый абзац)</span><textarea class="ta" name="description" rows="6">{e(p['description'] or '')}</textarea></label>
<div class="grid3"><label class="inp"><span>Теги через запятую</span><input name="tags" value="{e(', '.join(p['tags']))}" placeholder="Fintech, Mobile App"></label>
<label class="inp"><span>Клиент</span><input name="client" value="{e(p.get('client') or '')}"></label>
<label class="inp"><span>Год</span><input name="year" value="{e(p.get('year') or '')}"></label></div>
<div class="pe-bottom"><label class="color-l"><input type="color" name="color" value="{e(p['color'] or '#1242D2')}"><span>Акцентный цвет</span></label>
<label class="switch-l"><input type="checkbox" name="published" {'checked' if p['published'] else ''}><i></i><span>Опубликован</span></label>
<div class="spacer"></div><button class="btn danger sm" formaction="/admin/portfolio/{p['id']}/delete" formnovalidate data-confirm="Удалить проект {e(p['title'])} со всеми файлами?">Удалить проект</button>
<button class="btn">Сохранить</button></div></form>
<div class="sec-h"><h2>Галерея</h2><span class="dim">{len(p['media'])} файлов · картинки JPG/PNG/WEBP/GIF, видео MP4/WEBM/MOV</span></div>
<label class="drop" id="drop"><input type="file" id="files" multiple accept="image/*,video/mp4,video/webm,video/quicktime">
{ic("plus", 26, "#7C9CFF", 1.6)}<b>Перетащи сюда баннеры, скрины и видео</b><span>или нажми, чтобы выбрать. Большие картинки сожмём автоматически</span>
<div class="drop-prog" hidden><i></i><span></span></div></label>
<div class="mgrid">{''.join(media) or '<div class="empty sm" style="grid-column:1/-1"><h3>Пока пусто</h3></div>'}</div>
<div style="height:40px"></div></main><script>{ADMIN_PF_JS}</script>"""
    return page(p["title"], body, "admin-page")


ADMIN_PF_JS = r"""
(function(){
var main=document.querySelector('main'),CSRF=main.getAttribute('data-csrf'),PID=main.getAttribute('data-pid');
document.querySelectorAll('[data-open]').forEach(function(b){b.onclick=function(){document.querySelector(b.getAttribute('data-open')).showModal()}});
document.querySelectorAll('dialog').forEach(function(d){d.addEventListener('click',function(ev){if(ev.target===d)d.close()});d.querySelectorAll('[data-close]').forEach(function(b){b.onclick=function(){d.close()}})});
document.addEventListener('click',function(ev){var b=ev.target.closest('[data-confirm]');if(b&&!confirm(b.getAttribute('data-confirm'))){ev.preventDefault();ev.stopPropagation()}},true);
document.querySelectorAll('input[data-preview]').forEach(function(i){i.addEventListener('change',function(){var f=i.files[0];if(!f)return;var p=i.closest('.upl').querySelector('.upl-prev');
 p.innerHTML='';var im=document.createElement('img');im.src=URL.createObjectURL(f);p.appendChild(im);i.closest('.upl').querySelector('small').textContent=f.name})});
function post(url,data,cb){var fd=new FormData();fd.append('csrf',CSRF);for(var k in data)fd.append(k,data[k]);
 return fetch(url,{method:'POST',body:fd,credentials:'same-origin'}).then(function(r){return r.json()}).then(function(d){if(d.error)sqToast(d.error);else cb&&cb(d)}).catch(function(){sqToast('Не получилось, попробуй ещё раз')})}
document.querySelectorAll('[data-mact]').forEach(function(b){b.onclick=function(){var md=b.closest('.md'),id=md.getAttribute('data-id'),a=b.getAttribute('data-mact');
 if(a==='delete'&&!confirm('Удалить файл из галереи?'))return;
 post('/admin/pfmedia/'+id,{act:a},function(){if(a==='delete'){md.style.transition='.25s';md.style.opacity=0;md.style.transform='scale(.9)';setTimeout(function(){md.remove()},250);sqToast('Удалено')}
  else if(a==='wide'){b.classList.toggle('on');sqToast(b.classList.contains('on')?'Во всю ширину':'Обычный размер')}else if(a==='cover'){sqToast('Обложка обновлена');setTimeout(function(){location.reload()},500)}else location.reload()})}});
document.querySelectorAll('.md-cap').forEach(function(i){var t0=i.value;i.addEventListener('change',function(){if(i.value===t0)return;post('/admin/pfmedia/'+i.getAttribute('data-mid'),{act:'caption',caption:i.value},function(){t0=i.value;sqToast('Подпись сохранена')})})});
document.querySelectorAll('.md video').forEach(function(v){v.parentNode.addEventListener('mouseenter',function(){v.play().catch(function(){})});v.parentNode.addEventListener('mouseleave',function(){v.pause()})});
/* uploads with compression */
var drop=document.getElementById('drop'),inp=document.getElementById('files');if(!drop)return;
['dragenter','dragover'].forEach(function(t){drop.addEventListener(t,function(ev){ev.preventDefault();drop.classList.add('over')})});
['dragleave','drop'].forEach(function(t){drop.addEventListener(t,function(ev){ev.preventDefault();drop.classList.remove('over')})});
drop.addEventListener('drop',function(ev){run([].slice.call(ev.dataTransfer.files))});inp.addEventListener('change',function(){run([].slice.call(inp.files))});
function shrink(f){return new Promise(function(res){if(!/^image\/(png|jpeg|webp)$/.test(f.type))return res(f);var im=new Image();im.onload=function(){var M=2400,w=im.naturalWidth,h=im.naturalHeight;
 if(w<=M&&f.size<1.5e6)return res(f);var k=Math.min(1,M/w),c=document.createElement('canvas');c.width=Math.round(w*k);c.height=Math.round(h*k);c.getContext('2d').drawImage(im,0,0,c.width,c.height);
 c.toBlob(function(b){res(b&&b.size<f.size?new File([b],f.name.replace(/\.\w+$/,'')+'.webp',{type:'image/webp'}):f)},'image/webp',.86)};im.onerror=function(){res(f)};im.src=URL.createObjectURL(f)})}
var prog=drop.querySelector('.drop-prog'),bar=prog.querySelector('i'),lab=prog.querySelector('span');
function up(f,i,n){return new Promise(function(res){var x=new XMLHttpRequest(),fd=new FormData();fd.append('csrf',CSRF);fd.append('file',f,f.name);
 x.open('POST','/admin/portfolio/'+PID+'/media');x.upload.onprogress=function(ev){if(ev.lengthComputable){bar.style.width=Math.round(((i+ev.loaded/ev.total)/n)*100)+'%'}};
 x.onload=function(){var d={};try{d=JSON.parse(x.responseText)}catch(e){}if(x.status!==200||d.error)sqToast((d.error||'Ошибка загрузки')+': '+f.name);res()};x.onerror=function(){sqToast('Сеть отвалилась: '+f.name);res()};x.send(fd)})}
async function run(files){if(!files.length)return;prog.hidden=false;drop.classList.add('busy');for(var i=0;i<files.length;i++){lab.textContent='Загружаю '+(i+1)+' из '+files.length+'…';var f=await shrink(files[i]);await up(f,i,files.length)}
 bar.style.width='100%';lab.textContent='Готово';setTimeout(function(){location.reload()},400)}
})();
"""
