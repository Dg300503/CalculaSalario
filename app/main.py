from __future__ import annotations

import os
import secrets
import warnings
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from starlette.middleware.sessions import SessionMiddleware

from . import __version__
from .database import SessionLocal, init_db
from .models import User
from .routes import (
    api,
    auth,
    dashboard,
    dsr,
    employees,
    overtime,
    parameters,
    payrolls,
    reports,
    tax,
    users,
)
from .seed import seed_database
from .web import render


APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
IS_PRODUCTION = APP_ENV in {"prod", "production", "producao", "produção"}
SESSION_SECRET = os.getenv("SECRET_KEY")
if not SESSION_SECRET:
    if IS_PRODUCTION:
        raise RuntimeError("SECRET_KEY é obrigatória quando APP_ENV=production.")
    SESSION_SECRET = secrets.token_urlsafe(48)
    warnings.warn(
        "SECRET_KEY não definida; foi gerada uma chave temporária. "
        "As sessões serão invalidadas quando o processo reiniciar.",
        RuntimeWarning,
        stacklevel=2,
    )


def _env_bool(name: str, default: bool = True) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "sim"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Execuções locais continuam autocontidas. No contêiner, o entrypoint
    # aplica as migrações e o seed uma única vez antes de iniciar os workers.
    if _env_bool("AUTO_INIT_DB", True):
        init_db()
        with SessionLocal() as db:
            seed_database(db)
    yield


app = FastAPI(
    title="Folha de Pagamentos",
    description="Gestão de folha com horas extras, DSR, INSS e IRRF versionados.",
    version=__version__,
    lifespan=lifespan,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.middleware("http")
async def authentication_middleware(request: Request, call_next):
    path = request.url.path
    public = path == "/login" or path == "/api/health" or path.startswith("/static/")
    request.state.user = None
    if public:
        return await call_next(request)

    user_id = request.session.get("user_id")
    if not user_id:
        if path.startswith("/api/"):
            return JSONResponse({"detail": "Autenticação necessária."}, status_code=401)
        return RedirectResponse(f"/login?next={path}", status_code=303)

    with SessionLocal() as db:
        user = db.scalars(
            select(User).where(User.id == user_id, User.active.is_(True))
        ).first()
        if not user:
            request.session.clear()
            if path.startswith("/api/"):
                return JSONResponse({"detail": "Sessão inválida."}, status_code=401)
            return RedirectResponse("/login", status_code=303)
        request.state.user = user
    return await call_next(request)


app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    same_site="lax",
    https_only=os.getenv("HTTPS_ONLY", "false").lower() in {"1", "true", "yes", "on"},
    max_age=60 * 60 * 12,
)

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(employees.router)
app.include_router(dsr.router)
app.include_router(overtime.router)
app.include_router(parameters.router)
app.include_router(tax.router)
app.include_router(payrolls.router)
app.include_router(payrolls.export_router)
app.include_router(users.router)
app.include_router(users.account_router)
app.include_router(reports.router)
app.include_router(api.router)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    title = {
        403: "Acesso negado",
        404: "Página não encontrada",
        409: "Operação não permitida",
    }.get(exc.status_code, "Erro")
    return render(
        request,
        "error.html",
        {"section": "error", "title": title, "message": str(exc.detail)},
        status_code=exc.status_code,
    )
