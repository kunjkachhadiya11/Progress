import json
import struct
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from ml.pipeline import prepare_image, validate_glb


class PipelineTests(unittest.TestCase):
    def test_normalize(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.new("RGB", (32, 24), "red").save(root / "input.jpg")
            prepare_image(root / "input.jpg", root / "output.png")
            with Image.open(root / "output.png") as result:
                self.assertEqual(result.mode, "RGBA")
                self.assertEqual(result.size, (32, 24))

    def test_invalid_glb(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.glb"
            path.write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                validate_glb(path)

    def test_container(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.glb"
            payload = json.dumps({"meshes": [{"primitives": [{}]}]}).encode()
            payload += b" " * (-len(payload) % 4)
            path.write_bytes(struct.pack("<4sIIII", b"glTF", 2, 20 + len(payload), len(payload), 0x4E4F534A) + payload)
            self.assertEqual(validate_glb(path)["meshes"], 1)


if __name__ == "__main__":
    unittest.main()
