"""Local image understanding through Ollama."""
import base64
import json
import os
from urllib.request import Request, urlopen
from urllib.error import URLError

PROMPT = """Describe the object in the image for a 3D artist. Return a JSON object
with keys object, shape, colors (array), visible_parts (array), description,
and unknown (array). Describe only visible evidence. Put hidden or uncertain
features in unknown. Avoid inventing measurements or unseen details."""


def analyze(image_bytes):
    payload = {"model": os.environ.get("VISION_MODEL", "moondream"), "prompt": PROMPT,
               "images": [base64.b64encode(image_bytes).decode("ascii")],
               "stream": False, "format": "json", "options": {"temperature": 0}}
    request = Request("http://127.0.0.1:11434/api/generate",
                      data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=240) as response:
            result = json.load(response)
    except (URLError, TimeoutError, OSError) as error:
        raise RuntimeError("Ollama is unavailable. Start Ollama and check that moondream is installed.") from error
    text = result.get("response", "")
    try:
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise ValueError()
    except ValueError:
        parsed = {"description": text, "unknown": ["Model response was not structured JSON."]}
    return parsed
