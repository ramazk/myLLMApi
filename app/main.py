import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse

from app.database import engine, Base
from app.config import settings

# Configure uvicorn log level from settings
logging.getLogger("uvicorn.access").setLevel(settings.log_level.upper())
logging.getLogger("uvicorn").setLevel(settings.log_level.upper())

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield

app = FastAPI(title="myllmapi", lifespan=lifespan)

# Mount static files
import os
os.makedirs("app/static", exist_ok=True)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def root():
    return "<h1>myllmapi is running</h1><a href='/admin'>Go to Admin</a>"

from app.routes import proxy, admin_ui, admin_api

app.include_router(admin_api.router, prefix="/admin/api", tags=["admin_api"])
app.include_router(admin_ui.router, prefix="/admin", tags=["admin_ui"])
app.include_router(proxy.router, prefix="/v1", tags=["proxy"])
