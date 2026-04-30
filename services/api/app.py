import os
import sys
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

MODEL_DIR = Path(__file__).resolve().parents[1] / "model"
ROOT_DIR = Path(__file__).resolve().parents[2]
WEB_DIR = ROOT_DIR / "web"

sys.path.append(str(MODEL_DIR))

from gemma_adapter import is_gemma_configured, is_gemma_required, process_chore_input  # noqa: E402


class ChoreInput(BaseModel):
    id: str = Field(default="")
    type: str = Field(default="text")
    text: str | None = None
    transcript: str | None = None
    imageRefs: list[str] | None = None
    imageDataUrls: list[str] | None = None
    createdAt: str | None = None
    source: str = Field(default="web")
    sourceToggles: Dict[str, bool] | None = None


app = FastAPI(
    title="ChoreDeck AI API",
    version="0.2.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
if allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["*"],
    )


@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    return {"ok": True, "service": "choredeck-api"}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    gemma_configured = is_gemma_configured()
    if is_gemma_required() and not gemma_configured:
        raise HTTPException(status_code=503, detail="Gemma endpoint is required but not configured.")
    return {
        "ok": True,
        "gemmaConfigured": gemma_configured,
        "gemmaRequired": is_gemma_required(),
        "webMounted": WEB_DIR.exists(),
    }


@app.post("/api/process")
def process(input_payload: ChoreInput) -> Dict[str, Any]:
    try:
        return process_chore_input(input_payload.model_dump(exclude_none=True))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/config")
def config() -> Dict[str, Any]:
    return {
        "apiMode": "azure-container-app",
        "gemmaConfigured": is_gemma_configured(),
        "gemmaRequired": is_gemma_required(),
        "model": os.getenv("GEMMA_MODEL", "google/gemma-4-E2B-it"),
    }


if WEB_DIR.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


@app.get("/{path:path}")
def serve_web(path: str):
    if path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")

    requested = (WEB_DIR / path).resolve()
    if WEB_DIR.exists() and requested.is_file() and WEB_DIR in requested.parents:
        return FileResponse(requested)

    index = WEB_DIR / "index.html"
    if index.exists():
        return FileResponse(index)

    raise HTTPException(status_code=404, detail="Web app not found")
