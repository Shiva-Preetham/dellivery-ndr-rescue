import logging
import time
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event, Thread

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import text

from . import desk, tms
from .api import api
from .config import settings
from .db import transaction

ROOT = Path(__file__).parent
log = logging.getLogger("ndr")
for name in ("httpx", "httpcore", "uvicorn.access"):
    logging.getLogger(name).disabled = True


def work(stop):
    while not stop.is_set():
        for task in [desk.recover, lambda: desk.sweep(desk.demo())]:
            try:
                task()
            except Exception as exc:  # noqa: BLE001 - isolate job failures, log only safe class
                log.warning("Worker deferred %s", type(exc).__name__)
        stop.wait(5)


@asynccontextmanager
async def lifespan(app):
    shutdown = Event()
    if settings.jobs_enabled and settings.tms_api_key.get_secret_value():
        thread = Thread(target=work, args=(shutdown,), daemon=True)
        thread.start()
    yield
    shutdown.set()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(api)
templates = Jinja2Templates(directory=ROOT / "templates")
app.mount("/static", StaticFiles(directory=ROOT / "static", check_dir=False), name="static")
limits = OrderedDict()


def error(code, status, wait=0):
    return JSONResponse(
        {"error": {"code": code}}, status_code=status, headers={"Retry-After": str(wait)} if wait else {}
    )


def admission(request: Request):
    path = request.url.path
    if path.startswith("/api/") and request.method != "GET":
        if not path.startswith("/api/eval/") and (
            request.headers.get("origin") != settings.public_origin or request.headers.get("x-ndr") != "1"
        ):
            return error("ORIGIN_REQUIRED", 403)
        if (
            request.method == "POST"
            and request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json"
        ):
            return error("JSON_REQUIRED", 415)
        size = request.headers.get("content-length", "")
        if request.method == "POST" and (not size.isdecimal() or len(size) > 12):
            return error("LENGTH_REQUIRED", 411)
        if size and (not size.isdecimal() or len(size) > 12 or int(size) > 16384):
            return error("BODY_TOO_LARGE", 413)
        if request.method == "POST":
            group = (
                path
                if path in {"/api/demo/session", "/api/ops/session", "/api/eval/conversations"}
                else "turns"
            )
            # STOP is authenticated by the session, same-origin header and case binding.
            if path == "/api/chat/stop":
                return None
            key = (request.client.host if request.client else "", group)
            budget = limits.setdefault(key, deque())
            limits.move_to_end(key)
            if len(limits) > 8192:
                limits.popitem(last=False)
            stamp = time.monotonic()
            while budget and stamp - budget[0] >= 60:
                budget.popleft()
            if len(budget) >= (180 if group == "turns" else 60 if "eval" in path else 10):
                return error("RATE_LIMIT", 429, max(1, 61 - int(stamp - budget[0])))
            budget.append(stamp)
    return None


@app.middleware("http")
async def safety(request: Request, call_next):
    try:
        response = admission(request)
        if response is None:
            response = await call_next(request)
    except Exception as exc:  # noqa: BLE001 - do not expose upstream payloads or auth data
        log.error("Request failed: %s", type(exc).__name__)
        response = error("TEMPORARILY_UNAVAILABLE", 503)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        }
    )
    if settings.public_origin.startswith("https://"):
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


@app.exception_handler(tms.Problem)
async def problem(req, exc):
    return error(exc.code, exc.status, exc.wait)


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    return error("INVALID_INPUT", 422)


@app.get("/health/live")
def live():
    return {"live": True}


@app.get("/health/ready")
def ready():
    with transaction() as s:
        s.execute(text("select id from ndr_case limit 1"))
    return {"ready": True}


@app.get("/")
@app.get("/chat")
@app.get("/ops")
def home(request: Request):
    return templates.TemplateResponse(
        request=request, name="index.html", context={"ops": request.url.path == "/ops"}
    )
