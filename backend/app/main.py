from fastapi import FastAPI

from app.routers import auth, repos, stats, webhooks

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="DevQA Platform")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(repos.router)
app.include_router(webhooks.router)
app.include_router(stats.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
