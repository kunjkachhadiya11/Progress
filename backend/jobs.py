"""Local SQLite job store and single-worker runner."""
from contextlib import contextmanager
import json
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime, timezone


def timestamp():
    return datetime.now(timezone.utc).isoformat()


class ModelNotConfigured(RuntimeError):
    pass


class Jobs:
    def __init__(self, root, runner):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = self.root / "jobs.sqlite3"
        self.runner = runner
        self.pool = ThreadPoolExecutor(max_workers=1)
        with self.connect() as connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, status TEXT NOT NULL, created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL, error TEXT)""")
            connection.execute("UPDATE jobs SET status='failed', error='Worker interrupted', updated_at=? WHERE status IN ('queued','processing')", (timestamp(),))

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.db, timeout=30)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def submit(self, data, views=None, quality="balanced", kind="image", description="", plan=None):
        job_id = uuid.uuid4().hex
        folder = self.root / job_id
        folder.mkdir()
        if description:
            (folder / "description.txt").write_text(description[:8000], encoding="utf-8")
        (folder / "input.png").write_bytes(data)
        if plan is not None:
            (folder / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        if kind == "dice":
            (folder / "dice.flag").touch()
        for name, content in (views or {}).items():
            if name not in ("right", "top"):
                raise ValueError("Unexpected view")
            (folder / (name + ".png")).write_bytes(content)
        if views:
            if quality not in ("preview", "balanced", "detailed"):
                raise ValueError("Unknown quality")
            (folder / "options.json").write_text(json.dumps({"quality": quality}), encoding="utf-8")
        now = timestamp()
        with self.connect() as connection:
            connection.execute("INSERT INTO jobs VALUES (?, 'queued', ?, ?, NULL)", (job_id, now, now))
        self.pool.submit(self.process, job_id)
        return job_id

    def update(self, job_id, status, error=None):
        with self.connect() as connection:
            connection.execute("UPDATE jobs SET status=?, updated_at=?, error=? WHERE id=?",
                               (status, timestamp(), error, job_id))

    def process(self, job_id):
        folder = self.root / job_id
        self.update(job_id, "processing")
        try:
            self.runner(folder / "input.png", folder / "result")
            if not (folder / "result" / "result" / "0" / "mesh.glb").is_file():
                raise RuntimeError("Output missing")
            self.update(job_id, "completed")
        except ModelNotConfigured:
            self.update(job_id, "failed", "TripoSR is not configured. Set TRIPOSR_DIR, TRIPOSR_PYTHON and TRIPOSR_CHECKPOINT before starting the server.")
        except Exception:
            self.update(job_id, "failed", "Generation failed. Check worker configuration and logs.")

    def get(self, job_id):
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row) if row else None

    def asset(self, job_id):
        return self.root / job_id / "result" / "result" / "0" / "mesh.glb"

    def close(self):
        self.pool.shutdown(wait=True)


