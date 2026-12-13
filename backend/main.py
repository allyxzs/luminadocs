"""HTTP API for LuminaDocs."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .analysis import AnalysisError, analyze_url, demo_graph


app = FastAPI(title="LuminaDocs API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


class AnalyzeRequest(BaseModel):
    url: str | None = Field(default=None, max_length=300)
    repository: str | None = Field(default=None, max_length=300)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/demo")
def demo():
    return demo_graph()


@app.post("/api/analyze")
def analyze(payload: AnalyzeRequest):
    try:
        return analyze_url(payload.url or payload.repository or "")
    except AnalysisError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
