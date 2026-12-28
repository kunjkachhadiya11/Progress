# Image-to-3D Platform — Engineering Specification

Version 1.0 | Status: Proposed | Audience: Engineering, ML, product and operations

## 1. Executive summary

Build a production-oriented service that converts a single object photograph into an approximate, downloadable 3D asset. Users upload an image, submit a generation job, monitor progress, inspect the result in a browser and download a GLB file.

Single-view reconstruction is underdetermined. Hidden surfaces are inferred and outputs are unsuitable for dimensional measurement without independent validation. The initial release targets visual prototyping and product visualization.

## 2. Goals and scope

### Goals
- Deliver a reliable asynchronous image-to-mesh pipeline.
- Produce valid, browser-loadable GLB assets with appearance data where supported.
- Make job status, failure reasons and downloads accessible to users.
- Measure quality, latency, cost and reliability across representative objects.

### Initial release
- JPEG and PNG input, one isolated object per image.
- Background removal and normalization.
- Pretrained model inference, mesh extraction and export.
- Interactive viewer, download and configurable retention.
- Operator metrics, reproducible deployments and automated tests.

### Exclusions
- CAD-grade accuracy, manufacturing certification and guaranteed watertight meshes.
- Multi-view capture, scene reconstruction and custom model training.
- Billing and public asset marketplaces.

## 3. Users and workflow

A creator uploads a product photo, previews the image and submits a job. The interface displays queued, processing, completed or failed status. On completion, the creator rotates and zooms the model and downloads the GLB. An operator can inspect aggregate job health and diagnose failures using job identifiers.

## 4. Architecture

```text
Browser (React + Three.js)
        |
        v
API (FastAPI) ---- PostgreSQL (jobs and ownership)
        |                    |
        v                    |
Durable queue <--------------+
        |
        v
GPU worker -> preprocessing -> reconstruction -> mesh validation
        |
        v
Object storage (inputs and GLB outputs)
```

Use a durable queue with acknowledgments and retry handling. Store job state in PostgreSQL as the source of truth. Use object storage for large files. For local development, filesystem storage and a single worker may replace managed services through adapters.

## 5. Technology choices

| Layer | Proposed implementation | Notes |
|---|---|---|
| UI | React, TypeScript, Three.js | GLB viewer with loading and error states |
| API | Python, FastAPI | Typed request and response schemas |
| Worker | Python, PyTorch | One or bounded concurrent jobs per GPU |
| Reconstruction | TripoSR candidate | Benchmark alternatives and verify licenses before adoption |
| Preprocessing | Pillow, optional background removal | Pin versions and evaluate segmentation quality |
| Mesh | Trimesh | Validate geometry and export GLB |
| Persistence | PostgreSQL | Migrations and transactional job state |
| Queue | Redis-backed durable task system or managed queue | Verify delivery and recovery semantics |
| Assets | S3-compatible storage | Private objects and expiring download links |
| Delivery | Containers, CI/CD | Separate API and GPU worker images |

All versions and model checkpoints must be pinned after compatibility testing. Model selection is provisional until benchmarks and license review are complete.

## 6. Functional requirements

| ID | Requirement | Acceptance criterion |
|---|---|---|
| FR-01 | Upload image | Supported image decodes within configured size limits |
| FR-02 | Submit generation | API returns a unique job ID and queued state |
| FR-03 | Track status | Owner can retrieve current state and failure information |
| FR-04 | Generate asset | Successful job produces a valid GLB |
| FR-05 | Preview | Viewer loads output and supports orbit and zoom |
| FR-06 | Download | Owner can retrieve the generated file before expiry |
| FR-07 | Recover | Transient failures retry within configured limits |
| FR-08 | Retention | Expired assets are deleted according to policy |

## 7. Nonfunctional targets

These are initial engineering targets and require validation on the selected hardware.

- API status requests p95 under 300 ms excluding asset transfer.
- Job acceptance p95 under 1 second after upload completes.
- Measure generation latency separately from queue wait.
- Target 99.5% monthly API availability for the pilot.
- Bound worker concurrency and memory usage.
- Provide accessible controls, keyboard navigation and clear error states.

## 8. Input processing

1. Enforce upload byte limits and decoded pixel limits.
2. Decode using a maintained image library and reject malformed inputs.
3. Normalize orientation and color mode.
4. Remove the background if required.
5. Crop around the foreground and pad to the model's expected aspect ratio.
6. Resize and normalize according to the checkpoint's documented preprocessing.
7. Reject empty masks and return a user-readable failure reason.

