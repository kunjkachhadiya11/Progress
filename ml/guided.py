"""Export a reviewed primitive assembly to GLB."""
import argparse
import json
from pathlib import Path
import numpy as np
import trimesh
from backend.geometry_plan import validate_plan
from ml.dice import linear_rgba


def generate(plan, output):
    validate_plan(plan)
    scene = trimesh.Scene()
    for i, part in enumerate(plan["parts"]):
        size = np.array(part["size"], dtype=float)
        shape = part["shape"]
        if shape == "box":
            mesh = trimesh.creation.box(extents=size)
        elif shape == "sphere":
            mesh = trimesh.creation.icosphere(subdivisions=3, radius=.5)
            mesh.apply_scale(size)
        elif shape == "cylinder":
            mesh = trimesh.creation.cylinder(radius=.5, height=1, sections=48)
            mesh.apply_scale(size)
        else:
            mesh = trimesh.creation.cone(radius=.5, height=1, sections=48)
            mesh.apply_translation([0,0,-.5])
            mesh.apply_scale(size)
        angles = np.radians(part.get("rotation", [0, 0, 0]))
        mesh.apply_transform(trimesh.transformations.euler_matrix(*angles, axes="sxyz"))
        mesh.apply_translation(part["center"])
        rgb = tuple(int(part["color"][j:j+2], 16) for j in (1,3,5))
        material = trimesh.visual.material.PBRMaterial(
            baseColorFactor=linear_rgba(rgb), metallicFactor=0, roughnessFactor=.5)
        mesh.visual = trimesh.visual.TextureVisuals(material=material)
        scene.add_geometry(mesh, node_name=f"{shape}_{i+1}")
    output.parent.mkdir(parents=True, exist_ok=True)
    scene.export(str(output), file_type="glb")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("plan", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    generate(json.loads(args.plan.read_text(encoding="utf-8")), args.output)
