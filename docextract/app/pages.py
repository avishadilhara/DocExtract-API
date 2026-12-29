from html import escape

AVIDEV_LABS_URL = "https://avidev-labs.vercel.app/projects/docextract-api"


def render_page(
    *,
    title: str,
    badge: str,
    badge_tone: str = "info",
    heading: str,
    message: str,
    meta: list[tuple[str, str]] | None = None,
    primary_label: str = "Open on AviDev-Labs",
    primary_href: str = AVIDEV_LABS_URL,
) -> str:
    tone_styles = {
        "success": ("#122b1e", "#3fb978", "#23533a"),
        "warn": ("#2e2212", "#f0a44b", "#5c411d"),
        "info": ("#132638", "#4da3e8", "#254868"),
    }
    bg, fg, border = tone_styles.get(badge_tone, tone_styles["info"])

    meta_html = ""
    if meta:
        rows = "".join(
            f'<div class="meta-row"><dt>{escape(k)}</dt><dd>{escape(v)}</dd></div>'
            for k, v in meta
        )
        meta_html = f'<dl class="meta">{rows}</dl>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(title)} | DocExtract API</title>
  <style>
    :root {{ color-scheme: dark; }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 24px;
      background: #0f1419;
      color: #e6edf3;
      font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    }}
    .card {{
      width: 100%;
      max-width: 520px;
      background: #161e26;
      border: 1px solid #2b3744;
      border-radius: 12px;
      padding: 28px;
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
    }}
    .top {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 18px;
    }}
    .brand {{
      font-weight: 600;
      font-size: 14px;
      color: #9baab8;
      letter-spacing: 0.01em;
    }}
    .badge {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      background: {bg};
      color: {fg};
      border: 1px solid {border};
    }}
    .dot {{
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: {fg};
    }}
    h1 {{
      margin: 0 0 10px;
      font-size: 22px;
      line-height: 1.3;
      letter-spacing: -0.01em;
    }}
    p {{
      margin: 0;
      color: #9baab8;
      font-size: 14px;
      line-height: 1.6;
    }}
    .meta {{
      margin: 20px 0 0;
      padding: 14px 16px;
      background: #0f1419;
      border: 1px solid #2b3744;
      border-radius: 8px;
      display: grid;
      gap: 8px;
    }}
    .meta-row {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      font-size: 13px;
    }}
    .meta dt {{ color: #9baab8; }}
    .meta dd {{
      margin: 0;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      color: #e6edf3;
    }}
    .actions {{
      margin-top: 22px;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }}
    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 9px 15px;
      border-radius: 7px;
      font-size: 13px;
      font-weight: 600;
      text-decoration: none;
      border: 1px solid transparent;
      transition: background 120ms ease, border-color 120ms ease;
    }}
    .btn-primary {{
      background: #4da3e8;
      color: #0b1218;
    }}
    .btn-primary:hover {{ background: #6cb4ee; }}
    .btn-secondary {{
      background: transparent;
      color: #e6edf3;
      border-color: #2b3744;
    }}
    .btn-secondary:hover {{
      background: #1e2934;
      border-color: #4da3e8;
    }}
  </style>
</head>
<body>
  <main class="card">
    <div class="top">
      <span class="brand">DocExtract API</span>
      <span class="badge"><span class="dot" aria-hidden="true"></span>{escape(badge)}</span>
    </div>
    <h1>{escape(heading)}</h1>
    <p>{escape(message)}</p>
    {meta_html}
    <div class="actions">
      <a class="btn btn-primary" href="{escape(primary_href)}">{escape(primary_label)}</a>
      <a class="btn btn-secondary" href="/health">Health</a>
      <a class="btn btn-secondary" href="/docs">API Docs</a>
    </div>
  </main>
</body>
</html>"""


def wants_html(accept_header: str) -> bool:
    return "text/html" in accept_header.lower()
