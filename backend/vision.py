"""Local image understanding through Ollama."""
import base64
import json
import os
import re
from urllib.request import Request, urlopen
from urllib.error import URLError

PROMPT = ("Describe the visible object in this image in two short sentences for a 3D artist. "
          "Mention its shape, visible colors and distinctive surface details. "
          "Only describe what you can see. Do not guess hidden sides.")


def analyze(image_bytes):
    payload = {"model": os.environ.get("VISION_MODEL", "moondream"), "prompt": PROMPT,
               "images": [base64.b64encode(image_bytes).decode("ascii")],
               "stream": False, "options": {"temperature": 0, "num_predict": 96, "repeat_penalty": 1.2}}
    request = Request("http://127.0.0.1:11434/api/generate",
                      data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=240) as response:
            result = json.load(response)
    except (URLError, TimeoutError, OSError) as error:
        raise RuntimeError("Ollama is unavailable. Start Ollama and check that moondream is installed.") from error
    text = result.get("response", "").strip()
    sentences = re.split(r"(?<=[.!?])\s+", text)
    unique = []
    for sentence in sentences:
        if sentence and sentence.casefold() not in {s.casefold() for s in unique}:
            unique.append(sentence)
    return {"description": " ".join(unique[:3])[:1200],
            "unknown": ["Hidden surfaces and exact dimensions require additional views or measurements."]}
