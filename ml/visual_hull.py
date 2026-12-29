"""Orthographic visual hull with subpixel silhouettes and blended vertex colors."""
import argparse
import os
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from skimage.measure import marching_cubes
import trimesh


def foreground(path, session):
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
        alpha = np.asarray(rgba)[:, :, 3]
        if alpha.min() == 255:
            from rembg import remove
            rgba = remove(rgba, session=session).convert("RGBA")
    alpha = np.asarray(rgba)[:, :, 3]
    ys, xs = np.where(alpha >= 128)
    if len(xs) < 20:
        raise ValueError("Foreground mask is empty")
    rgba = rgba.crop((xs.min(), ys.min(), xs.max()+1, ys.max()+1))
    rgba.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    return np.asarray(rgba)


def distance_map(mask, height, width):
    # Padding preserves the boundary when the cropped silhouette touches an edge.
    padded = np.pad(mask, 1, constant_values=False)
    scale = (height / max(mask.shape[0]-1, 1), width / max(mask.shape[1]-1, 1))
    return (distance_transform_edt(padded, sampling=scale) -
            distance_transform_edt(~padded, sampling=scale)).astype(np.float32)


def sample_distance(field, col, row, shape):
    h, w = shape
    return map_coordinates(field, [row * (h-1) + 1, col * (w-1) + 1],
                           order=1, mode="constant", cval=-1.0)


def project_colors(mesh, images, dims):
    normals = np.asarray(mesh.vertex_normals)
    coords = np.asarray(mesh.vertices) / dims + .5
    directions = np.stack([-normals[:, 1], normals[:, 0], normals[:, 2]], axis=1)
    weights = np.maximum(directions, 0) ** 4
    missing = weights.sum(axis=1) < 1e-6
    weights[missing] = np.abs(directions[missing]) ** 4
    weights /= np.maximum(weights.sum(axis=1, keepdims=True), 1e-8)
    mappings = [(coords[:, 0], 1-coords[:, 2]),
                (coords[:, 1], 1-coords[:, 2]),
                (coords[:, 0], 1-coords[:, 1])]
    rgb = np.zeros((len(coords), 3), dtype=np.float32)
    for i, (image, (col, row)) in enumerate(zip(images, mappings)):
        mask = image[:, :, 3] >= 128
        if not mask.any():
            continue
        nearest = distance_transform_edt(~mask, return_distances=False, return_indices=True)
        filled = image[nearest[0], nearest[1], :3]
        h, w = mask.shape
        positions = [np.clip(row*(h-1), 0, h-1), np.clip(col*(w-1), 0, w-1)]
        for channel in range(3):
            rgb[:, channel] += weights[:, i] * map_coordinates(
                filled[:, :, channel].astype(np.float32), positions, order=1, mode="nearest")
    colors = np.column_stack((np.clip(rgb, 0, 255).astype(np.uint8),
                              np.full(len(rgb), 255, dtype=np.uint8)))
    mesh.visual.vertex_colors = colors


def reconstruct(front, right, top, output, resolution=192):
    if not 32 <= resolution <= 256:
        raise ValueError("Resolution must be between 32 and 256")
    from rembg import new_session
    os.environ.setdefault("OMP_NUM_THREADS", "4")
    session = new_session("u2net")
    images = [foreground(p, session) for p in (front, right, top)]
    f, r, t = [im[:, :, 3] >= 128 for im in images]
    z = f.shape[0] / f.shape[1]
    y = float(np.median([t.shape[0] / t.shape[1], z * r.shape[1] / r.shape[0]]))
    dims = np.array([1.0, y, z])
    dims /= dims.max()
    # One exterior sample on each side captures surfaces at the bounding box.
    axes = [np.linspace(-d/2-d/(resolution-1), d/2+d/(resolution-1),
                        resolution+2) for d in dims]
    u, v, w = [a/d + .5 for a, d in zip(axes, dims)]
    ux, wz = np.meshgrid(u, w, indexing="ij")
    vy, wz2 = np.meshgrid(v, w, indexing="ij")
    ux2, vy2 = np.meshgrid(u, v, indexing="ij")
    front_field = sample_distance(distance_map(f, dims[2], dims[0]), ux, 1-wz, f.shape)
    right_field = sample_distance(distance_map(r, dims[2], dims[1]), vy, 1-wz2, r.shape)
    top_field = sample_distance(distance_map(t, dims[1], dims[0]), ux2, 1-vy2, t.shape)
    field = np.minimum(np.minimum(front_field[:, None, :], right_field[None, :, :]),
                       top_field[:, :, None])
    # Light smoothing suppresses pixel stair steps while retaining most edges.
    field = gaussian_filter(field, sigma=0.55)
    if field.max() <= 0 or field.min() >= 0:
        raise ValueError("Views do not overlap; check alignment and orientation")
    spacing = [float(a[1]-a[0]) for a in axes]
    vertices, faces, _, _ = marching_cubes(field, 0, spacing=spacing)
    vertices += np.array([a[0] for a in axes])
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    mesh.fix_normals()
    project_colors(mesh, images, dims)
    output.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(output))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("front", "right", "top", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--resolution", type=int, default=192)
    args = p.parse_args()
    reconstruct(args.front, args.right, args.top, args.output, args.resolution)
