from fastapi import FastAPI

from app.routers import auth, repos, stats, webhooks

from fastapi.middleware.cors import CORSMiddleware

from contextlib import asynccontextmanager

from app.config import enforce_secure_settings


@asynccontextmanager
async def lifespan(_):
    enforce_secure_settings()
    yield


app = FastAPI(title="DevQA Platform", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(repos.router)
app.include_router(webhooks.router)
app.include_router(stats.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
