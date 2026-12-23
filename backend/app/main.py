from fastapi import FastAPI

app = FastAPI(title="DevQA Platform")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
