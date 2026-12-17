"""Фирменный HTML-шаблон исходящих писем Squled Studios (табличная вёрстка, инлайн-стили: работает в Gmail, Outlook, Яндекс, Apple Mail)."""
import html, os, re

DOMAIN = os.environ.get("MAIL_DOMAIN", "squled.ru").strip()
PUBLIC_URL = os.environ.get("PUBLIC_URL", f"https://{DOMAIN}").rstrip("/")
BRAND = os.environ.get("BRAND_NAME", "Squled Studios")
BLUE, YELLOW, INK, TEXT, MUTED, LINE, BG = "#1242D2", "#FFCC4D", "#0B0B10", "#2A2D37", "#7A7F8E", "#E6E8EE", "#F3F4F7"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"


def _e(v):
    return html.escape(v or "", quote=True)


def _rich(text):
    """Текст письма -> HTML: абзацы, переносы строк, кликабельные ссылки и адреса."""
    out = []
    for para in re.split(r"\n\s*\n", (text or "").strip()):
        if not para.strip():
            continue
        safe = _e(para)
        safe = re.sub(r"(https?://[^\s<>&]+(?:&amp;[^\s<>&]+)*[^\s<>.,;:!?)\]&])",
                      lambda m: f'<a href="{m.group(1)}" style="color:{BLUE};text-decoration:underline">{m.group(1)}</a>', safe)
        safe = re.sub(r"(?<![\w/@.])([\w.+-]+@[\w-]+\.[\w.-]+\w)",
                      lambda m: f'<a href="mailto:{m.group(1)}" style="color:{BLUE};text-decoration:none">{m.group(1)}</a>', safe)
        out.append(f'<p style="margin:0 0 16px;font:15px/1.65 {FONT};color:{TEXT}">{safe.replace(chr(10), "<br>")}</p>')
    return "".join(out)


def render(greeting, body, sender_name, sender_email, position="", subject="", cta=None):
    """Возвращает (html, text) для письма."""
    greeting = (greeting or "").strip()
    sig_lines = [x for x in (position, BRAND) if x]
    preheader = _e(re.sub(r"\s+", " ", (body or "").strip())[:120])
    g_html = (f'<h1 style="margin:0 0 18px;font:600 22px/1.3 {FONT};color:{INK};letter-spacing:-.01em">{_e(greeting)}</h1>'
              if greeting else "")
    initial = _e((sender_name or sender_email or "S").strip()[:1].upper())
    cta_html = ""
    if cta and cta[0] and str(cta[1]).startswith("https://"):
        cta_html = (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:6px 0 22px"><tr>'
                    f'<td style="border-radius:12px;background:{BLUE}"><a href="{_e(cta[1])}" target="_blank" '
                    f'style="display:inline-block;padding:14px 26px;font:600 15px/1 {FONT};color:#FFFFFF;text-decoration:none;border-radius:12px">'
                    f'{_e(cta[0])} &rarr;</a></td></tr></table>')
    html_ = f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light"><title>{_e(subject)}</title></head>
<body style="margin:0;padding:0;background:{BG};-webkit-text-size-adjust:100%">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent">{preheader}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{BG}"><tr><td align="center" style="padding:32px 14px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:600px">
<tr><td style="padding:0 6px 20px">
  <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
  <td style="vertical-align:middle"><img src="{PUBLIC_URL}/static/logo-mail.png" width="40" height="40" alt="S" style="display:block;border:0;border-radius:12px"></td>
  <td style="vertical-align:middle;padding-left:12px;font:700 16px/1 {FONT};color:{INK};letter-spacing:-.01em">{_e(BRAND)}</td>
  </tr></table></td></tr>
<tr><td style="background:#FFFFFF;border:1px solid {LINE};border-radius:18px;overflow:hidden">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
  <tr><td style="height:4px;line-height:4px;font-size:0;background:{BLUE}">&nbsp;</td></tr>
  <tr><td style="padding:34px 36px 10px">{g_html}{_rich(body)}{cta_html}</td></tr>
  <tr><td style="padding:6px 36px 32px">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-top:1px solid {LINE}"><tr><td style="padding-top:20px">
    <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
    <td style="vertical-align:middle"><div style="width:42px;height:42px;border-radius:21px;background:{BLUE};color:#fff;font:600 16px/42px {FONT};text-align:center">{initial}</div></td>
    <td style="vertical-align:middle;padding-left:12px">
      <div style="font:600 14px/1.35 {FONT};color:{INK}">{_e(sender_name)}</div>
      <div style="font:13px/1.45 {FONT};color:{MUTED}">{_e(' · '.join(sig_lines))}</div>
      <div style="font:13px/1.45 {FONT}"><a href="mailto:{_e(sender_email)}" style="color:{BLUE};text-decoration:none">{_e(sender_email)}</a></div>
    </td></tr></table></td></tr></table>
  </td></tr></table></td></tr>
<tr><td align="center" style="padding:22px 10px 0;font:12px/1.6 {FONT};color:{MUTED}">
  <span style="display:inline-block;width:6px;height:6px;border-radius:3px;background:{YELLOW};vertical-align:middle"></span>&nbsp; {_e(BRAND)} · <a href="{PUBLIC_URL}" style="color:{MUTED};text-decoration:underline">{_e(DOMAIN)}</a><br>
  Это письмо отправлено сотрудником {_e(BRAND)} с рабочего адреса.</td></tr>
</table></td></tr></table></body></html>"""
    text = "\n\n".join(x for x in [greeting, (body or "").strip(), (f"{cta[0]}: {cta[1]}" if cta_html else ""),
                                    "—\n" + "\n".join(x for x in [sender_name, " · ".join(sig_lines), sender_email] if x)] if x)
    return html_, text
