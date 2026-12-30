from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .analysis import build_analysis_router, find_checkpoint
from .garments import build_garment_router
from .history import build_history_router
from .routes import build_router
from .style_routes import build_style_router
from .wardrobe import build_wardrobe_router


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DRESSTUNE_")
    data_dir: Path = Path.home() / ".dresstune"
    frontend_origin: str = "http://127.0.0.1:5173"


class Health(BaseModel):
    status: str
    version: str
    data_dir: str
    model_available: bool


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"code": code, "message": message, "details": None}, status)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="DressTune", version="0.1.0")

    @app.middleware("http")
    async def check_origin(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin not in (None, settings.frontend_origin):
            return error(403, "forbidden_origin", "Origin not allowed")
        return await call_next(request)

    app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_methods=["*"], allow_headers=["*"])
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        return error(exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError):
        return error(422, "invalid_request", "The request is not valid")

    @app.get("/api/v1/health", response_model=Health)
    def health() -> Health:
        return Health(status="ok", version=app.version, data_dir=str(settings.data_dir.expanduser().resolve()), model_available=find_checkpoint(settings.data_dir.expanduser()) is not None)

    app.include_router(datasets := build_router(settings.data_dir.expanduser().resolve()))
    app.include_router(build_analysis_router(settings.data_dir.expanduser().resolve()))
    app.include_router(garments := build_garment_router(settings.data_dir.expanduser().resolve()))
    app.include_router(build_style_router(settings.data_dir.expanduser().resolve()))
    app.include_router(build_wardrobe_router(settings.data_dir.expanduser().resolve()))
    app.include_router(build_history_router(settings.data_dir.expanduser().resolve(), lambda: datasets.busy() or garments.busy()))
    return app


app = create_app()
