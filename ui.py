"""HTML-шаблоны Squled Mail. Всё пользовательское экранируется через e()."""
import html, hashlib, pathlib, re as _re2
from urllib.parse import quote
from icons import ICONS, LOGO_PATH
from mailcore import FOLDERS, LABELS, strip_html
import translate as _tr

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
CSS_V = hashlib.md5((pathlib.Path(__file__).resolve().parent / "style.css").read_bytes()).hexdigest()[:8]

COPY_JS = """<script>
(function(){
  var t=document.getElementById('toast'),h;
  window.sqToast=function(msg){var d=document.querySelector('dialog[open]');(d||document.body).appendChild(t);t.textContent=msg;t.classList.add('on');clearTimeout(h);h=setTimeout(function(){t.classList.remove('on')},1600)};
  window.sqCopy=function(v,label){
    function ok(){sqToast((label||'Скопировано')+': '+v)}
    if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(v).then(ok,fb)}else{fb()}
    function fb(){var a=document.createElement('textarea');a.value=v;a.style.position='fixed';a.style.opacity='0';document.body.appendChild(a);a.select();
      try{document.execCommand('copy');ok()}catch(e){sqToast('Не удалось скопировать')}document.body.removeChild(a)}
  };
  document.addEventListener('click',function(ev){
    var el=ev.target.closest('[data-copy]');if(!el)return;
    ev.preventDefault();ev.stopPropagation();sqCopy(el.getAttribute('data-copy'),el.getAttribute('data-copy-label')||'Скопировано');
    el.classList.add('done');setTimeout(function(){el.classList.remove('done')},1200);
  },true);
  document.addEventListener('change',function(ev){
    var i=ev.target;if(!i.matches||!i.matches('.filebtn input[type=file]'))return;
    var l=i.parentNode.querySelector('.files-l'),n=i.files.length;if(!l)return;
    if(!l.dataset.def)l.dataset.def=l.textContent;
    l.textContent=n?(n===1?i.files[0].name:('Файлов: '+n)):l.dataset.def;i.parentNode.classList.toggle('has',n>0);
  });
  function trPost(fields,cb,fail){var fd=new URLSearchParams();for(var k in fields)fd.append(k,fields[k]);
    var c=document.querySelector('input[name=csrf],.tr-csrf');fd.append('csrf',c?c.value:'');
    fetch('/translate',{method:'POST',body:fd,credentials:'same-origin'}).then(function(r){return r.json()}).then(function(d){if(d.error){fail(d.error)}else cb(d)}).catch(function(){fail('Переводчик недоступен')})}
  document.querySelectorAll('[data-tr-read]').forEach(function(bar){
    var go=bar.querySelector('.tr-go'),orig=bar.querySelector('.tr-orig'),out=bar.nextElementSibling,ob=document.querySelector('.tr-orig-body'),h1=document.querySelector('.letter h1'),subj0=h1?h1.textContent:'',done=null;
    go.onclick=function(){if(done){show(true);return}go.disabled=true;go.textContent='Перевожу…';
      trPost({to:'ru',t0:bar.querySelector('.tr-src').value,t1:bar.querySelector('.tr-subj').value},function(d){done=d;
        out.querySelector('.body').textContent=d.t0;out.querySelector('.tr-lab').textContent='Перевод'+(d.src&&d.src!=='auto'?' с языка: '+d.src_name:'');show(true);go.disabled=false;go.textContent='Перевести на русский'},
        function(err){go.disabled=false;go.textContent='Перевести на русский';sqToast(err)})};
    orig.onclick=function(){show(false)};
    function show(t){out.hidden=!t;ob.hidden=t;go.hidden=t;orig.hidden=!t;if(h1)h1.textContent=t&&done&&done.t1?done.t1:subj0;bar.querySelector('.tr-msg').textContent=t?'Показан перевод':'Нужен перевод?'}
  });
  document.querySelectorAll('[data-tr-write]').forEach(function(w){
    var f=w.closest('form'),btn=w.querySelector('.tr-do'),undo=w.querySelector('.tr-undo'),sel=w.querySelector('.tr-lang'),saved=null;
    function el(n){return f.elements[n]}
    btn.onclick=function(){var b=el('body'),g=el('greeting'),s=el('subject');if(!b.value.trim()&&!(g&&g.value.trim())){sqToast('Сначала напиши текст');return}
      var snap={body:b.value,greeting:g?g.value:'',subject:s?s.value:''};btn.disabled=true;btn.classList.add('busy');
      var fields={to:sel.value,t0:b.value};if(g)fields.t1=g.value;if(s&&s.type!=='hidden')fields.t2=s.value;
      trPost(fields,function(d){if(!saved)saved=snap;b.value=d.t0;if(g&&d.t1!=null)g.value=d.t1;if(s&&d.t2!=null)s.value=d.t2;
        btn.disabled=false;btn.classList.remove('busy');undo.hidden=false;sqToast('Переведено: '+sel.options[sel.selectedIndex].text+'. Проверь и отправляй')},
        function(err){btn.disabled=false;btn.classList.remove('busy');sqToast(err)})};
    undo.onclick=function(){if(!saved)return;el('body').value=saved.body;if(el('greeting'))el('greeting').value=saved.greeting;var s=el('subject');if(s&&s.type!=='hidden')s.value=saved.subject;saved=null;undo.hidden=true;sqToast('Вернул оригинал')};
  });
  /* motion */
  var RM=matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.addEventListener('pointerdown',function(ev){if(RM)return;var b=ev.target.closest('.btn,.ib,.tab,.mi,.ft');if(!b||b.disabled)return;
    var r=b.getBoundingClientRect(),d=Math.max(r.width,r.height)*2,sp=document.createElement('span');sp.className='ripple';
    sp.style.cssText='width:'+d+'px;height:'+d+'px;left:'+(ev.clientX-r.left-d/2)+'px;top:'+(ev.clientY-r.top-d/2)+'px';b.appendChild(sp);setTimeout(function(){sp.remove()},600)});
  var tb=document.querySelector('nav.tabs');
  if(tb){var ind=document.createElement('span');ind.className='tab-ind';tb.prepend(ind);tb.classList.add('js');
    function place(t,instant){if(!t){ind.style.opacity=0;return}if(instant)ind.style.transition='none';ind.style.opacity=1;ind.style.left=t.offsetLeft+'px';ind.style.top=t.offsetTop+'px';ind.style.width=t.offsetWidth+'px';
      if(instant){ind.offsetWidth;ind.style.transition=''}}
    var on=tb.querySelector('.tab.on');place(on,true);
    tb.querySelectorAll('.tab').forEach(function(t){t.addEventListener('mouseenter',function(){place(t)});t.addEventListener('click',function(){place(t)})});
    tb.addEventListener('mouseleave',function(){place(on)});addEventListener('resize',function(){place(on,true)})}
  var top=document.querySelector('.top');if(top){var sc=function(){top.classList.toggle('scrolled',scrollY>8)};addEventListener('scroll',sc,{passive:true});sc()}
  if(window.HTMLDialogElement&&!RM){var oc=HTMLDialogElement.prototype.close;
    HTMLDialogElement.prototype.close=function(v){var d=this;if(!d.open||d.classList.contains('closing'))return oc.call(d,v);d.classList.add('closing');setTimeout(function(){d.classList.remove('closing');oc.call(d,v)},190)};
    document.addEventListener('cancel',function(ev){if(ev.target.tagName==='DIALOG'){ev.preventDefault();ev.target.close()}},true)}
  window.addEventListener('pageshow',function(){document.querySelectorAll('.btn.busy').forEach(function(b){b.disabled=false;b.classList.remove('busy')})});
  document.addEventListener('submit',function(ev){var f=ev.target,b=ev.submitter;
    if(f.method==='post'&&b&&b.classList.contains('btn')){setTimeout(function(){b.disabled=true;b.classList.add('busy')},0)}});
  document.addEventListener('keydown',function(ev){
    var a=document.activeElement,typing=a&&(/INPUT|TEXTAREA|SELECT/.test(a.tagName)||a.isContentEditable);
    if(ev.key==='/'&&!typing&&!document.querySelector('dialog[open]')){var q=document.querySelector('.search input');if(q){ev.preventDefault();q.focus();q.select()}}
    if((ev.ctrlKey||ev.metaKey)&&ev.key==='Enter'&&a&&a.form&&a.form.method==='post'){ev.preventDefault();a.form.requestSubmit()}
  });
})();
</script>"""


