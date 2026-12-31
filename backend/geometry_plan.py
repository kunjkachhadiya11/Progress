"""Validate and generate primitive geometry plans from reviewed descriptions."""
import json
import math
import re
from urllib.request import Request, urlopen

SHAPES = ("box", "sphere", "cylinder", "cone")


def validate_plan(plan):
    if not isinstance(plan, dict) or not isinstance(plan.get("parts"), list):
        raise ValueError("Plan must contain a parts array.")
    if not 1 <= len(plan["parts"]) <= 32:
        raise ValueError("Plan must contain 1–32 parts.")
    for part in plan["parts"]:
        if not isinstance(part, dict) or part.get("shape") not in SHAPES:
            raise ValueError("Each part needs a supported shape.")
        if not isinstance(part.get("color"), str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", part["color"]):
            raise ValueError("Colors must be hex values such as #cc1122.")
        for key in ("size", "center"):
            values = part.get(key)
            if not isinstance(values, list) or len(values) != 3:
                raise ValueError(key + " must contain three numbers.")
            if any(type(v) not in (float, int) or not math.isfinite(v) or abs(v) > 100 for v in values):
                raise ValueError("Invalid " + key)
        rotation = part.get("rotation", [0, 0, 0])
        if (not isinstance(rotation, list) or len(rotation) != 3 or
            any(type(v) not in (float, int) or not math.isfinite(v) or abs(v) > 360 for v in rotation)):
            raise ValueError("Rotation must contain three angles between -360 and 360 degrees.")
        if min(part["size"]) < .01:
            raise ValueError("Part sizes must be positive.")
    return plan


def create_plan(description):
    if not isinstance(description, str) or not description.strip():
        raise ValueError("Enter an object description first.")
    schema = {
        "type": "object", "properties": {"parts": {"type": "array", "minItems": 1, "maxItems": 12, "items": {
            "type": "object", "properties": {
                "shape": {"type": "string", "enum": list(SHAPES)},
                "color": {"type": "string"},
                "size": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                "center": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                "rotation": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}},
            "required": ["shape", "color", "size", "center", "rotation"]}}},
        "required": ["parts"]}
    prompt = ("Make an approximate 3D primitive assembly for the following object. "
              "Use boxes, spheres, cylinders and cones. Z is up. Each part has full XYZ size, "
              "XYZ center, XYZ Euler rotation in degrees, and a hex RGB color. Keep the overall object about one unit tall. "
              "Use only a few parts. Return the plan as JSON. Object description: " + description[:2000])
    payload = {"model": "llama3.2:3b", "prompt": prompt, "format": schema,
               "stream": False, "options": {"temperature": 0, "num_predict": 800}}
    request = Request("http://127.0.0.1:11434/api/generate", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=240) as response:
            text = json.load(response)["response"]
        return validate_plan(json.loads(text))
    except (OSError, ValueError, KeyError) as error:
        raise RuntimeError("Could not create a valid plan. Check Ollama and try a simpler description.") from error
