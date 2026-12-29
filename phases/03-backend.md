# Phase 03 — Backend and jobs

## Status

A local FastAPI prototype is implemented with a SQLite job store and a single background worker. The real TripoSR execution path depends on the unfinished Phase 2 environment.

## Run locally

From the repository root, create and activate a virtual environment, then install dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open [the API documentation](http://127.0.0.1:8000/docs).

Before submitting a real generation, configure the model environment in the same terminal using actual paths.

```powershell
$env:TRIPOSR_DIR = "C:\models\TripoSR"
$env:TRIPOSR_PYTHON = "C:\models\TripoSR\.venv\Scripts\python.exe"
$env:TRIPOSR_CHECKPOINT = "C:\models\triposr-weights"
$env:TRIPOSR_DEVICE = "cpu"
```

Restart the API after setting variables. GPU execution requires a compatible model environment and hardware. Job data defaults to `runs/jobs`; set `JOB_DATA_DIR` to change it.

## Endpoints

| Method | Path | Behavior |
|---|---|---|
| GET | /health | Process health and whether model paths are configured |
| POST | /v1/jobs | Multipart file field named `file`, returns job ID |
| GET | /v1/jobs/{job_id} | Current state and download URL when complete |
| GET | /v1/jobs/{job_id}/asset | Download completed GLB |

## Tests

```powershell
python -B -m unittest discover -s tests -v
```

Job tests use a fake runner and do not establish model quality or real inference.

## Limitations and remaining work

This is a single-process local prototype. Restarting marks unfinished jobs failed. It does not yet provide a durable distributed queue, PostgreSQL migrations, automatic retries, hosted multi-user ownership, retention cleanup or production deployment. Do not expose it as a public service. Complete actual inference and API integration tests before advancing to a hosted pilot.

## Local fallback when package installation is unavailable

If FastAPI installation fails, the local fallback can run with Python and Pillow:

```powershell
python -B -m backend.local_server
```

Open http://127.0.0.1:8000/ui/. Stop the server with Ctrl+C when running in a terminal. The fallback is intended for local development only. Real generation still requires the TripoSR environment variables described above.
