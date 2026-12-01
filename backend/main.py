from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import admin, auth, data, data_io, jobs, settings
from core.config import get_settings

app = FastAPI(title="Datatrawl API", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Row-Count"],
)

api = APIRouter(prefix="/api")


@api.get("/health", tags=["meta"])
async def health():
    return {"status": "ok"}


api.include_router(auth.router)
api.include_router(jobs.router)
api.include_router(data_io.router)  # before `data` so /data/export & /data/import win over /data/{id}
api.include_router(data.router)
api.include_router(admin.router)
app.include_router(api)
api.include_router(settings.router)