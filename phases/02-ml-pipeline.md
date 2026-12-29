# Phase 02 — ML pipeline

## Status

Local pipeline wrapper and basic tests implemented. Actual TripoSR inference remains untested pending a compatible model environment and checkpoint.

## Files

- `ml/pipeline.py` normalizes input, invokes an independently installed TripoSR checkout, checks the GLB container and records elapsed time.
- `tests/test_pipeline.py` checks normalization and basic container validation.

Background removal and mesh extraction are delegated to TripoSR. The container check is preliminary and does not validate all glTF geometry or materials.

## Local tests

Install Pillow in your project environment, then run from the repository root.

```powershell
python -m unittest discover -s tests -v
```

## Model run

Prepare a pinned TripoSR checkout, its compatible Python environment and a local checkpoint directory containing `config.yaml` and `model.ckpt`. Follow the [official installation instructions](https://github.com/VAST-AI-Research/TripoSR). The project does not install these automatically.

Replace the example paths with your actual paths.

```powershell
python -m ml.pipeline .\sample.png --triposr-dir C:\models\TripoSR --python C:\models\TripoSR\.venv\Scripts\python.exe --checkpoint C:\models\triposr-weights --device cuda:0 --output .\runs\sample-001
```

Use `--device cpu` for a CPU experiment if supported by the installed dependencies. The upstream runner may fall back to CPU when CUDA is unavailable. Check its logs to confirm the actual device.

The output directory must be new. Expected files include `normalized.png`, `result/0/mesh.glb` and `run.json`. The JSON records requested device and total elapsed time, including model startup.

## Exit criteria

- [x] Implement local wrapper and preliminary validation.
- [x] Run unit tests.
- [ ] Run real inference with pinned checkpoint.
- [ ] Independently validate and visually inspect generated GLB.
- [ ] Record hardware, actual device, peak memory and benchmark results.

## Single-image mesh refinement

The TripoSR pipeline attempts conservative post-processing after export. It removes very small disconnected components and applies four Taubin smoothing iterations. Vertex colors are retained where supported by the mesh loader. If refinement fails, the original validated GLB is retained and the run report records the skip.

This can reduce noise. It cannot reconstruct unseen details and may remove very small legitimate pieces or soften sharp features. Use a sharp original photo with a plain background. For important geometry, compare the result with the original mesh and use calibrated multi-view capture.
