"""Local-only HTTP fallback when FastAPI dependencies are unavailable."""
import io
import json
import mimetypes
import os
import subprocess
import sys
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageOps
from backend.geometry_plan import create_plan, validate_plan
from backend.vision import analyze
from backend.view_checks import check_distinct
from backend.model_config import configure_model
from backend.jobs import Jobs, ModelNotConfigured

configure_model()

ROOT = Path(__file__).resolve().parent.parent
MAX_BODY = 31 * 1024 * 1024


def run_model(source, output):
    plan = source.parent / "plan.json"
    if plan.exists():
        python = os.environ.get("TRIPOSR_PYTHON", sys.executable)
        subprocess.run([python, "-B", "-m", "ml.guided", str(plan.resolve()),
                        str((output / "result" / "0" / "mesh.glb").resolve())],
                       cwd=ROOT, check=True, timeout=300)
        return
    if (source.parent / "dice.flag").exists():
        python = os.environ.get("TRIPOSR_PYTHON", sys.executable)
        subprocess.run([python, "-B", "-m", "ml.dice",
                        str((output / "result" / "0" / "mesh.glb").resolve())],
                       cwd=ROOT, check=True, timeout=300)
        return
    required = ("TRIPOSR_DIR", "TRIPOSR_PYTHON", "TRIPOSR_CHECKPOINT")
    if not all(os.environ.get(key) for key in required):
        raise ModelNotConfigured("Configure TripoSR first")
    right, top = source.parent / "right.png", source.parent / "top.png"
    if right.is_file() and top.is_file():
        output_mesh = output / "result" / "0" / "mesh.glb"
        options = source.parent / "options.json"
        quality = json.loads(options.read_text(encoding="utf-8")).get("quality", "balanced") if options.exists() else "balanced"
        resolution = {"preview": 96, "balanced": 192, "detailed": 256}.get(quality, 192)
        subprocess.run([os.environ["TRIPOSR_PYTHON"], "-B", "-m", "ml.visual_hull",
                        str(source.resolve()), str(right.resolve()), str(top.resolve()),
                        str(output_mesh.resolve()), "--resolution", str(resolution)], cwd=ROOT, check=True, timeout=3600)
        return
    subprocess.run([sys.executable, "-B", "-m", "ml.pipeline", str(source),
                    "--triposr-dir", os.environ["TRIPOSR_DIR"],
                    "--python", os.environ["TRIPOSR_PYTHON"],
                    "--checkpoint", os.environ["TRIPOSR_CHECKPOINT"],
                    "--device", os.environ.get("TRIPOSR_DEVICE", "cpu"),
                    "--output", str(output)], cwd=ROOT, check=True, timeout=3600)


