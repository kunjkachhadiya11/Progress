"""Local image-to-3D pipeline using an independently installed TripoSR checkout."""
import argparse
import json
import struct
import subprocess
import time
from pathlib import Path
from PIL import Image, ImageOps


def prepare_image(source: Path, destination: Path) -> None:
    if source.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("Image exceeds 10 MiB")
    with Image.open(source) as image:
        if image.format not in {"JPEG", "PNG"}:
            raise ValueError("Expected JPEG or PNG")
        if image.width * image.height > 20_000_000:
            raise ValueError("Image exceeds 20 megapixels")
        image.load()
        normalized = ImageOps.exif_transpose(image).convert("RGBA")
        normalized.save(destination, format="PNG")


def validate_glb(path: Path) -> dict:
    """Check GLB container and presence of mesh primitives."""
    with path.open("rb") as stream:
        header = stream.read(12)
        if len(header) != 12:
            raise ValueError("Truncated GLB header")
        magic, version, length = struct.unpack("<4sII", header)
        if magic != b"glTF" or version != 2 or length != path.stat().st_size:
            raise ValueError("Invalid GLB header")
        chunk_header = stream.read(8)
        if len(chunk_header) != 8:
            raise ValueError("Missing JSON chunk")
        size, kind = struct.unpack("<II", chunk_header)
        if kind != 0x4E4F534A or size > length - 20:
            raise ValueError("Invalid JSON chunk")
        document = json.loads(stream.read(size).decode("utf-8"))
        if not any(mesh.get("primitives") for mesh in document.get("meshes", [])):
            raise ValueError("GLB has no mesh primitives")
        return {"version": version, "bytes": length, "meshes": len(document["meshes"])}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--triposr-dir", type=Path, required=True)
    parser.add_argument("--python", required=True, help="Python executable in TripoSR environment")
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    parser.add_argument("--checkpoint", required=True, help="Pinned local checkpoint directory")
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    repo = args.triposr_dir.resolve()
    checkpoint = Path(args.checkpoint).resolve()
    if not (repo / "run.py").is_file() or not (checkpoint / "config.yaml").is_file() or not (checkpoint / "model.ckpt").is_file():
        parser.error("Provide a TripoSR checkout and local checkpoint with config.yaml and model.ckpt")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    normalized = output / "normalized.png"
    prepare_image(args.image, normalized)
    subprocess.run([
        args.python, str(repo / "run.py"), str(normalized),
        "--pretrained-model-name-or-path", str(checkpoint),
        "--device", args.device, "--model-save-format", "glb",
        "--output-dir", str(output / "result")
    ], cwd=repo, check=True)
    mesh_path = output / "result" / "0" / "mesh.glb"
    refined_path = mesh_path.with_name("mesh-refined.glb")
    try:
        refinement = subprocess.run(
            [args.python, "-B", "-m", "ml.refine", str(mesh_path), str(refined_path)],
            cwd=Path(__file__).resolve().parent.parent, check=True, capture_output=True, text=True)
        validate_glb(refined_path)
        refinement_report = json.loads(refinement.stdout)
        refined_path.replace(mesh_path)
    except (subprocess.SubprocessError, OSError, ValueError) as error:
        # Keep the original generated mesh if optional refinement fails.
        refinement_report = {"status": "skipped", "reason": type(error).__name__}
    report = validate_glb(mesh_path)
    report["refinement"] = refinement_report
    report.update({"elapsed_seconds": time.perf_counter() - start, "device_requested": args.device,
                   "checkpoint": str(checkpoint)})
    (output / "run.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