def mail_html(h):
    base = '<base target="_blank"><meta name="referrer" content="no-referrer">'
    if _re2.search(r"(?i)<head[^>]*>", h):
        return _re2.sub(r"(?i)(<head[^>]*>)", lambda m: m.group(1) + base, h, count=1)
    return base + h


def linkify(text):
    out, pos = [], 0
    for m in _re2.finditer(r"https?://[^\s<>\"']+[^\s<>\"'.,;:!?)\]]", text):
        out.append(e(text[pos:m.start()]))
        url = m.group(0)
        out.append(f'<a href="{e(url)}" target="_blank" rel="noopener noreferrer nofollow">{e(url)}</a>')
        pos = m.end()
    out.append(e(text[pos:]))
    return "".join(out)


def first_name(name):
    w = _re2.findall(r"[^\W\d_]+", (name or "").split("@")[0], _re2.UNICODE)
    if not w or "@" in (name or "") or w[0].lower() in {"ооо", "ип", "зао", "ао", "llc", "inc", "ltd", "team", "noreply", "no", "support"}:
        return ""
    return w[0][:1].upper() + w[0][1:]


def TR_WRITE(default="en"):
    opts = "".join(f'<option value="{k}"{" selected" if k == default else ""}>{e(v)}</option>' for k, v in _tr.LANGS.items() if k != "ru")
    return (f'<div class="trw" data-tr-write><button type="button" class="btn ghost tr-do" title="Перевести приветствие, тему и текст">'
            f'{ic("globe", 15)}<span class="tr-t">Перевести</span></button><select class="tr-lang" aria-label="Язык перевода">{opts}</select>'
            f'<button type="button" class="ib sm tr-undo" title="Вернуть как было" hidden>{ic("refresh", 14)}</button></div>')


def copy_btn(value, label="Скопировано", size=14):
    return (f'<button type="button" class="cp" data-copy="{e(value)}" data-copy-label="{e(label)}" title="Скопировать">'
            f'{ic("copy", size, "currentColor", 1.8)}</button>')


APP_HEAD = (
    '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
    '<meta name="color-scheme" content="dark"><meta name="theme-color" content="#08080A">'
    '<link rel="manifest" href="/manifest.webmanifest">'
    '<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes">'
    '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">'
    '<meta name="apple-mobile-web-app-title" content="Squled Mail">'
    '<link rel="apple-touch-icon" href="/static/app-icon-180.png">'
    '<link rel="apple-touch-startup-image" media="(device-width: 390px) and (device-height: 844px) and (-webkit-device-pixel-ratio: 3)" href="/static/splash-1170x2532.png">'
    '<link rel="apple-touch-startup-image" media="(device-width: 393px) and (device-height: 852px) and (-webkit-device-pixel-ratio: 3)" href="/static/splash-1179x2556.png">'
    '<link rel="apple-touch-startup-image" media="(device-width: 428px) and (device-height: 926px) and (-webkit-device-pixel-ratio: 3)" href="/static/splash-1284x2778.png">'
)


