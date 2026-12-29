import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import analytics, assistant, dashboard, inventory, meta, reports
from app.core.config import get_settings
from app.core.errors import AppError, error_response

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("retail_bi.http")

settings = get_settings()
app = FastAPI(title="Retail BI Agent API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    expose_headers=["X-Request-ID", "Content-Disposition"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex[:12]
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request.state.request_id
    logger.info(
        "request_id=%s %s %s status=%s latency_ms=%.0f",
        request.state.request_id, request.method, request.url.path, response.status_code, elapsed_ms,
    )
    return response


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError):
    return error_response(request, exc.status_code, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    where = ".".join(str(p) for p in first["loc"] if p not in ("query", "body"))
    return error_response(request, 422, "validation_error", f"{where}: {first['msg']}" if where else first["msg"])


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(request: Request, exc: StarletteHTTPException):
    return error_response(request, exc.status_code, "http_error", str(exc.detail))


@app.exception_handler(Exception)
async def handle_unexpected(request: Request, exc: Exception):
    logger.exception("unhandled error request_id=%s", getattr(request.state, "request_id", None))
    return error_response(request, 500, "internal_error", "Something went wrong on our side. Please try again.")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


for module in (meta, dashboard, analytics, inventory, assistant, reports):
    app.include_router(module.router, prefix="/api/v1")
