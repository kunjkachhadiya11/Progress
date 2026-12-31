# Guided primitive generation

The local vision model describes an uploaded image. Review that description,
then choose **Create geometry plan**. Ollama's `llama3.2:3b` proposes an editable
assembly of boxes, spheres, cylinders and cones. Choose **Generate guided model**
to export the reviewed plan as a GLB.

The plan uses relative units. Each part has a shape, a hex color, full XYZ size,
XYZ center and optional XYZ Euler rotation in degrees. Z is up. Rotation is
applied before translation. A cylinder or cone starts along Z. Plans may contain
1–32 parts.

Example

```json
{
  "parts": [
    {
      "shape": "cylinder",
      "color": "#cc1122",
      "size": [0.6, 0.6, 1.0],
      "center": [0, 0, 0.5],
      "rotation": [0, 0, 0]
    }
  ]
}
```

The vision caption can be inaccurate. Review dimensions, colors, part placement
and hidden features before generating. This mode constructs primitives from the
plan and does not reproduce image textures or arbitrary organic shapes. Use
single-image TripoSR or three-view reconstruction for other objects.

## Local setup

Start Ollama and ensure these models are installed

```cmd
ollama pull moondream
ollama pull llama3.2:3b
```

Run the existing local server from the repository root

```cmd
python -B -m backend.local_server
```

Open http://127.0.0.1:8000/ui/ . The TripoSR Python environment must also contain
NumPy, trimesh and scikit-image for GLB export.
