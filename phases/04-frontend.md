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