def manifest():
    import json as _j
    return _j.dumps({
        "name": "Squled Mail", "short_name": "Squled Mail", "id": "/", "start_url": "/", "scope": "/",
        "display": "standalone", "background_color": "#08080A", "theme_color": "#08080A", "lang": "ru",
        "description": "Корпоративная почта Squled Studios",
        "icons": [{"src": "/static/app-icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/static/app-icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/static/app-icon-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
        "shortcuts": [{"name": "Написать письмо", "url": "/compose"}, {"name": "Отправленные", "url": "/f/sent"}],
    }, ensure_ascii=False)


def tabbar():
    items = (("/", "inbox", "Входящие"), ("/f/sent", "send", "Отправл."), ("/compose", "pen", ""),
             ("/f/drafts", "file", "Черновики"), ("/f/trash", "trash", "Корзина"))
    out = []
    for href, icon, label in items:
        if href == "/compose":
            out.append(f'<a class="tb-new" href="/compose" aria-label="Написать">{ic("pen", 21, "#fff", 2)}</a>')
        else:
            out.append(f'<a class="tb" href="{href}" data-tb="{href}">{ic(icon, 21)}<span>{label}</span></a>')
    return f'<nav class="tabbar" aria-label="Разделы">{"".join(out)}</nav>'


INSTALL_HINT = ('<div class="install" id="install" hidden><div class="install-ic"><img src="/static/app-icon-180.png" alt="" width="40" height="40"></div>'
                '<div class="install-t"><b>Установи Squled Mail</b><span>Нажми «Поделиться» и выбери «На экран „Домой“»</span></div>'
                '<button type="button" class="ib" id="install-x" aria-label="Закрыть">' + ic("x", 16) + '</button></div>')


def page(title, body, cls=""):
    app = "tabbar" in body or 'class="auth"' in body
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{APP_HEAD}
<title>{e(title)} · Squled Mail</title><link rel="icon" href="/static/icon.svg">{FONTS}
<link rel="stylesheet" href="/static/style.css?v={CSS_V}"></head><body class="{cls}">{body}{footer()}{INSTALL_HINT if app else ''}<div class="toast" id="toast" role="status" aria-live="polite"></div>{COPY_JS}{APP_JS}</body></html>"""


def offline_page():
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{APP_HEAD}<title>Нет сети · Squled Mail</title>
<link rel="stylesheet" href="/static/style.css?v={CSS_V}"></head><body><main class="wrap"><div class="empty big" style="margin-top:22vh">
<div class="empty-ic">{ic("wifi", 30, "#7C9CFF", 1.8)}</div><h3>Нет подключения</h3><p>Проверь интернет, письма загрузятся, как только сеть вернётся.</p>
<div class="empty-cta"><button class="btn" onclick="location.reload()">{ic("refresh", 16, "#fff", 1.9)}Обновить</button></div></div></main></body></html>"""


APP_JS = """<script>(function(){
var sa=matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
if(sa)document.documentElement.classList.add('standalone');
if('serviceWorker' in navigator)addEventListener('load',function(){navigator.serviceWorker.register('/sw.js',{scope:'/'}).catch(function(){})});
/* active tab */
var path=location.pathname;document.querySelectorAll('[data-tb]').forEach(function(a){var h=a.getAttribute('data-tb');
 if(h===path||(h==='/'&&(path==='/'||path.indexOf('/f/inbox')===0||path.indexOf('/m/inbox')===0))||(h!=='/'&&path.indexOf(h.replace('/f/','/m/'))===0))a.classList.add('on')});
/* install hint: iPhone Safari, не в приложении */
var ins=document.getElementById('install');var ios=/iPhone|iPad|iPod/.test(navigator.userAgent);
if(ins&&ios&&!sa){try{if(!localStorage.getItem('sq_install_x'))ins.hidden=false}catch(_){ins.hidden=false}
 document.getElementById('install-x').onclick=function(){ins.hidden=true;try{localStorage.setItem('sq_install_x','1')}catch(_){}}}
/* pull to refresh в приложении */
if(sa&&document.querySelector('.tabbar')){var y0=null,pull=0,ind=document.createElement('div');ind.className='ptr';ind.innerHTML='<i></i>';document.body.appendChild(ind);
 addEventListener('touchstart',function(ev){if(scrollY<=0&&!document.querySelector('dialog[open]'))y0=ev.touches[0].clientY;else y0=null},{passive:true});
 addEventListener('touchmove',function(ev){if(y0==null)return;pull=Math.max(0,Math.min(110,(ev.touches[0].clientY-y0)*.55));ind.style.transform='translate(-50%,'+(pull-50)+'px) rotate('+(pull*3)+'deg)';ind.style.opacity=Math.min(1,pull/60)},{passive:true});
 addEventListener('touchend',function(){if(y0==null)return;if(pull>70){ind.classList.add('go');location.reload()}else{ind.style.transform='';ind.style.opacity=0}y0=null;pull=0},{passive:true})}
})();</script>"""


def footer():
    return ('<footer class="site-foot"><div class="wrap"><span>© 2026 Squled Studios</span>'
            '<a href="/privacy">Политика конфиденциальности</a>'
            '<span class="dim">Сайт использует только технический cookie для входа. Аналитики и счётчиков нет.</span></div></footer>')


def flash_html(flash):
    if not flash:
        return ""
    kind, text = flash[0], flash[1]
    extra = ""
    for value, label in (flash[2] if len(flash) > 2 else []):
        extra += (f'<button type="button" class="secret" data-copy="{e(value)}" data-copy-label="{e(label.capitalize())} скопирован">'
                  f'<small>{e(label)}</small><b class="mono">{e(value)}</b>{ic("copy", 14, "currentColor", 1.8)}</button>')
    extra = f'<div class="secrets">{extra}</div>' if extra else ""
    return (f'<div class="flash {kind}">{ic("check" if kind == "ok" else "x", 16, "#7C9CFF" if kind == "ok" else "#FF6B6B", 2)}'
            f'<div style="flex:1;min-width:0">{e(text)}{extra}</div></div>')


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
              f'<button type="button" class="ib hide-m" onclick="location.reload()" title="Обновить">{ic("refresh", 17)}</button>'
              f'<a class="btn" href="/compose">{ic("pen", 16, "#fff", 1.9)}<span class="hide-m">Написать</span></a>')
    right += (f'<form method="post" action="/logout" class="inline"><input type="hidden" name="csrf" value="{e(user["csrf"])}">'
              f'<button class="ib" title="Выйти">{ic("logout", 17)}</button></form>')
    tb = "" if admin else tabbar()
    return tb + f"""<header class="top"><div class="wrap"><div class="bar">
<a class="brand" href="/">{logo(36)}<div><b>Squled <span>{'Admin' if admin else 'Mail'}</span></b><small>squled studios</small></div></a>
<button type="button" class="acct" data-copy="{e(user['email'])}" data-copy-label="Адрес скопирован" title="Скопировать адрес"><div class="av me">{e(initials(name))}</div><span>{e(user['email'])}</span>{ic("copy", 14, "currentColor", 1.8)}</button>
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
        icon = {"inbox": "inbox", "sent": "send", "drafts": "file", "archive": "archive", "spam": "shield", "trash": "trash"}[key]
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
        texts = {"inbox": ("Входящих пока нет", "Как только кто-то напишет на твой адрес, письмо появится здесь"),
                 "sent": ("Ты ещё ничего не отправлял", "Отправленные письма будут лежать здесь"),
                 "drafts": ("Черновиков нет", "Нажми «Сохранить черновик» в новом письме, чтобы дописать потом"),
                 "archive": ("Архив пуст", "Убирай сюда письма, которые не нужны во входящих, но жалко удалять"),
                 "spam": ("Спама нет", "Чисто, как надо"),
                 "trash": ("Корзина пуста", "Удалённые письма попадают сюда")}
        icon = {"inbox": "inbox", "sent": "send", "drafts": "file", "archive": "archive", "spam": "shield", "trash": "trash"}[key]
        h3, sub = ("Ничего не нашлось", f"По запросу «{q}» писем нет") if q else texts[key]
        cta = (f'<div class="empty-cta"><a class="btn ghost" href="/f/{key}">{ic("x", 15)}Сбросить поиск</a></div>' if q else
               f'<div class="empty-cta"><a class="btn" href="/compose">{ic("pen", 15, "#fff", 1.9)}Написать письмо</a>'
               f'<button type="button" class="btn ghost" data-copy="{e(user["email"])}" data-copy-label="Адрес скопирован">{ic("copy", 15)}Скопировать мой адрес</button></div>'
               if key in ("inbox", "sent") else "")
        rows = [f'<div class="empty big"><div class="empty-ic">{ic(icon, 26, "#7C9CFF", 1.6)}</div><h3>{e(h3)}</h3>'
                f'<div>{e(sub)}</div>{cta}</div>']
    first = (page_n - 1) * per_page + (1 if total else 0)
    lastn = min(page_n * per_page, total)
    qs = f"&q={quote(q)}" if q else ""
    prev = f'<a class="ib sm" href="/f/{key}?p={page_n-1}{qs}">{ic("left", 15)}</a>' if page_n > 1 else ""
    nxt = f'<a class="ib sm" href="/f/{key}?p={page_n+1}{qs}">{ic("right", 15)}</a>' if lastn < total else ""
    body = f"""{header(user)}<main class="wrap">{flash_html(flash)}{tabs(key, counts, q)}
<div class="card">{''.join(rows)}</div>
{f'<div class="pager"><span>{first}–{lastn} из {total}</span><div>{prev}{nxt}</div></div>' if total else '<div style="height:40px"></div>'}</main>"""
    return page(LABELS[key], body)


def letter_page(user, key, m, flash=None):
    csrf = e(user["csrf"])
    act = lambda action, icon, title, color="#BBBFCC", fill="none": (
        f'<form method="post" action="/m/{key}/{e(m["uid"])}/{action}" class="inline"><input type="hidden" name="csrf" value="{csrf}">'
        f'<button title="{title}">{ic(icon, 17, color, 1.7, fill)}</button></form>')
    star = act("unstar", "star", "Убрать из важных", "#FFCC4D", "#FFCC4D") if m["flagged"] else act("star", "star", "В важные")
    first_act = act("restore", "inbox", "Вернуть во входящие") if key in ("archive", "trash", "spam") else (
        act("archive", "archive", "В архив") if key != "sent" else "")
    del_act = act("delete", "trash", "Удалить навсегда" if key == "trash" else "В корзину", "#FF6B6B" if key == "trash" else "#BBBFCC")
    pill = (first_act + act("unread", "mailopen", "Сделать непрочитанным") + star + del_act + '<span class="sep"></span>' +
            f'<a href="/compose?fwd={key}:{e(m["uid"])}" title="Переслать">{ic("forward", 17)}</a>')
    if m["html"]:
        body = (f'<iframe class="htmlmail" sandbox="allow-popups allow-popups-to-escape-sandbox" referrerpolicy="no-referrer" '
                f'srcdoc="{e(mail_html(m["html"]))}"></iframe>')
    else:
        body = f'<div class="body">{linkify(m["text"] or "")}</div>'
    src_text = m["text"] or strip_html(m["html"] or "")
    foreign = _tr.looks_foreign(src_text)
    trbar = (f'<div class="trbar{" foreign" if foreign else ""}" data-tr-read><input type="hidden" class="tr-csrf" value="{csrf}">'
             f'<textarea class="tr-src" hidden>{e(src_text)}</textarea><textarea class="tr-subj" hidden>{e(m["subject"])}</textarea>'
             f'{ic("globe", 16, "#7C9CFF", 1.7)}<span class="tr-msg">{"Похоже, письмо не на русском" if foreign else "Нужен перевод?"}</span>'
             f'<div class="spacer"></div><button type="button" class="btn sm tr-go{"" if foreign else " ghost"}">Перевести на русский</button>'
             f'<button type="button" class="btn ghost sm tr-orig" hidden>Показать оригинал</button></div>'
             f'<div class="tr-out" hidden><div class="tr-head">{ic("globe", 14, "#7C9CFF", 1.8)}<span class="tr-lab">Перевод</span></div><div class="body"></div></div>')
    body = trbar + f'<div class="tr-orig-body">{body}</div>'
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
<input type="hidden" name="design" value="on">
<input class="greet" name="greeting" value="Здравствуйте{(', ' + e(first_name(m['from_name']))) if first_name(m['from_name']) else ''}!" aria-label="Приветствие">
<textarea name="body" placeholder="Напиши ответ…" required></textarea>
<div class="foot"><label class="btn ghost filebtn">{ic("clip", 16)}<span class="files-l">Файлы</span><input type="file" name="files" multiple></label>{TR_WRITE()}
<div class="spacer"></div><span class="kbd hide-m">Ctrl ↵</span><button class="btn">Отправить {ic("send", 15, "#fff", 1.9)}</button></div></form>"""
    label_chip = f'<span class="chip"><i></i>{e(LABELS[key])}</span>'
    if m["attachments"]:
        label_chip += f'<span class="chip y"><i></i>{len(m["attachments"])} влож.</span>'
    body_html = f"""{header(user)}<main class="wrap">{flash_html(flash)}
<div class="toolbar"><a class="btn ghost" href="/f/{key}">{ic("back", 16)}{e(LABELS[key])}</a><div class="spacer"></div><div class="pill">{pill}</div></div>
<article class="card letter"><h1>{e(m['subject'])}</h1><div class="chips">{label_chip}</div>
<div class="sender">{avatar(m['from_name'], m['from_addr'])}<div class="who"><b>{e(m['from_name'])}</b><button type="button" class="addr-cp mono" data-copy="{e(m['from_addr'])}" data-copy-label="Адрес скопирован" title="Скопировать">{e(m['from_addr'])}{ic("copy", 12, "currentColor", 1.8)}</button>
<div class="to">кому: {e(to or user['email'])}</div></div><div class="mono muted" style="font-size:12.5px;text-align:right">{e(m['date'])}</div></div>
{body}{f'<div class="atts">{atts}</div>' if atts else ''}{reply if key not in ("sent", "drafts") else ''}</article><div style="height:50px"></div></main>"""
    return page(m["subject"], body_html)


def compose_page(user, to="", subject="", body="", flash=None, cc="", draft_id="", greeting="Здравствуйте!", design=True):
    csrf = e(user["csrf"])
    title = "Черновик" if draft_id else "Новое письмо"
    html_ = f"""{header(user)}<main class="wrap">{flash_html(flash)}
<div class="toolbar"><a class="btn ghost" href="/f/{'drafts' if draft_id else 'inbox'}">{ic("back", 16)}{'Черновики' if draft_id else 'Входящие'}</a><div class="spacer"></div></div>
<form class="card compose" method="post" action="/send" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{csrf}">
<input type="hidden" name="draft_id" value="{e(draft_id)}">
<div class="field head"><b>{title}</b>{'<span class="tag">черновик</span>' if draft_id else ''}</div>
<div class="field"><label>От</label><div class="from-v">{e(user.get('name') or '')} <span class="mono dim">&lt;{e(user['email'])}&gt;</span></div></div>
<div class="field"><label>Кому</label><input name="to" value="{e(to)}" placeholder="name@example.com, ещё@адрес.ru" required {'' if to else 'autofocus'} autocomplete="email" spellcheck="false"></div>
<div class="field"><label>Копия</label><input name="cc" value="{e(cc)}" placeholder="необязательно" spellcheck="false"></div>
<div class="field"><label>Тема</label><input name="subject" value="{e(subject)}" placeholder="О чём письмо" {'autofocus' if to and not subject else ''}></div>
<div class="field"><label>Приветствие</label><input name="greeting" value="{e(greeting)}" placeholder="Здравствуйте, Ольга!"></div>
<textarea name="body" placeholder="Текст письма…">{e(body)}</textarea>
<div class="foot"><label class="btn ghost filebtn">{ic("clip", 16)}<span class="files-l">Прикрепить</span><input type="file" name="files" multiple></label>
<label class="switch-l" title="Письмо придёт в фирменном оформлении Squled Studios"><input type="checkbox" name="design" {'checked' if design else ''}><i></i><span class="hide-m">Фирменный дизайн</span></label>
{TR_WRITE()}<button type="button" class="btn ghost" id="pv" title="Как увидит получатель">{ic("eye", 15)}<span class="hide-m">Предпросмотр</span></button>
<div class="spacer"></div>
<button class="btn ghost" name="action" value="draft" formnovalidate>{ic("file", 15)}<span class="hide-m">В черновики</span></button>
<button class="btn" name="action" value="send" title="Ctrl + Enter">Отправить {ic("send", 15, "#fff", 1.9)}</button></div></form></main>
<dialog class="dlg pv" id="pvd"><div class="dlg-h"><h2>Так увидит получатель</h2><button type="button" class="ib sm" data-close title="Закрыть">{ic("x", 16)}</button></div>
<iframe id="pvf" sandbox="" referrerpolicy="no-referrer"></iframe></dialog>
<script>{PREVIEW_JS}</script>"""
    return page(title, html_)


PREVIEW_JS = r"""
(function(){var d=document.getElementById('pvd'),f=document.querySelector('form.compose');
d.querySelector('[data-close]').onclick=function(){d.close()};d.addEventListener('click',function(ev){if(ev.target===d)d.close()});
document.getElementById('pv').onclick=function(){var fd=new URLSearchParams();['csrf','greeting','body','subject'].forEach(function(k){fd.append(k,f.elements[k].value)});
 fetch('/preview',{method:'POST',body:fd,credentials:'same-origin'}).then(function(r){return r.text()}).then(function(h){
  if(!f.elements.design.checked){h='<pre style="font:14px/1.6 sans-serif;white-space:pre-wrap;padding:24px">'+(f.elements.greeting.value+'\n\n'+f.elements.body.value).replace(/[&<>]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;'}[c]})+'</pre>'}
  document.getElementById('pvf').srcdoc=h;d.showModal()})};
})();
"""


def admin_page(user, users, domain, configured, flash=None, suggested_pw="", stats=None, ustats=None):
    csrf = e(user["csrf"])
    ustats = ustats or {}
    trs = []
    for u in users:
        on = u.get("isEnabled", True)
        st = ustats.get(u["id"], {})
        name = u.get("displayName") or u.get("nickname")
        admin_badge = '<span class="tag y">admin</span>' if u.get("isAdmin") else ""
        unread = f'<span class="tag b">{st.get("unread")} нов.</span>' if st.get("unread") else ""
        from mailcore import fmt_ts
        last = fmt_ts(st.get("last")) if st.get("last") else "—"
        search = f'{name} {u.get("email")} {u.get("position") or ""}'.lower()
        trs.append(f"""<tr class="urow{'' if on else ' off'}" data-id="{e(u['id'])}" data-search="{e(search)}" tabindex="0">
<td><div class="who-cell">{avatar(name, u.get('email',''))}<div style="min-width:0"><div class="nm">{e(name)}{admin_badge}</div>
<div class="em mono"><span>{e(u.get('email'))}</span>{copy_btn(u.get('email'), 'Адрес скопирован', 13)}</div></div></div></td>
<td class="hide-m"><div class="cnt"><span title="Входящие">{ic("inbox", 14, "#6B6F80")}{st.get('inbox', 0)}</span><span title="Отправленные">{ic("send", 14, "#6B6F80")}{st.get('sent', 0)}</span>{unread}</div></td>
<td class="hide-m mono t2" style="font-size:12.5px">{e(last)}</td>
<td><span class="status{'' if on else ' off'}"><i></i>{'активен' if on else 'отключён'}</span></td>
<td class="chev">{ic("right", 16, "#5E6273")}</td></tr>""")
    if trs:
        rows = (f'<table class="table utable"><thead><tr><th>Сотрудник</th><th class="hide-m">Письма</th><th class="hide-m">Активность</th><th>Статус</th><th></th></tr></thead>'
                f'<tbody>{"".join(trs)}</tbody></table><div class="empty" id="nofound" hidden><h3>Никого не нашли</h3><div>Попробуй другое имя или адрес</div></div>')
    else:
        rows = (f'<div class="empty">{ic("users", 34, "#2A2A36", 1.5)}<h3>Пока нет ни одного ящика</h3>'
                f'<div>Создай первый, кнопка справа сверху</div></div>')
    newbox = f"""<dialog class="dlg sm" id="newbox"><form method="post" action="/admin/create" class="newbox">
<input type="hidden" name="csrf" value="{csrf}">
<div class="dlg-h"><h2>Новый ящик</h2><button type="button" class="ib sm" data-close title="Закрыть">{ic("x", 16)}</button></div>
<div class="grid2"><label class="inp"><span>Имя</span><input name="first" required placeholder="Анна"></label>
<label class="inp"><span>Фамилия</span><input name="last" required placeholder="Морозова"></label></div>
<label class="inp"><span>Адрес</span><div class="addr"><input name="nickname" required pattern="[a-z0-9._\\-]+" placeholder="anna" autocomplete="off" autocapitalize="none" spellcheck="false"><em>@{e(domain)}</em></div></label>
<label class="inp"><span>Пароль</span><div class="addr"><input name="password" id="np" required minlength="10" value="{e(suggested_pw)}" autocomplete="new-password" class="mono">
<button type="button" class="ib sm ghostless" id="gen" title="Сгенерировать">{ic("dice", 16)}</button><button type="button" class="ib sm ghostless" id="cpnp" title="Скопировать">{ic("copy", 15)}</button></div></label>
<label class="inp"><span>Должность</span><input name="position" placeholder="необязательно"></label>
<label class="consent" style="margin:2px 0 16px"><input type="checkbox" name="is_admin"><span>Дать права администратора</span></label>
<button class="btn lg">{ic("plus", 16, "#fff", 2)}Создать ящик</button></form></dialog>"""
    box = f"""<dialog class="dlg mbox" id="box"><div class="box-h">
<div class="who-cell" id="bx-who"></div><div class="spacer"></div><div class="box-act" id="bx-act"></div>
<button type="button" class="ib sm" data-close title="Закрыть (Esc)">{ic("x", 16)}</button></div>
<div class="box-b"><section class="pane list-pane"><div class="ftabs" id="bx-tabs"></div>
<label class="search sm">{ic("search", 14, "#6B6F80")}<input id="bx-q" placeholder="Поиск по письмам ящика"></label>
<div class="mlist" id="bx-list"></div></section>
<section class="pane view-pane" id="bx-view"><div class="empty">{ic("mailopen", 34, "#2A2A36", 1.5)}<h3>Выбери письмо</h3><div>Здесь откроется его содержимое</div></div></section></div></dialog>"""
    body = f"""{header(user, admin=True)}<main class="wrap" data-csrf="{csrf}">{flash_html(flash)}
<div class="toolbar" style="margin-bottom:6px">{__import__("pfui").admin_tabs("users")}</div>
<div class="toolbar"><div><div class="h1">Сотрудники <span class="count mono">{len(users)}</span></div>
<div class="muted" style="font-size:13px;margin-top:4px">Домен {e(domain)} · нажми на сотрудника, чтобы открыть его почту</div></div>
<div class="spacer"></div><label class="search hide-m">{ic("search", 15, "#6B6F80")}<input id="uq" placeholder="Найти сотрудника"><span class="kbd">/</span></label>
<button type="button" class="btn" id="open-new">{ic("plus", 16, "#fff", 2)}<span>Новый ящик</span></button></div>
{_stats(stats)}<div class="card">{rows}</div><div style="height:40px"></div></main>{newbox}{box}<script>{ADMIN_JS}</script>"""
    return page("Админка", body, "admin-page")


def _stats(st):
    if not st:
        return ""
    from mailcore import fmt_ts
    def cell(title, kind, label, sub):
        return (f'<div class="stat"><div class="dim">{title}</div><span class="status {kind}"><i></i>{e(label)}</span>'
                f'<small title="{e(sub)}">{e(sub)}</small></div>')
    if not st["inbound_secret"]:
        inb = cell("Приём писем", "off", "не настроен", "нет INBOUND_SECRET в .env")
    elif st.get("last_inbound"):
        inb = cell("Приём писем", "", "работает", "последнее письмо " + fmt_ts(st["last_inbound"]))
    else:
        inb = cell("Приём писем", "wait", "ждёт первое письмо", "домен подключается, проверим по первому письму")
    if not st["relay"]:
        out = cell("Отправка наружу", "off", "не настроена", "нет SMTP_RELAY_* в .env")
    elif st.get("last_send_error"):
        out = cell("Отправка наружу", "err", "ошибка", st["last_send_error"][:140])
    elif st.get("last_send_ok"):
        out = cell("Отправка наружу", "", "работает", "последняя отправка " + fmt_ts(st["last_send_ok"]))
    else:
        out = cell("Отправка наружу", "wait", "настроена", "наружу ещё ничего не отправляли")
    pct = min(100, round(100 * st["sent_today"] / max(1, st["limit"])))
    today = (f'<div class="stat"><div class="dim">Отправлено сегодня</div><b class="mono">{st["sent_today"]} <span class="dim">/ {st["limit"]}</span></b>'
             f'<div class="bar-p"><i style="width:{pct}%"></i></div></div>')
    return f'<div class="stats">{inb}{out}{today}</div>'


ADMIN_JS = r"""
(function(){
var main=document.querySelector('main'),CSRF=main.getAttribute('data-csrf');
function $(s,r){return (r||document).querySelector(s)}
function el(tag,cls,txt){var x=document.createElement(tag);if(cls)x.className=cls;if(txt!=null)x.textContent=txt;return x}
var ICON={inbox:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11m0 0 4-4m-4 4-4-4"/><path d="M4 17v2a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-2"/></svg>',
 out:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20V9m0 0 4 4m-4-4-4 4"/><path d="M4 7V5a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v2"/></svg>',
 clip:'<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m21 11-8.5 8.5a5 5 0 0 1-7-7L14 4a3.5 3.5 0 0 1 5 5l-8.5 8.5a2 2 0 0 1-3-3L15 7"/></svg>',
 copy:'<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2.5"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/></svg>',
 back:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18l-6-6 6-6"/></svg>',
 dl:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11m0 0 4-4m-4 4-4-4M5 20h14"/></svg>'};
var COLORS=["#8FB0FF","#FFD66B","#C3B1FF","#8FE3C8","#FFB89A","#FF9EC4","#B9BCC8"];
function av(name,seed){var s=seed||name||'?',n=0;for(var i=0;i<s.length;i++)n+=s.charCodeAt(i);
 var w=(name||'?').split('@')[0].match(/[A-Za-zА-Яа-яЁё]+/g)||['?'];var d=el('div','av',(w[0][0]+(w[1]?w[1][0]:'')).toUpperCase());d.style.background=COLORS[n%COLORS.length];return d}
function copyBtn(v,label){var b=el('button','cp');b.type='button';b.title='Скопировать';b.setAttribute('data-copy',v);b.setAttribute('data-copy-label',label||'Скопировано');b.innerHTML=ICON.copy;return b}
function postForm(action,fields,confirmText){if(confirmText&&!confirm(confirmText))return;var f=el('form');f.method='post';f.action=action;
 fields.csrf=CSRF;for(var k in fields){var i=el('input');i.type='hidden';i.name=k;i.value=fields[k];f.appendChild(i)}document.body.appendChild(f);f.submit()}

/* dialogs */
document.querySelectorAll('dialog').forEach(function(d){
 d.addEventListener('click',function(ev){if(ev.target===d)d.close()});
 d.querySelectorAll('[data-close]').forEach(function(b){b.onclick=function(){d.close()}});
});
var nb=$('#newbox');$('#open-new').onclick=function(){nb.showModal();setTimeout(function(){nb.querySelector('input[name=first]').focus()},30)};
$('#gen').onclick=function(){var a='ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789',p='',r=new Uint32Array(14);crypto.getRandomValues(r);
 for(var i=0;i<12;i++)p+=a[r[i]%a.length];p+='!#%*+-'[r[12]%6]+(r[13]%10);$('#np').value=p};
$('#cpnp').onclick=function(){sqCopy($('#np').value,'Пароль скопирован')};

/* user filter */
var uq=$('#uq');
if(uq){uq.oninput=function(){var q=uq.value.trim().toLowerCase(),shown=0;
 document.querySelectorAll('.urow').forEach(function(r){var ok=!q||r.getAttribute('data-search').indexOf(q)>-1;r.hidden=!ok;if(ok)shown++});
 var nf=$('#nofound');if(nf)nf.hidden=shown>0;}}
document.addEventListener('keydown',function(ev){if(ev.key==='/'&&!/INPUT|TEXTAREA/.test(document.activeElement.tagName)&&!document.querySelector('dialog[open]')&&uq){ev.preventDefault();uq.focus()}});

/* mailbox modal */
var box=$('#box'),state={id:null,f:'all',q:'',p:1,items:[],sel:null},qt;
var TABS=[['all','Все'],['inbox','Входящие'],['sent','Отправленные'],['drafts','Черновики'],['spam','Спам'],['trash','Корзина']];
document.querySelectorAll('.urow').forEach(function(r){
 r.addEventListener('click',function(ev){if(ev.target.closest('[data-copy]'))return;openBox(r.getAttribute('data-id'))});
 r.addEventListener('keydown',function(ev){if(ev.key==='Enter')openBox(r.getAttribute('data-id'))});
});
function openBox(id){state={id:id,f:'all',q:'',p:1,items:[],sel:null};$('#bx-q').value='';box.classList.remove('viewing');
 $('#bx-view').innerHTML='<div class="empty"><h3>Выбери письмо</h3><div>Здесь откроется его содержимое</div></div>';
 $('#bx-list').innerHTML='<div class="loading">Загружаю…</div>';box.showModal();load(false)}
$('#bx-q').oninput=function(){clearTimeout(qt);qt=setTimeout(function(){state.q=$('#bx-q').value.trim();state.p=1;load(false)},250)};
function load(more){
 var u='/admin/api/box?id='+encodeURIComponent(state.id)+'&f='+state.f+'&p='+state.p+'&q='+encodeURIComponent(state.q);
 fetch(u,{credentials:'same-origin'}).then(function(r){return r.json()}).then(function(d){
  if(d.error){$('#bx-list').innerHTML='';$('#bx-list').appendChild(el('div','loading err',d.error));return}
  renderHead(d.user);renderTabs(d.counts);
  state.items=more?state.items.concat(d.items):d.items;renderList(d.total,d.page*d.per_page<d.total);
 }).catch(function(){$('#bx-list').innerHTML='<div class="loading err">Не получилось загрузить</div>'});
}
function renderHead(u){var w=$('#bx-who');w.innerHTML='';w.appendChild(av(u.displayName,u.email));
 var t=el('div');t.style.minWidth='0';var n=el('div','nm',u.displayName);if(u.isAdmin){n.appendChild(el('span','tag y','admin'))}if(!u.isEnabled){n.appendChild(el('span','tag','отключён'))}
 var em=el('div','em mono');em.appendChild(el('span',null,u.email));em.appendChild(copyBtn(u.email,'Адрес скопирован'));t.appendChild(n);t.appendChild(em);w.appendChild(t);
 var a=$('#bx-act');a.innerHTML='';
 var rp=el('button','btn ghost sm','Новый пароль');rp.type='button';rp.onclick=function(){postForm('/admin/reset',{uid:u.id,login:u.nickname},'Сгенерировать новый пароль для '+u.email+'? Старый перестанет работать.')};
 var tg=el('button','btn sm '+(u.isEnabled?'danger':'ghost'),u.isEnabled?'Отключить':'Включить');tg.type='button';
 tg.onclick=function(){postForm('/admin/toggle',{uid:u.id,on:u.isEnabled?0:1},u.isEnabled?'Отключить ящик '+u.email+'? Сотрудник не сможет войти, письма на адрес перестанут приниматься.':null)};
 a.appendChild(rp);a.appendChild(tg);
}
function renderTabs(c){var t=$('#bx-tabs');t.innerHTML='';TABS.forEach(function(x){if(x[0]!=='all'&&x[0]!==state.f&&!c[x[0]])return;
 var b=el('button','ft'+(state.f===x[0]?' on':''));b.type='button';b.appendChild(document.createTextNode(x[1]));var n=el('span','n',String(c[x[0]]||0));b.appendChild(n);
 b.onclick=function(){state.f=x[0];state.p=1;load(false)};t.appendChild(b)})}
function renderList(total,hasMore){var L=$('#bx-list');L.innerHTML='';
 if(!state.items.length){L.innerHTML='<div class="empty sm"><h3>'+(state.q?'Ничего не нашлось':'Писем пока нет')+'</h3></div>';return}
 state.items.forEach(function(m){var r=el('button','mi'+(m.seen?'':' unread')+(state.sel===m.id?' on':''));r.type='button';
  var dir=el('span','dir '+(m.out?'o':'i'));dir.innerHTML=m.out?ICON.out:ICON.inbox;dir.title=m.folder_label;
  var mid=el('div','mm');var top=el('div','mt');top.appendChild(el('b',null,m.out?('→ '+(m.to_name||'')):(m.from_name||m.from_addr)));
  var tm=el('time','mono',m.date);tm.title=m.full_date;top.appendChild(tm);mid.appendChild(top);
  var s=el('div','ms');s.appendChild(el('span','sj',m.subject));if(m.snippet)s.appendChild(el('span','sn',' — '+m.snippet));mid.appendChild(s);
  if(state.f==='all'||m.attach){var tags=el('div','mtags');if(state.f==='all')tags.appendChild(el('span','tag',m.folder_label));
   if(m.attach){var c=el('span','tag');c.innerHTML=ICON.clip;tags.appendChild(c)}mid.appendChild(tags)}
  r.appendChild(dir);r.appendChild(mid);r.onclick=function(){state.sel=m.id;L.querySelectorAll('.mi.on').forEach(function(x){x.classList.remove('on')});r.classList.add('on');openMsg(m.id)};L.appendChild(r)});
 if(hasMore){var mo=el('button','btn ghost sm more','Показать ещё');mo.type='button';mo.onclick=function(){state.p++;load(true)};L.appendChild(mo)}
}
function openMsg(id){var V=$('#bx-view');V.innerHTML='<div class="loading">Открываю…</div>';box.classList.add('viewing');
 fetch('/admin/api/msg?id='+id,{credentials:'same-origin'}).then(function(r){return r.json()}).then(function(m){V.innerHTML='';
  if(m.error){V.appendChild(el('div','loading err',m.error));return}
  var bk=el('button','btn ghost sm only-m');bk.type='button';bk.innerHTML=ICON.back+'К списку';bk.onclick=function(){box.classList.remove('viewing')};V.appendChild(bk);
  V.appendChild(el('h2','vh',m.subject));
  var ch=el('div','chips');ch.appendChild(el('span','tag b',m.folder_label));if(m.attachments.length)ch.appendChild(el('span','tag y',m.attachments.length+' влож.'));V.appendChild(ch);
  var sd=el('div','sender');sd.appendChild(av(m.from_name,m.from_addr));var w=el('div','who');w.appendChild(el('b',null,m.from_name));
  var ad=el('button','addr-cp mono',m.from_addr);ad.type='button';ad.setAttribute('data-copy',m.from_addr);ad.setAttribute('data-copy-label','Адрес скопирован');ad.insertAdjacentHTML('beforeend',ICON.copy);w.appendChild(ad);
  var to=m.to.concat(m.cc);w.appendChild(el('div','to','кому: '+to.join(', ')));sd.appendChild(w);sd.appendChild(el('div','mono muted dt',m.date));V.appendChild(sd);
  if(m.html){var f=el('iframe','htmlmail');f.setAttribute('sandbox','allow-popups allow-popups-to-escape-sandbox');f.setAttribute('referrerpolicy','no-referrer');f.srcdoc='<base target="_blank"><meta name="referrer" content="no-referrer">'+m.html;V.appendChild(f)}
  else V.appendChild(el('div','body',m.text||''));
  if(m.attachments.length){var as=el('div','atts');m.attachments.forEach(function(a){var x=el('a','att');x.href='/admin/att/'+m.id+'/'+a.idx;
   var ext=(a.name.indexOf('.')>-1?a.name.split('.').pop():'FILE').slice(0,4).toUpperCase();x.appendChild(el('div','ext',ext));
   var nm=el('div','nm',a.name);nm.appendChild(el('small',null,Math.max(1,Math.round(a.size/1024))+' КБ'));x.appendChild(nm);x.insertAdjacentHTML('beforeend',ICON.dl);as.appendChild(x)});V.appendChild(as)}
 }).catch(function(){V.innerHTML='<div class="loading err">Не получилось открыть письмо</div>'})}
})();
"""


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
<li><b>Доступ администратора:</b> уполномоченный администратор {name} может просматривать переписку рабочих ящиков для обеспечения работы сервиса, информационной безопасности и выполнения требований закона. Ящики выдаются только для рабочей переписки.</li>
<li><b>Технические данные:</b> IP-адрес и время запросов. Цель: защита от подбора пароля и обеспечение безопасности. Хранятся в памяти сервера не дольше 10 минут.</li>
</ul>
<h2>4. Правовые основания</h2>
<p>Согласие субъекта (ст. 9 152-ФЗ), исполнение трудового или гражданско-правового договора с {name} (п. 5 ч. 1 ст. 6 152-ФЗ), законные интересы оператора по обеспечению безопасности информационных систем.</p>
<h2>5. Передача третьим лицам</h2>
<ul>
<li><b>Cloudflare, Inc.</b> (США): приём входящих писем для домена (Email Routing), защищённое соединение и защита от атак. Это трансграничная передача.</li>
<li><b>Сервис отправки писем</b> {req(op.get("relay",""), "наименование и страна сервиса отправки")}: доставка исходящих писем внешним получателям.</li>
<li><b>Google LLC</b> (США), резервно <b>Translated srl / MyMemory</b> (Италия): только когда сотрудник сам нажимает «Перевести», текст письма отправляется на перевод. Это трансграничная передача; не переводи через сервис письма с паспортными, медицинскими и иными чувствительными данными.</li>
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


