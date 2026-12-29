"""Conservative cleanup for TripoSR vertex-colored meshes."""
import argparse
import json
from pathlib import Path
import numpy as np
import trimesh


def refine(source, destination):
    scene = trimesh.load(str(source), force="scene", process=False)
    report = []
    for mesh in scene.geometry.values():
        if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) < 10:
            continue
        before = len(mesh.faces)
        groups = trimesh.graph.connected_components(
            mesh.face_adjacency, nodes=np.arange(len(mesh.faces)), min_len=1)
        areas = [float(mesh.area_faces[group].sum()) for group in groups]
        largest = max(areas, default=0)
        # Retain the main object and substantial disconnected pieces.
        if largest > 0:
            keep = np.zeros(len(mesh.faces), dtype=bool)
            for group, area in zip(groups, areas):
                if area >= largest * 0.002:
                    keep[group] = True
            mesh.update_faces(keep)
            mesh.remove_unreferenced_vertices()
        if len(mesh.faces) >= 10:
            trimesh.smoothing.filter_taubin(mesh, iterations=4)
        report.append({"faces_before": before, "faces_after": len(mesh.faces),
                       "components_before": len(groups)})
    if not scene.geometry:
        raise ValueError("Empty scene")
    destination.parent.mkdir(parents=True, exist_ok=True)
    scene.export(str(destination), file_type="glb")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path)
    args = p.parse_args()
    print(json.dumps(refine(args.source, args.destination)))
