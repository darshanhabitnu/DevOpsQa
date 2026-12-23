from fastapi import FastAPI

from app.routers import auth

app = FastAPI(title="DevQA Platform")
app.include_router(auth.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