Initial configurable limits may be 10 MB and 20 megapixels. Validate actual decoded content and never rely solely on the filename extension.

## 9. ML pipeline

### 9.1 Inference
Load pinned weights once per worker. Record model version, preprocessing version and inference parameters with each job. Use inference mode and supported precision settings after quality testing. Bound execution time and release job-specific tensors after completion.

### 9.2 Geometry extraction
Extract a surface using the model-supported representation and configurable resolution. Check for empty geometry, nonfinite coordinates and invalid face indices. Apply conservative cleanup. Avoid aggressive simplification that destroys thin structures.

### 9.3 Appearance and export
Preserve vertex colors or textures supported by the model. Export GLB with consistent coordinate conventions and scale normalization. Validate the exported file with an independent loader. Record whether the output is watertight without promising that property.

### 9.4 Model lifecycle
Store checkpoint provenance, license, checksum and evaluation results. Review model and training-data terms for commercial use. Promote a new version only after regression testing. Retain the previous version for rollback.

## 10. Job lifecycle

```text
queued -> processing -> completed
                    -> failed
queued / processing -> cancelled (if supported)
```

Use atomic state transitions, attempt counts and worker leases or heartbeats. Ensure duplicate delivery cannot publish conflicting results. Retry transient infrastructure failures with bounded exponential backoff. Treat invalid inputs as terminal. Reconcile abandoned jobs after worker loss.

## 11. API contract

### POST /v1/jobs
Multipart upload with an image and optional approved generation preset. Require authentication for the hosted service. Support an idempotency key scoped to the owner.

Response 202:

```json
{
  "job_id": "01example",
  "status": "queued",
  "status_url": "/v1/jobs/01example"
}
```

### GET /v1/jobs/{job_id}

```json
{
  "job_id": "01example",
  "status": "completed",
  "created_at": "2026-01-01T12:00:00Z",
  "model_version": "prototype-v1",
  "download_url": "/v1/jobs/01example/asset"
}
```

### GET /v1/jobs/{job_id}/asset
Authorize access and stream the GLB or issue a short-lived signed URL.

### GET /health/live
Report process liveness.

### GET /health/ready
Report readiness of required dependencies. Worker readiness should include model loading status.

### Errors
Return structured errors with a stable code, human-readable message and request ID. Use appropriate HTTP status codes for invalid input, unauthorized access, missing resources and overload. Do not expose stack traces.

## 12. Data model

### jobs
- id, owner_id, status, created_at, updated_at
- input_object_key, output_object_key
- model_version, preset, attempt_count
- started_at, completed_at, error_code
- retention_expires_at

### job_events
- id, job_id, event_type, timestamp
- sanitized metadata for operational diagnosis

Store identifiers and object keys in the database. Avoid embedding image bytes in relational records. Apply migrations through a controlled deployment step.

## 13. Repository layout

```text
image-to-3d/
  backend/
    app/
      api/
      domain/
      services/
      storage/
      workers/
    migrations/
    tests/
    pyproject.toml
  frontend/
    src/
      components/
      pages/
      api/
    tests/
    package.json
  ml/
    adapters/
    evaluation/
    configs/
  infrastructure/
    containers/
    deployment/
  docs/
    architecture.md
    operations.md
    model-card.md
  scripts/
  README.md
```

Keep the model adapter independent of HTTP and storage implementation. Use typed interfaces for inference, asset storage and job persistence.

## 14. Frontend design

- Upload area with supported formats, limits and image preview.
- Generate action disabled until input is valid.
- Status view with queue and processing states.
- Viewer with orbit, zoom, reset camera and loading fallback.
- Download action available after completion.
- Clear errors and a retry option where appropriate.
- Dispose of Three.js geometries, materials and renderer resources when leaving the viewer.

## 15. Privacy and access control

Use authenticated ownership checks for hosted jobs and downloads. Keep storage private and use short-lived links. Collect only necessary metadata. Publish retention and deletion policies, and avoid logging image contents or signed URLs. Configure upload quotas, request limits and bounded queue capacity. Store credentials in the deployment secret manager.

## 16. Evaluation

Build a licensed, representative evaluation set spanning furniture, toys, footwear and household objects. Include varied lighting, backgrounds and object complexity. Keep evaluation objects separate from any training or fine-tuning data.

