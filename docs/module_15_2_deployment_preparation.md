# Hallmark Module 15.2 deployment preparation

This checkpoint prepares the repository for the approved ₹0 portfolio demo architecture. Vercel Hobby hosts React, Render Free runs FastAPI with the original PyTorch CPU model, and Supabase provides PostgreSQL and persistent inspection files. GitHub Actions is reserved for a later checkpoint. See the local Module 15 handoff and the repository README for the existing architecture, development setup, and migrations.

## Render settings

| Setting | Value |
| --- | --- |
| Service | Web Service, Free |
| Runtime | Native Python |
| Python | CPython 3.13.7 via repository-root `.python-version` |
| Root directory | Leave blank to use the repository root |
| Build command | `python -m pip install -r backend/requirements-production.txt` |
| Start command | `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port "$PORT" --workers 1` |
| Health check path | `/health` |

Render supports the explicit Python pin and documents Debian 12 for its native runtime. The official PyTorch indexes list `torch 2.14.1+cpu` and `torchvision 0.29.1+cpu` with `cp313-cp313-manylinux_2_28_x86_64` wheels. The requirements use direct URLs to those CPU wheels and let pip use PyPI for named dependencies. The file pins the API, multipart uploads, image processing, database access, migrations, reports, and known runtime dependencies. A clean Linux install and dependency metadata check are pending, including confirmation that pip resolves only CPU runtime packages. The Windows development requirements remain available for local setup. [Render Python versions](https://render.com/docs/python-version) · [Render native runtimes](https://render.com/docs/native-runtimes) · [Torch CPU index](https://download.pytorch.org/whl/cpu/torch/) · [Torchvision CPU index](https://download.pytorch.org/whl/cpu/torchvision/)

`GET /health` is a readiness probe. It returns HTTP 200 when the startup predictor loaded, the database is reachable with the migrated schema and registered model, and the configured storage probe succeeds. An unavailable dependency produces HTTP 503. A listening process alone establishes liveness. Grad-CAM loads its eager weights lazily, so a passing readiness probe still requires a separate successful explanation test. On Render, a persistent readiness failure affects both deployment and restarts. [Render health checks](https://render.com/docs/health-checks)

## Environment and Vercel settings

| Variable | Intended use |
| --- | --- |
| `APP_ENV` | `production` on Render |
| `DATABASE_URL` | Runtime role SQLAlchemy URL using `postgresql+psycopg`, the provider's TLS settings, and percent-encoded credentials |
| `MIGRATION_DATABASE_URL` | Privileged migration and model registration job only |
| `CORS_ORIGINS` | JSON array containing the approved HTTPS frontend origin. Localhost remains the development default |
| `ARTIFACT_DIR` | Repository-relative path or absolute directory with the manifest, configuration, and weights. Defaults to `artifacts` |
| `STORAGE_BACKEND`, `LOCAL_STORAGE_DIR` | Current adapter is `local` and defaults to the repository's `storage` directory. Suitable for controlled smoke tests |
| `OBJECT_STORAGE_BUCKET`, `MLFLOW_TRACKING_URI` | Existing optional settings. The bucket setting alone does not activate remote storage |
| `INFERENCE_CONCURRENCY`, `INFERENCE_BATCH_SIZE` | Start at existing defaults `1` and `4` |
| `MAX_IMAGE_BYTES`, `MAX_BATCH_IMAGES`, `MAX_BATCH_BYTES`, `MAX_IMAGE_PIXELS`, `MAX_REPORT_ROWS`, `LOG_LEVEL` | Existing optional operational limits |
| `PORT` | Render supplies it |
| `VITE_API_BASE_URL` | Public HTTPS backend origin at Vercel build time |

The API currently has no authentication or authorization layer or associated secret variable. Agree on and implement access control before exposing inspection, history, media, report, review, or inference endpoints to a shared audience. The CORS allowlist governs browser requests. Keep database and future storage credentials in the server-side environment.

| Vercel setting | Value |
| --- | --- |
| Plan and framework | Hobby, Vite |
| Root directory | `frontend` |
| Include source files outside the Root Directory | Enabled for the import of `artifacts/config.json` |
| Install command | `npm ci` |
| Build command | `npm run build` |
| Output directory | `dist` |
| Required public variable | `VITE_API_BASE_URL` |

`frontend/vercel.json` adds the BrowserRouter fallback for direct links, including inspection details. Verify asset serving alongside direct navigation and refresh. Dashboard, Analytics and Reports remain outside the frontend route graph. [Vercel outside-root sources](https://vercel.com/docs/monorepos/monorepo-faq) · [Vercel SPA routing](https://vercel.com/kb/guide/why-is-my-deployed-project-giving-404)

## Model delivery and memory

The repository contains the configuration and manifest. The original `steel_defect_resnet18.pt` (45,176,631 bytes) and `steel_defect_resnet18.pth` (45,047,651 bytes) are present locally and ignored by Git. There is no tracked LFS configuration or automated weight delivery. A clean clone cannot provide inference or Grad-CAM. After explicit approval, a versioned GitHub Release is a zero-cost delivery option. Confirm distribution permissions and repository visibility first. For a private release, use an authorized build-time credential. Provision both weights into `ARTIFACT_DIR` at build time, validate SHA-256 against the committed manifest before startup, and fail the build on any missing or mismatched asset. Record the release tag and exact checksums for rollback. The current build command covers dependency installation. Artifact delivery must be finalized before cloud execution. [GitHub large files and releases](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)

The app loads one TorchScript predictor at startup per process, shares it across requests, and loads and caches one eager model on the first uncached Grad-CAM request. Version `1.0.0`, the threshold `0.16132855415344238`, FP32 input `[N, 3, 128, 800]`, preprocessing and Grad-CAM gradients remain in the existing code paths.

A prediction semaphore limits concurrent single and batch prediction work and a separate explanation lock serializes access to the eager model and its hooks. Prediction and explanation can overlap, and uploads may be buffered outside the model slots. In Modules 15.5 and 15.6, measure Linux process and service peak memory for cold start, representative batches, first and cached Grad-CAM, concurrent predictions and explanations, and upload bursts. Start validation with one active model operation at a time. If overlap or queued uploads exceed the budget, coordinate admission across paths and bound upload work before permitting concurrent access. Confirm that busy responses and hook cleanup behave correctly.

Render Free offers 512 MB RAM and ephemeral local storage. The prior Windows working-set peaks of 450.6 MiB at predictor startup and 427.4 MiB for a 20-image batch are separate measurements from that environment. Budget for ASGI, database connections, image buffers, and the lazy eager model, and confirm Linux memory against the actual service limit. [Render compute plans](https://render.com/docs/compute-plans) · [Render Free limits](https://render.com/docs/free)

## Pending integration and rollback

In the next approved checkpoint, verify Supabase PostgreSQL connectivity from the intended environment, including TLS, network reachability and the chosen direct or pooled connection mode. Plan the migration through the existing Alembic setup, runtime grants and model registration before expecting readiness. Supabase Storage integration is also pending. Implement persistent original images, heatmaps and reports with the existing storage interface, and verify reads and writes across restart. The current local storage implementation loses hosted files when Render replaces the instance.

Record the last-known-good backend and frontend revisions, model manifest and delivery reference, environment settings, compatible schema revision, and storage configuration. Roll back application revisions and their matching configuration together. Plan and verify database backups and object restore before migration. Preserve stored inspection records and media during rollback and check readiness and the inspection, review and Grad-CAM workflows after restoration.

## Checkpoint validation

| Check | Result |
| --- | --- |
| Git baseline | `main` at `b5d18fc`. Existing `.gitignore` edits and untracked `tools/onnx/` were kept intact |
| Static application and configuration | Parsed 50 backend and migration Python files without imports. Verified the 36 requirements parse, CPU wheel tags match the target, Vercel rewrite JSON parses, and Vite uses the default `dist` path |
| Artifact metadata | Both local weights accounted for by size and Git ignore status. Working and committed `config.json` match the existing manifest SHA-256 |
| Vite production build | Passed with installed dependencies and approximately 790 MiB of free physical memory measured before testing. First attempt hit a sandbox esbuild spawn restriction. Retry wrote a fresh ignored scratch output with `index.html`, all 20 sample JPEGs and inspection chunks |
| Runtime tests | Deferred Linux pip resolution and import, model startup and readiness, Grad-CAM, inference and memory tests, hosted routing, and database and storage integration |

Repository preparation is a conditional go. Before public deployment, resolve model delivery, API access control and persistent storage, validate the native Linux dependency install and readiness, check Vercel deep links and assets, and demonstrate single and batch prediction, review, history, report export and Grad-CAM within the Render memory budget.
