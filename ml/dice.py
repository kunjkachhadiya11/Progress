"""Generate a rounded red die with five white pips on every face."""
import argparse
from pathlib import Path
import numpy as np
import trimesh
from skimage.measure import marching_cubes


def linear_rgba(rgb):
    # glTF baseColorFactor uses linear RGB.
    def linear(channel):
        c = channel / 255
        return round(255 * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4))
    return [*(linear(c) for c in rgb), 255]


def generate(output):
    # Sample a rounded-box signed distance field.
    axis = np.linspace(-.55, .55, 97)
    xyz = np.stack(np.meshgrid(axis, axis, axis, indexing="ij"), axis=-1)
    radius = .065
    q = np.abs(xyz) - (.5 - radius)
    field = np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(axis=-1), 0) - radius
    step = float(axis[1] - axis[0])
    vertices, faces, _, _ = marching_cubes(field, 0, spacing=(step,)*3)
    body = trimesh.Trimesh(vertices=vertices + axis[0], faces=faces, process=True)
    body.fix_normals()
    red = trimesh.visual.material.PBRMaterial(
        name="Dice red", baseColorFactor=linear_rgba((205, 12, 27)), metallicFactor=0.0, roughnessFactor=0.28)
    white = trimesh.visual.material.PBRMaterial(
        name="Pip white", baseColorFactor=linear_rgba((250, 247, 239)), metallicFactor=0.0, roughnessFactor=0.48)
    body.visual = trimesh.visual.TextureVisuals(material=red)
    scene = trimesh.Scene()
    scene.add_geometry(body, node_name="Rounded red body")
    normals = [(1,0,0), (-1,0,0), (0,1,0), (0,-1,0), (0,0,1), (0,0,-1)]
    pattern = [(-.235,-.235), (-.235,.235), (0,0), (.235,-.235), (.235,.235)]
    for face_index, normal in enumerate(normals):
        n = np.array(normal, dtype=float)
        u = np.array([1.,0,0]) if abs(n[0]) < .5 else np.array([0.,1,0])
        v = np.cross(n, u)
        orient = trimesh.geometry.align_vectors([0,0,1], n)
        for pip_index, (a,b) in enumerate(pattern):
            pip = trimesh.creation.cylinder(radius=.077, height=.006, sections=48)
            transform = orient.copy()
            transform[:3, 3] = n*.5005 + u*a + v*b
            pip.apply_transform(transform)
            pip.visual = trimesh.visual.TextureVisuals(material=white)
            scene.add_geometry(pip, node_name=f"Face {face_index+1} pip {pip_index+1}")
    output.parent.mkdir(parents=True, exist_ok=True)
    scene.export(str(output), file_type="glb")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    generate(parser.parse_args().output)
