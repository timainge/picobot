"""FastAPI web dashboard for picobot."""

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sse_starlette.sse import EventSourceResponse

from picobot.dashboard.data import (
    read_cron_jobs,
    read_daemon_status,
    read_kb_tree,
    read_recent_logs,
    read_subagent_registry,
    read_todo,
)

_HERE = Path(__file__).resolve().parent

app = FastAPI(title="picobot dashboard")

app.mount("/static", StaticFiles(directory=str(_HERE / "static")), name="static")

templates = Jinja2Templates(directory=str(_HERE / "templates"))


# ------------------------------------------------------------------
# HTML pages
# ------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Main dashboard page."""
    return templates.TemplateResponse(request, "index.html", {
        "status": read_daemon_status(),
        "subagents": read_subagent_registry(),
        "cron": read_cron_jobs(),
        "logs": read_recent_logs(50),
        "kb": read_kb_tree(),
        "todo": read_todo(),
    })


# ------------------------------------------------------------------
# HTMX partial endpoints (return HTML fragments)
# ------------------------------------------------------------------


@app.get("/partials/subagents", response_class=HTMLResponse)
async def partial_subagents(request: Request):
    """HTMX partial: sub-agent table rows."""
    return templates.TemplateResponse(request, "partials/subagents.html", {
        "subagents": read_subagent_registry(),
    })


@app.get("/partials/cron", response_class=HTMLResponse)
async def partial_cron(request: Request):
    """HTMX partial: cron job table rows."""
    return templates.TemplateResponse(request, "partials/cron.html", {
        "cron": read_cron_jobs(),
    })


@app.get("/partials/logs", response_class=HTMLResponse)
async def partial_logs(request: Request):
    """HTMX partial: activity log entries."""
    return templates.TemplateResponse(request, "partials/logs.html", {
        "logs": read_recent_logs(50),
    })


@app.get("/partials/kb", response_class=HTMLResponse)
async def partial_kb(request: Request):
    """HTMX partial: KB topic tree."""
    return templates.TemplateResponse(request, "partials/kb.html", {
        "kb": read_kb_tree(),
    })


@app.get("/partials/todo", response_class=HTMLResponse)
async def partial_todo(request: Request):
    """HTMX partial: TODO items."""
    return templates.TemplateResponse(request, "partials/todo.html", {
        "todo": read_todo(),
    })


@app.get("/partials/status", response_class=HTMLResponse)
async def partial_status(request: Request):
    """HTMX partial: status bar."""
    return templates.TemplateResponse(request, "partials/status.html", {
        "status": read_daemon_status(),
    })


# ------------------------------------------------------------------
# JSON API endpoints
# ------------------------------------------------------------------


@app.get("/api/subagents")
async def api_subagents():
    """JSON API for sub-agent registry."""
    return read_subagent_registry()


@app.get("/api/cron")
async def api_cron():
    """JSON API for cron jobs."""
    return read_cron_jobs()


@app.get("/api/logs")
async def api_logs(n: int = 50):
    """JSON API for recent activity logs."""
    return read_recent_logs(n)


@app.get("/api/kb")
async def api_kb():
    """JSON API for KB topic tree."""
    return read_kb_tree()


@app.get("/api/status")
async def api_status():
    """JSON API for daemon status."""
    return read_daemon_status()


@app.get("/api/todo")
async def api_todo():
    """JSON API for TODO.md content."""
    return {"content": read_todo()}


# ------------------------------------------------------------------
# SSE endpoint for real-time updates
# ------------------------------------------------------------------


@app.get("/events")
async def events():
    """SSE endpoint for real-time updates."""
    async def event_generator():
        while True:
            data = {
                "subagents": read_subagent_registry(),
                "cron": read_cron_jobs(),
                "status": read_daemon_status(),
            }
            yield {"event": "update", "data": json.dumps(data)}
            await asyncio.sleep(2)

    return EventSourceResponse(event_generator())
