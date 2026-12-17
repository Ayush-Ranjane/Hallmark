# Hallmark Module 15.4 Part B storage integration

## Preflight

The baseline is `main` at `a860347`. The existing `.gitignore`, `certs/` and `tools/` changes are outside this checkpoint. A signed S3 list request succeeded in `ap-southeast-1`, and the configured HTTPS endpoint matched the previously verified Hallmark project. A read-only PostgreSQL query independently confirmed `hallmark-media` has `public=false`, no bucket-specific file-size override, and allows the required MIME types. A public URL for a known test object returned HTTP 400 with a bucket-not-found or access-denied response.

## Private credential setup on Windows

Open the intended Hallmark project in the Supabase dashboard. In Storage S3 configuration, copy the exact HTTPS endpoint and signing region. Use the project's generated **S3 Access Key ID** and **S3 Secret Access Key**. Leave the bucket name at `hallmark-media` and verify that the dashboard marks it private. Supabase's generated S3 credentials bypass storage RLS and have project-wide storage access, so keep them in the backend environment. [Supabase S3 authentication](https://supabase.com/docs/guides/storage/s3/authentication?language=credentials&queryGroups=language)

From the repository root, copy the placeholder template once and edit the private copy.

```powershell
$hallmarkPrivate = Join-Path $env:LOCALAPPDATA 'Hallmark'
New-Item -ItemType Directory -Force -Path $hallmarkPrivate | Out-Null
$hallmarkStorage = Join-Path $hallmarkPrivate 'storage.env'
if (!(Test-Path -LiteralPath $hallmarkStorage)) {
    Copy-Item -LiteralPath backend/storage.env.example -Destination $hallmarkStorage
}
notepad.exe $hallmarkStorage
```

Populate `OBJECT_STORAGE_ENDPOINT`, `OBJECT_STORAGE_REGION`, `OBJECT_STORAGE_ACCESS_KEY_ID` and `OBJECT_STORAGE_SECRET_ACCESS_KEY` in the private copy. Keep `STORAGE_BACKEND=supabase` and `OBJECT_STORAGE_BUCKET=hallmark-media`. Keep the PostgreSQL configuration in its existing separate file. The storage-only validation loaded the private file explicitly. For a future local API session, pass its settings as process environment variables. In Render, set the same six names in the backend service environment, with `OBJECT_STORAGE_REGION=ap-southeast-1`. Local development defaults to `STORAGE_BACKEND=local` and `LOCAL_STORAGE_DIR`.

## Storage behavior

The API uses `StorageBackend` for both adapters. Existing PostgreSQL text fields store relative keys.

| Workflow | Storage handling |
| --- | --- |
| Single and batch originals | Save the validated JPEG or PNG bytes to `inspections/original_images/<inspection-id>.<extension>`. Existing limits remain 10 MiB per image, 20 images and 50 MiB per batch, and 20 million decoded pixels under default settings. |
| Grad-CAM | Retrieve the retained original through storage. Non-seekable cloud reads spool in temporary storage with a 1 MiB in-memory threshold and automatic cleanup. Keep the existing heatmap PNG format, reuse a matching cached key and version, and assign new writes a UUID suffix within `heatmaps/gradcam/<inspection-id>/`. |
| Reports | Store CSV and PDF output under `reports/csv/` or `reports/pdf/` with the respective content type. Existing report metadata and renderer behavior are retained. |
| Downloads | Synchronous API handlers proxy bytes in 64 KiB chunks. The existing request-scoped dependencies close the response body, and endpoints retain their MIME types, filenames and content dispositions. |
| Readiness | Local storage performs its temporary-file probe. Cloud storage lists up to one object under the originals prefix. The cloud probe verifies connectivity and list access. Write and delete permissions are tested separately. |

Botocore `1.44.3` supplies synchronous S3 operations without a managed multipart transfer layer. Production includes the pinned SDK and its four dependencies through `backend/requirements-storage.txt`. A local cloud test can install just that file with the existing Python environment. A single client per API lifespan uses path-style addressing, SigV4, verified TLS, required-only optional checksum handling, a three-second connect timeout, a ten-second read timeout, and one SDK attempt per operation. The pre-sign hook restricts signing to the configured project endpoint and bucket path. The adapter validates relative object keys and permitted prefixes and sanitizes provider errors. [Supabase S3 compatibility](https://supabase.com/docs/guides/storage/s3/compatibility) · [Botocore configuration](https://docs.aws.amazon.com/botocore/latest/reference/config.html)

Services store files before they commit the database reference. The cloud adapter checks for an existing key and makes a conditional PUT. Live validation confirmed the provider rejects a second conditional PUT. The existing compensating delete runs for a confirmed database failure after successful storage, using a key allocated by that request. An uncertain upload receives no automatic replay or deletion, and an uncertain database commit retains the object. Process interruption or an ambiguous network outcome can leave an unreferenced object. Investigate by exact key before manual cleanup.

## Validation and rollback

| Check | Observed result |
| --- | --- |
| Local storage | Four byte round trips, existence and missing paths, readiness, and temporary directory cleanup passed. |
| Cloud storage | JPEG 635 bytes, PNG 88 bytes, PDF 1,378 bytes and CSV 23 bytes. SHA-256 matched for each download, and HEAD confirmed length and MIME type. A fresh client retrieved all four files. |
| Privacy and overwrite protection | Bucket privacy confirmed in PostgreSQL and by anonymous HTTP 400 for a known object. Both the application duplicate guard and an independent conditional PUT were verified. |
| Failure handling | Invalid endpoints and unsafe keys rejected. A stubbed SDK failure became a sanitized storage error. Mocked report upload failure skipped the database insert, confirmed rollback deleted its file, and an ambiguous commit retained it. |
| Cleanup | Deleted the four round-trip objects and the separate conditional-write object by exact key. Verified each key was absent. No synthetic database records were inserted. |
| Deferred | Full inference, real Grad-CAM, inspection report generation, full API readiness, hosted connectivity and Render memory benchmarking. PyTorch was not imported. |

Switch back to `STORAGE_BACKEND=local` with the original local database and storage directory for a local rollback. Keep the cloud bucket and database references intact. Cloud-only media needs an approved copy procedure before it can be served from local storage. Check actual project storage quotas before hosted use, and keep the backend private until API access control is implemented.
