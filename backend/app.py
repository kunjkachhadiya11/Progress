"""Local development API for image-to-3D jobs."""
import io
import os
import subprocess
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps
from backend.model_config import configure_model
from backend.jobs import Jobs, ModelNotConfigured

configure_model()

MAX_BYTES = 10 * 1024 * 1024


def run_model(source, output):
    if not all(os.environ.get(k) for k in ("TRIPOSR_DIR", "TRIPOSR_PYTHON", "TRIPOSR_CHECKPOINT")):
        raise ModelNotConfigured("Configure TripoSR first")
    command = [sys.executable, "-m", "ml.pipeline", str(source),
               "--triposr-dir", os.environ["TRIPOSR_DIR"],
               "--python", os.environ["TRIPOSR_PYTHON"],
               "--checkpoint", os.environ["TRIPOSR_CHECKPOINT"],
               "--device", os.environ.get("TRIPOSR_DEVICE", "cpu"),
               "--output", str(output)]
    subprocess.run(command, check=True, timeout=3600)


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


@app.post("/v1/jobs", status_code=202)
def submit(file: UploadFile = File(...)):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Image exceeds 10 MiB")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("JPEG", "PNG") or image.width * image.height > 20_000_000:
                raise ValueError("Unsupported image")
            image.load()
            image = ImageOps.exif_transpose(image).convert("RGBA")
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
    except Exception:
        raise HTTPException(400, "Expected a valid JPEG or PNG up to 20 megapixels")
    job_id = app.state.jobs.submit(buffer.getvalue())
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


