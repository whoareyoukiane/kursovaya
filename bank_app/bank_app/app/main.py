"""Точка входа: приложение FastAPI + раздача SPA-фронтенда."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .db import Base, SessionLocal, engine
from .routers import accounts, admin, auth, loans, transfers
from .seed import ensure_admin

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        ensure_admin(db)
    yield


app = FastAPI(
    title="Банк: веб-приложение для оптимизации работы",
    description="REST API личного кабинета клиента и панели администратора банка.",
    version="1.0.0",
    lifespan=lifespan,
)

for module in (auth, accounts, transfers, loans, admin):
    app.include_router(module.router)

app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(FRONTEND_DIR / "index.html")
