from fastapi import FastAPI

from app.routers import auth, repos

app = FastAPI(title="DevQA Platform")
app.include_router(auth.router)
app.include_router(repos.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
