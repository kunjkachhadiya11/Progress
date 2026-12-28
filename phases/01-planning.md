# Phase 01 — Planning and feasibility

## Status

In progress. Scope and initial model recommendation documented. Local GPU inference and the first model-generated GLB remain unverified.

## Product scope

Target users are product visualization creators and developers prototyping 3D assets. The first release accepts a single JPEG or PNG object image and returns a downloadable GLB with a browser preview. Hidden surfaces are estimated. Output is unsuitable for dimensional measurement without independent validation.

Exclude multi-view reconstruction, CAD accuracy guarantees, billing and custom training from the pilot.

## Model decision

Use TripoSR as the provisional baseline because it supports single-image reconstruction and provides pretrained weights and mesh export tooling. The official repository describes MIT licensing for code and pretrained models. Review the exact pinned revision, dependencies and input asset terms before commercial release.

Sources

- [Official repository](https://github.com/VAST-AI-Research/TripoSR)
- [Checkpoint and model card](https://huggingface.co/stabilityai/TripoSR)
- [Technical report](https://arxiv.org/abs/2403.02151)

The repository reports approximately 6 GB VRAM for default single-image options. Actual usage depends on configuration and environment. This is a starting estimate, not a measured project result.

## Local environment findings

| Item | Observed |
|---|---|
| OS | Windows 11 |
| Python | 3.12.0 |
| Git | 2.39.1.windows.1 |
| GPU | NVIDIA GeForce GTX 1650 |
| GPU memory | 4096 MiB |
| PyTorch | 2.2.2+cpu |
| CUDA available to PyTorch | False |
| RAM | Not measured; system query unavailable |

The global Python environment also reported a NumPy 2 compatibility warning during PyTorch import. Use an isolated environment for model experiments. Local default GPU inference is not currently established. Consider a compatible GPU machine with at least 8 GB VRAM as an initial benchmark environment, subject to measurement.

## Feasibility experiment

1. Select 10–20 owned or appropriately licensed photos covering simple solid objects, thin structures and cluttered backgrounds. Record provenance.
2. Create an isolated model environment using the official installation instructions. Pin code, dependencies and checkpoint revision.
3. Run a single sample on a compatible machine and export a GLB.
4. Load the GLB in an independent viewer. Inspect geometry, color and orientation from multiple angles.
5. Run the evaluation set. Record input ID, model revision, hardware, inference settings, runtime, peak memory, success and visual notes.
6. Compare results against the pilot goals and document the go/no-go decision.

## Acceptance criteria

- [x] Define pilot users and scope.
- [x] Identify a provisional model and review upstream license statements.
- [x] Record available local hardware and Python findings.
- [ ] Verify pinned checkpoint and dependency licensing.
- [ ] Run actual model inference on compatible hardware.
- [ ] Produce and independently load one valid model-generated GLB.
- [ ] Record benchmark results and approve or revise the model choice.

## Benchmark record

| Input | Model revision | Hardware | Time | Peak memory | GLB valid | Notes |
|---|---|---|---|---|---|---|
| Pending | Pending | Pending | — | — | — | No inference run yet |

## Risks and decisions

- Local VRAM is below the upstream default estimate. Benchmark on a larger GPU before committing to deployment.
- CPU-only inference may be slow or unsupported by particular dependencies. Test separately if needed.
- Single-view ambiguity limits hidden geometry accuracy. Review outputs from multiple angles.
- Transparent and reflective objects may reconstruct poorly. Include them in evaluation and document limitations.

## Exit decision

Phase 1 remains open until a real model-generated GLB and measured baseline are recorded. Phase 2 can be planned in parallel.
