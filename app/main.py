from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    bp_analysis_api,
    bp_diagnosis_test_api,
    conversation_api,
    file_api,
    industry_api,
    performance_api,
    project_api,
    user_api,
    web_api,
)
from app.core.config import get_settings
from app.storage.database import create_database


settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_database()
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(conversation_api.router)
app.include_router(user_api.router)
app.include_router(web_api.router)
app.include_router(industry_api.router)
app.include_router(file_api.router)
app.include_router(project_api.router)
app.include_router(bp_analysis_api.router)
app.include_router(bp_diagnosis_test_api.router)
app.include_router(performance_api.router)