class Handler(BaseHTTPRequestHandler):
    def send_data(self, code, data, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, code, data):
        self.send_data(code, json.dumps(data).encode(), "application/json")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health":
            configured = all(os.environ.get(k) for k in ("TRIPOSR_DIR", "TRIPOSR_PYTHON", "TRIPOSR_CHECKPOINT"))
            return self.send_json(200, {"status": "ok", "model_configured": configured, "mode": "local-fallback"})
        files = {"/ui/": "index.html", "/ui/index.html": "index.html",
                 "/ui/style.css": "style.css", "/ui/app.js": "app.js"}
        if path in files:
            file = ROOT / "frontend" / files[path]
            return self.send_data(200, file.read_bytes(), mimetypes.guess_type(file)[0] or "application/octet-stream")
        parts = path.strip("/").split("/")
        if len(parts) in (3, 4) and parts[:2] == ["v1", "jobs"]:
            job = self.server.jobs.get(parts[2])
            if not job:
                return self.send_json(404, {"detail": "Job not found"})
            if len(parts) == 3:
                if job["status"] == "completed":
                    job["download_url"] = "/v1/jobs/" + parts[2] + "/asset"
                return self.send_json(200, job)
            if parts[3] == "asset" and job["status"] == "completed":
                file = self.server.jobs.asset(parts[2])
                if file.is_file():
                    return self.send_data(200, file.read_bytes(), "model/gltf-binary")
        self.send_json(404, {"detail": "Not found"})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path in ("/v1/plan", "/v1/guided"):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 16000:
                    return self.send_json(400, {"detail": "Invalid request size"})
                data = json.loads(self.rfile.read(length))
                if path == "/v1/plan":
                    return self.send_json(200, create_plan(data.get("description", "")))
                plan = validate_plan(data)
                job_id = self.server.jobs.submit(b"", plan=plan)
                return self.send_json(202, {"job_id": job_id, "status": "queued", "status_url": "/v1/jobs/" + job_id})
            except (ValueError, TypeError, AttributeError) as error:
                return self.send_json(400, {"detail": str(error)})
            except RuntimeError as error:
                return self.send_json(503, {"detail": str(error)})
        if urlsplit(self.path).path == "/v1/analyze":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BODY:
                    return self.send_json(413, {"detail": "Upload too large or empty"})
                prefix = ("Content-Type: " + self.headers.get("Content-Type", "") + "\r\nMIME-Version: 1.0\r\n\r\n").encode()
                message = BytesParser(policy=default).parsebytes(prefix + self.rfile.read(length))
                part = next(p for p in message.iter_parts() if p.get_param("name", header="content-disposition") == "file")
                data = part.get_payload(decode=True)
                if len(data) > 10 * 1024 * 1024:
                    return self.send_json(413, {"detail": "Image exceeds 10 MiB"})
                with Image.open(io.BytesIO(data)) as image:
                    if image.format not in ("JPEG", "PNG") or image.width * image.height > 20_000_000:
                        raise ValueError("Invalid image")
                    image.load()
            except Exception:
                return self.send_json(400, {"detail": "Expected a valid JPEG or PNG"})
            try:
                return self.send_json(200, analyze(data))
            except RuntimeError as error:
                return self.send_json(503, {"detail": str(error)})
        if urlsplit(self.path).path == "/v1/dice":
            job_id = self.server.jobs.submit(b"", kind="dice")
            return self.send_json(202, {"job_id": job_id, "status": "queued", "status_url": "/v1/jobs/" + job_id})
        if urlsplit(self.path).path != "/v1/jobs":
            return self.send_json(404, {"detail": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                return self.send_json(413, {"detail": "Upload too large or empty"})
            prefix = ("Content-Type: " + self.headers.get("Content-Type", "") + "\r\nMIME-Version: 1.0\r\n\r\n").encode()
            message = BytesParser(policy=default).parsebytes(prefix + self.rfile.read(length))
            parts = {p.get_param("name", header="content-disposition"): p.get_payload(decode=True)
                     for p in message.iter_parts()}
            data = parts["file"]
            views = {}
            quality = parts.get("quality", b"balanced").decode("ascii")
            if quality not in ("preview", "balanced", "detailed"):
                raise ValueError("Unknown quality")
            if "mode" in parts and parts["mode"] == b"multiview":
                for name in ("right", "top"):
                    raw = parts[name]
                    if len(raw) > 10 * 1024 * 1024:
                        raise ValueError("Image too large")
                    with Image.open(io.BytesIO(raw)) as view:
                        if view.format not in ("JPEG", "PNG") or view.width * view.height > 20_000_000:
                            raise ValueError("Invalid view")
                        view.load()
                        buf = io.BytesIO()
                        ImageOps.exif_transpose(view).convert("RGBA").save(buf, format="PNG")
                        views[name] = buf.getvalue()
            if len(data) > 10 * 1024 * 1024:
                return self.send_json(413, {"detail": "Image exceeds 10 MiB"})
            with Image.open(io.BytesIO(data)) as image:
                if image.format not in ("JPEG", "PNG") or image.width * image.height > 20_000_000:
                    raise ValueError("Invalid image")
                image.load()
                buffer = io.BytesIO()
                ImageOps.exif_transpose(image).convert("RGBA").save(buffer, format="PNG")
        except Exception:
            return self.send_json(400, {"detail": "Expected a valid JPEG or PNG"})
        if views:
            try:
                check_distinct({"front": buffer.getvalue(), **views})
            except ValueError as error:
                return self.send_json(400, {"detail": str(error)})
        description = parts.get("description", b"").decode("utf-8", errors="replace")[:8000
        ]
        job_id = self.server.jobs.submit(buffer.getvalue(), views, quality, description=description)
        self.send_json(202, {"job_id": job_id, "status": "queued", "status_url": "/v1/jobs/" + job_id})


def main():
    os.chdir(ROOT)
    jobs = Jobs(os.environ.get("JOB_DATA_DIR", "runs/jobs"), run_model)
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    server.jobs = jobs
    print("Open http://127.0.0.1:8000/ui/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        jobs.close()


if __name__ == "__main__":
    main()


