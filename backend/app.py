"""Local development API for image-to-3D jobs."""
import io
import os
import subprocess
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps
from backend.geometry_plan import create_plan, validate_plan
from backend.vision import analyze
from backend.view_checks import check_distinct
from backend.model_config import configure_model
from backend.jobs import Jobs, ModelNotConfigured

configure_model()

MAX_BYTES = 10 * 1024 * 1024


from backend.local_server import run_model


@asynccontextmanager
async def lifespan(app):
    app.state.jobs = Jobs(os.environ.get("JOB_DATA_DIR", "runs/jobs"), run_model)
    yield
    app.state.jobs.close()


app = FastAPI(title="Image-to-3D Local API", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok", "model_configured": all(os.environ.get(k) for k in
            ("TRIPOSR_DIR", "TRIPOSR_PYTHON", "TRIPOSR_CHECKPOINT"))}


def read_image(file):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Image exceeds 10 MiB")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("JPEG", "PNG") or image.width * image.height > 20_000_000:
                raise ValueError("Unsupported image")
            image.load()
            buffer = io.BytesIO()
            ImageOps.exif_transpose(image).convert("RGBA").save(buffer, format="PNG")
            return buffer.getvalue()
    except Exception:
        raise HTTPException(400, "Expected a valid JPEG or PNG up to 20 megapixels")


@app.post("/v1/plan")
def plan_description(data: dict):
    try:
        return create_plan(data.get("description", ""))
    except ValueError as error:
        raise HTTPException(400, str(error))
    except RuntimeError as error:
        raise HTTPException(503, str(error))


@app.post("/v1/guided", status_code=202)
def guided(data: dict):
    try:
        plan = validate_plan(data)
    except ValueError as error:
        raise HTTPException(400, str(error))
    job_id = app.state.jobs.submit(b"", plan=plan)
    return {"job_id": job_id, "status": "queued", "status_url": f"/v1/jobs/{job_id}"}


@app.post("/v1/analyze")
def analyze_image(file: UploadFile = File(...)):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Image exceeds 10 MiB")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("JPEG", "PNG") or image.width * image.height > 20_000_000:
                raise ValueError()
            image.load()
    except Exception:
        raise HTTPException(400, "Expected a valid JPEG or PNG")
    try:
        return analyze(data)
    except RuntimeError as error:
        raise HTTPException(503, str(error))


@app.post("/v1/dice", status_code=202)
def dice():
    job_id = app.state.jobs.submit(b"", kind="dice")
    return {"job_id": job_id, "status": "queued", "status_url": f"/v1/jobs/{job_id}"}


@app.post("/v1/jobs", status_code=202)
def submit(file: UploadFile = File(...), mode: str = Form("single"),
           right: UploadFile | None = File(None), top: UploadFile | None = File(None), quality: str = Form("balanced"), description: str = Form("")):
    if quality not in ("preview", "balanced", "detailed"):
        raise HTTPException(400, "Unknown quality")
    if mode not in ("single", "multiview"):
        raise HTTPException(400, "Unknown reconstruction mode")
    views = {}
    if mode == "multiview":
        if right is None or top is None:
            raise HTTPException(400, "Right and top views are required")
        views = {"right": read_image(right), "top": read_image(top)}
    front = read_image(file)
    if views:
        try:
            check_distinct({"front": front, **views})
        except ValueError as error:
            raise HTTPException(400, str(error))
    job_id = app.state.jobs.submit(front, views, quality, description=description[:8000])
    return {"job_id": job_id, "status": "queued", "status_url": f"/v1/jobs/{job_id}"}


@app.get("/v1/jobs/{job_id}")
def status(job_id: str):
    job = app.state.jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job["status"] == "completed":
        job["download_url"] = f"/v1/jobs/{job_id}/asset"
    return job


@app.get("/v1/jobs/{job_id}/asset")
def asset(job_id: str):
    job = app.state.jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job["status"] != "completed":
        raise HTTPException(409, "Job is not completed")
    path = app.state.jobs.asset(job_id)
    if not path.is_file():
        raise HTTPException(404, "Asset not found")
    return FileResponse(path, media_type="model/gltf-binary", filename="mesh.glb")

# Serve the local browser interface alongside the API.
from fastapi.staticfiles import StaticFiles
app.mount("/ui", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="ui")


