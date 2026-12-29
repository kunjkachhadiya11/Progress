import tempfile
import time
import unittest
from pathlib import Path
from backend.jobs import Jobs


def wait_for(jobs, job_id):
    for _ in range(200):
        job = jobs.get(job_id)
        if job["status"] in ("completed", "failed"):
            return job
        time.sleep(0.01)
    raise TimeoutError("Job did not finish")


class JobTests(unittest.TestCase):
    def test_success(self):
        def runner(source, output):
            target = output / "result" / "0"
            target.mkdir(parents=True)
            (target / "mesh.glb").write_bytes(b"test fixture")
        with tempfile.TemporaryDirectory() as directory:
            jobs = Jobs(directory, runner)
            try:
                job_id = jobs.submit(b"image fixture")
                self.assertEqual(wait_for(jobs, job_id)["status"], "completed")
                self.assertTrue(jobs.asset(job_id).is_file())
            finally:
                jobs.close()

    def test_failure(self):
        def runner(source, output):
            raise RuntimeError("test failure")
        with tempfile.TemporaryDirectory() as directory:
            jobs = Jobs(directory, runner)
            try:
                job_id = jobs.submit(b"image fixture")
                self.assertEqual(wait_for(jobs, job_id)["status"], "failed")
            finally:
                jobs.close()


if __name__ == "__main__":
    unittest.main()
