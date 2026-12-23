from fastapi import FastAPI

from app.routers import auth, repos, webhooks

app = FastAPI(title="DevQA Platform")
app.include_router(auth.router)
app.include_router(repos.router)
app.include_router(webhooks.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