| Metric | Purpose |
|---|---|
| Chamfer distance | Surface similarity against aligned reference geometry |
| Surface F-score | Precision and recall within a stated distance threshold |
| Silhouette IoU | Agreement across rendered views |
| Human rating | Visual plausibility and usefulness |
| Runtime p50 / p95 | Generation latency |
| Peak GPU memory | Capacity planning |
| Success rate | Fraction of jobs producing valid assets |

Specify alignment, normalization, sampling and thresholds in evaluation reports. Report results by object category and document failure cases. Reference geometry is required for geometric accuracy metrics.

## 17. Testing strategy

### Unit
Test validation, preprocessing, state transitions, mesh checks and export handling.

### Integration
Exercise API, database, queue and storage using a deterministic test adapter. Verify ownership, idempotency, retries and cleanup.

### Model
Run a small pinned set of licensed images against actual checkpoints. Validate GLB loading and compare quality metrics against baselines.

### End-to-end
Upload an image, submit a job, wait for completion, inspect the viewer and download the asset.

### Resilience
Test worker termination, queue redelivery, storage failure, timeout, malformed images and GPU memory exhaustion. Verify terminal states and bounded recovery.

## 18. Observability

Emit structured logs with request and job IDs. Track queue depth, queue age, job duration, failure rate, GPU utilization, peak memory and storage consumption. Separate inference time from upload and export time. Alert on sustained failure rates, stuck jobs and queue backlog. Define dashboards and runbooks before public release.

## 19. Deployment

Build separate API and GPU worker container images. Use a GPU-compatible runtime and pinned driver and framework compatibility matrix. Deploy a database, queue and private object storage. Run migrations before application rollout. Use readiness checks and gradual rollout for model changes.

Local development may use containerized dependencies and a stub inference adapter. Real inference requires a compatible model environment and checkpoint. Document platform-specific installation steps after verification.

## 20. Capacity and cost

Benchmark each GPU type with representative inputs. Estimate throughput from measured service time and safe concurrency. Include idle GPU time, storage, egress and retries in cost per successful generation. Set quotas and queue limits before enabling autoscaling.

## 21. Operations

Maintain runbooks for stuck jobs, worker crashes, dependency outages and rollback. Periodically verify database backups and restoration. Run retention cleanup and monitor deletion failures. Roll back to the last validated model version when quality or reliability regresses.

## 22. Delivery milestones

| Phase | Deliverable | Exit criterion |
|---|---|---|
| 1 | Model feasibility | One valid GLB from a licensed sample image |
| 2 | Pipeline | Repeatable preprocessing, inference and export |
| 3 | Service | Durable jobs, status API and storage |
| 4 | Interface | Upload, viewer and download flow |
| 5 | Quality | Evaluation report and regression tests |
| 6 | Pilot | Observability, runbooks and deployment validation |

A preliminary eight-week schedule is reasonable for planning, subject to team size and GPU access. Reestimate after the feasibility milestone.

## 23. Release checklist

- [ ] Model and asset licenses reviewed.
- [ ] Checkpoints and dependencies pinned.
- [ ] API and end-to-end tests pass.
- [ ] GLB outputs validated across the evaluation set.
- [ ] Ownership and retention behavior verified.
- [ ] Load and recovery tests completed.
- [ ] Metrics, alerts and runbooks available.
- [ ] Rollback tested.
- [ ] Known limitations documented.

## 24. Future roadmap

Evaluate multi-view input, improved texture synthesis, additional export formats and domain-specific fine-tuning. Add features only after measuring their impact on quality, latency and cost. STL export requires separate geometry validation and does not preserve appearance.

## 25. Risks and decisions

| Risk | Mitigation |
|---|---|
| Hallucinated hidden geometry | Label outputs as approximate and evaluate across views |
| Poor segmentation | Offer preview and reject unusable masks |
| GPU cost | Benchmark, bound concurrency and monitor cost per job |
| License restrictions | Review checkpoint and asset terms before release |
| Model regression | Maintain a fixed evaluation set and rollback path |
| Dependency incompatibility | Pin environments and test reproducible builds |

## 26. Definition of done

A user can upload a supported image, receive a job ID, observe its state, inspect a valid generated GLB and download it. Failures are understandable and recoverable where appropriate. The deployed system has documented setup, evaluated model quality, operational monitoring and verified asset retention.
