"""Branded BidCa email layout. render_email() returns (text, html); every caller-supplied string is escaped."""
from html import escape
from typing import Optional, Sequence

from app.config import FRONTEND_URL

INK = "#111111"
INK_2 = "#4a4a4a"
INK_3 = "#6b6b6b"
LINE = "#ececec"
RED = "#E31B23"
FONT = "'Inter', -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"


def site_url(path: str = "") -> str:
    return f"{FRONTEND_URL.rstrip('/')}{path}"


def render_email(
    heading: str,
    paragraphs: Sequence[str],
    cta_label: Optional[str] = None,
    cta_url: Optional[str] = None,
    footnote: Optional[str] = None,
    preheader: Optional[str] = None,
) -> tuple[str, str]:
    """Plain-text and HTML versions of one message in the BidCa layout."""
    settings = site_url("/settings")
    text_parts = [heading, ""] + [p for p in paragraphs]
    if cta_label and cta_url:
        text_parts += ["", f"{cta_label}: {cta_url}"]
    if footnote:
        text_parts += ["", footnote]
    text_parts += ["", "--", "BidCa, British Columbia's auction house", f"Email settings: {settings}"]
    text = "\n".join(text_parts)

    body = "".join(
        f'<p style="margin:0 0 16px;font-size:16px;line-height:1.55;color:{INK_2};">{escape(p)}</p>'
        for p in paragraphs
    )
    button = ""
    if cta_label and cta_url:
        button = (
            f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:8px 0 8px;"><tr>'
            f'<td style="border-radius:999px;background:{INK};">'
            f'<a href="{escape(cta_url, quote=True)}" style="display:inline-block;padding:14px 28px;font-family:{FONT};'
            f'font-size:15px;font-weight:600;color:#ffffff;text-decoration:none;border-radius:999px;">{escape(cta_label)}</a>'
            f"</td></tr></table>"
        )
    foot = (
        f'<p style="margin:24px 0 0;font-size:13px;line-height:1.5;color:{INK_3};">{escape(footnote)}</p>'
        if footnote else ""
    )
    pre = escape(preheader or (paragraphs[0] if paragraphs else heading))
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(heading)}</title></head>
<body style="margin:0;padding:0;background:#f2f2f0;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;">{pre}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f2f2f0;">
<tr><td align="center" style="padding:32px 16px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;font-family:{FONT};">
    <tr><td style="padding:0 4px 20px;">
      <a href="{escape(site_url('/'), quote=True)}" style="font-size:22px;font-weight:800;letter-spacing:-0.03em;color:{INK};text-decoration:none;"><img src="{escape(site_url('/logo_bidca.png'), quote=True)}" alt="BidCa" height="36" style="display:block;height:36px;width:auto;border:0;"></a>
    </td></tr>
    <tr><td style="background:#ffffff;border:1px solid {LINE};border-radius:20px;padding:36px 32px;">
      <div style="width:32px;height:3px;background:{RED};border-radius:2px;margin:0 0 20px;"></div>
      <h1 style="margin:0 0 16px;font-size:26px;line-height:1.15;font-weight:800;letter-spacing:-0.02em;color:{INK};">{escape(heading)}</h1>
      {body}{button}{foot}
    </td></tr>
    <tr><td style="padding:20px 4px 0;font-size:12px;line-height:1.6;color:{INK_3};">
      BidCa, British Columbia's auction house. Open to BC residents.<br>
      <a href="{escape(settings, quote=True)}" style="color:{INK_3};">Choose which emails you get</a>
    </td></tr>
  </table>
</td></tr></table>
</body></html>"""
    return text, html
