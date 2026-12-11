"""Render the React error page for browser navigation."""

from pathlib import Path

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse

from app.api.errors import ERROR_HEADERS

PDF_PATH = "/documents/pdf"


async def render_error_page(
    request: Request, index: Path, status_code: int
) -> HTMLResponse | None:
    """Render the frontend error page when the request accepts HTML navigation."""
    if request.method not in {"GET", "HEAD"} or "text/html" not in request.headers.get(
        "accept", ""
    ):
        return None

    path = request.url.path
    if path != PDF_PATH and (
        path.startswith(("/assets/", "/documents/"))
        or path in {"/health", "/search", "/documents", "/openapi.json"}
    ):
        return None

    try:
        page = await run_in_threadpool(index.read_text, encoding="utf-8")
    except (OSError, UnicodeError):
        return None

    marker = f'<meta name="pdf-search-error" content="{status_code}">'
    return HTMLResponse(
        page.replace("</head>", f"{marker}</head>", 1),
        status_code=status_code,
        headers=ERROR_HEADERS,
    )
