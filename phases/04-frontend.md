# Phase 04 — Frontend and viewer

## Status

A responsive local browser interface is implemented in `frontend/`. It submits images to the Phase 3 API, polls job status, displays completed GLB files with Three.js and provides a download link.

## Run

Install the backend dependencies and start the API as described in [Phase 3](03-backend.md).

Open http://127.0.0.1:8000/ui/ in your browser.

The viewer imports pinned Three.js modules from jsDelivr and requires internet access. Model generation requires a configured TripoSR environment and checkpoint.

## Acceptance checks

- [x] Implement image selection and preview.
- [x] Implement submission, progress and error states.
- [x] Implement orbit, zoom, reset and download.
- [ ] Verify the interface in a browser with a running backend.
- [ ] Complete an actual generation and inspect the GLB.

## Limitations

The interface is intended for local use. Browser rendering and end-to-end generation have not yet been verified. Bundle dependencies locally before an offline deployment.

## Three-view shape reconstruction

Choose **Three views · shape focused** in the UI. Upload front, right and top images of the same rigid object. Use orthographic renders or distant, straight-on photographs with consistent orientation. The front view has X to the right and Z up, the right view has Y to the right and Z up, and the top view has X right and Y up. Keep the object centered and fully visible against a plain background.

The optional visual hull intersects segmented silhouettes and estimates colors from the supplied views. It approximates the outer volume and cannot recover concavities or unseen surface details. Perspective, inconsistent scale, shadows and segmentation errors can distort the result. For exact geometry or dot placement, use a CAD model or calibrated multi-view photogrammetry.

This mode uses NumPy, scikit-image, trimesh, Pillow, rembg and its inference runtime in the TripoSR environment. The first segmentation may download the rembg model. Single-image mode remains available.

### Detail settings

Three-view mode now samples continuous silhouette distance fields, applies light smoothing and blends projected vertex colors across visible views. Transparent inputs retain their existing alpha mask.

Choose Preview (96), Balanced (192) or Detailed (256) for the mesh grid. Higher detail increases memory and runtime and cannot recover missing surface information. Color is stored as vertex colors, and unseen sides use an approximation.

Use matching orthographic views for best results. This is a visual hull, so concavities and exact dice markings remain limitations. Synthetic mesh export and existing unit tests passed. Real multi-view quality still needs evaluation with correctly aligned photographs.

## Local object analysis

Install and start [Ollama](https://ollama.com/download/windows), then run `ollama pull moondream`. In the website select a source image and click **Analyze object · local AI**. Review the editable JSON description before generation.

Analysis runs through Ollama on localhost. Descriptions are saved in the job folder as notes. TripoSR does not consume text prompts, so these notes do not change its geometry. Dice Generator remains a separate explicit choice.
