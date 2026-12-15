# Hallmark

Hallmark is a steel-surface inspection platform. It classifies JPEG and PNG
images with a frozen ResNet18 model, stores the original images locally, and
saves inspection results in PostgreSQL. The web workspace supports single and
batch inspection, searchable history, Grad-CAM, and human review. Analytics
and PDF or CSV exports are available through the backend API.

## Frontend development

Use Node.js 22.12 or newer on the 22.x release line. The frontend was verified
with Node.js 22.19.0 and npm 10.9.3. From the repository root, install the
locked dependencies and start Vite:

```powershell
node --version
npm.cmd --version
npm.cmd --prefix .\frontend ci
npm.cmd --prefix .\frontend run dev
```

Open [http://localhost:5173](http://localhost:5173). To check the production
build, run `npm.cmd --prefix .\frontend run build`.

Run the backend in a second terminal to use the workspace. Choose **Workspace**
from the public site to open **Single inspection**. Use **Batch inspection**
to classify several images or **Inspection history** to find and review saved
predictions. Date filters use UTC and include the selected end date.

The [Module 14 development report](docs/module_reports/module_14_frontend_development.pdf)
describes the workspace, API integration, and verification results.

The frontend defaults to `http://127.0.0.1:8000`. For a different API URL,
copy [`frontend/.env.example`](frontend/.env.example) to `frontend/.env`,
set `VITE_API_BASE_URL`, and restart Vite.

## Windows setup

The backend was verified with 64-bit CPython 3.13.7, PostgreSQL 18, and CPU
builds of PyTorch and torchvision. Install 64-bit Python 3.13 and PostgreSQL
18 if needed. The PostgreSQL Windows installer includes an option for pgAdmin.
[Python for Windows](https://www.python.org/downloads/windows/) ·
[PostgreSQL for Windows](https://www.postgresql.org/download/windows/)

### Python environment and model files

Run these commands from the repository root. For a fresh Windows clone, use
`git clone -c core.autocrlf=false https://github.com/Ayush-Ranjane/Hallmark.git`
to preserve the exact bytes of the manifest-checked export files.

```powershell
py -3.13 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install --index-url https://download.pytorch.org/whl/cpu --no-deps 'torch==2.14.1+cpu' 'torchvision==0.29.1+cpu'
& $python -m pip install --index-url https://pypi.org/simple -r .\backend\requirements.txt
& $python -m pip check
```

The first install selects the CPU wheels. The second resolves their pinned
dependencies and the rest of the backend environment. In VS Code, use
**Python: Select Interpreter** to choose `.venv\Scripts\python.exe`.

Place the trusted Module 11 export weights `steel_defect_resnet18.pt` and
`steel_defect_resnet18.pth` in `artifacts/`. The backend verifies
`config.json` and the TorchScript `.pt` file against `manifest.json` before
loading the model. Keep the files byte-for-byte as exported. The `.pth`
checkpoint is available for eager-model verification.

### PostgreSQL and configuration

Use pgAdmin or `psql` to create the local `steel_ai` database and two login
roles. `steel_migrator` owns the database and applies migrations. `steel_user`
is the runtime login. If these already exist, reuse them. For a new database,
connect as `postgres` in `psql` and run:

```powershell
$psql = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'
& $psql -X -h 127.0.0.1 -p 5432 -U postgres -d postgres -W
```

```sql
CREATE ROLE steel_migrator LOGIN;
\password steel_migrator
CREATE ROLE steel_user LOGIN;
\password steel_user
CREATE DATABASE steel_ai OWNER steel_migrator;
REVOKE ALL ON DATABASE steel_ai FROM PUBLIC;
GRANT CONNECT ON DATABASE steel_ai TO steel_user;
\connect steel_ai
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO steel_user;
\quit
```

Create `.env` from [`.env.example`](.env.example) if it does not exist.
Set both URLs using their respective passwords. Percent-encode reserved
characters in URL credentials, such as `@` as `%40`.

```dotenv
DATABASE_URL=postgresql+psycopg://steel_user:RUNTIME_PASSWORD@127.0.0.1:5432/steel_ai
MIGRATION_DATABASE_URL=postgresql+psycopg://steel_migrator:MIGRATION_PASSWORD@127.0.0.1:5432/steel_ai
```

Apply the migrations, grant runtime access, and register the verified model.
Run from the repository root and continue after each command succeeds.

```powershell
$python = '.\.venv\Scripts\python.exe'
$psql = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'
& $python -m alembic -c .\backend\alembic.ini upgrade head
& $psql -X -h 127.0.0.1 -p 5432 -U steel_migrator -d steel_ai -W -v ON_ERROR_STOP=1 -f .\backend\alembic\runtime_grants.sql
& $python -m alembic -c .\backend\alembic.ini current
Push-Location backend
try {
    & ..\.venv\Scripts\python.exe -m app.db.register_model
} finally {
    Pop-Location
}
```

`current` should show `0001 (head)`. Registering the same verified export
again reuses its database record.

## Run and verify the API

```powershell
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

Open [Swagger UI](http://127.0.0.1:8000/docs) or use these examples in a
second PowerShell terminal. Replace the image paths with local samples.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/health'
Invoke-RestMethod 'http://127.0.0.1:8000/model/info'
curl.exe -F 'file=@C:\path\sample.png' http://127.0.0.1:8000/predict
curl.exe -F 'files=@C:\path\first.png' -F 'files=@C:\path\second.jpg' http://127.0.0.1:8000/predict/batch
Invoke-RestMethod 'http://127.0.0.1:8000/inspections?page=1&page_size=25&sort=newest'
Invoke-RestMethod 'http://127.0.0.1:8000/dashboard/summary?recent_limit=5'
Invoke-RestMethod 'http://127.0.0.1:8000/analytics/trends?model_version=1.0.0'
Invoke-RestMethod 'http://127.0.0.1:8000/analytics/distribution?model_version=1.0.0'
Invoke-RestMethod 'http://127.0.0.1:8000/analytics/latency?model_version=1.0.0'
```

Use the `inspection_id` from a saved prediction to open its details and original
image. The details response includes original dimensions, review state, and
whether the retained files are available.

```powershell
$inspectionId = 'PASTE_SAVED_INSPECTION_UUID'
Invoke-RestMethod "http://127.0.0.1:8000/inspections/$inspectionId"
Start-Process "http://127.0.0.1:8000/inspections/$inspectionId/image"
```

To append a human review to that inspection:

```powershell
$review = @{ status = 'confirmed_defective'; notes = 'Visible scratch confirmed' } | ConvertTo-Json
Invoke-RestMethod "http://127.0.0.1:8000/inspections/$inspectionId/feedback" -Method Post -ContentType 'application/json' -Body $review
```

Supported review statuses are `confirmed_defective`, `confirmed_non_defective`,
and `uncertain`. The latest review appears on the inspection details, and the
original AI prediction stays unchanged.

Generate a Grad-CAM heatmap for the saved prediction and open its cached PNG:

```powershell
$explanation = Invoke-RestMethod "http://127.0.0.1:8000/inspections/$inspectionId/explain" -Method Post
Start-Process "http://127.0.0.1:8000$($explanation.image_url)"
```

Grad-CAM requires the verified `.pth` checkpoint. Generation targets the
defect logit for a defective prediction and its negation for a non-defective
prediction. Brighter pixels mark regions that supported the selected class.
The grayscale heatmap is aligned to the original dimensions and does not
delineate defect boundaries. Use the single-worker command above for local
development. The explanation concurrency limit is per worker.

`/health` returns `ready` when the loaded model, migrated database, and
storage are available. A successful prediction returns a saved inspection ID.
Batch results follow input order. Each result's `inference_time_ms` is the
predictor time for its mini-batch divided by the number of images in that
group. History supports filename or UUID search, class and model filters,
inclusive start and exclusive end timestamps, pagination, and `newest` or
`oldest` sorting.

Analytics uses saved inspections, with optional model version and date
filters. Trend buckets are UTC days. Observed defect rate measures the share
of saved predictions classified as defective. Verified coverage measures the
share with a latest review that confirms either class.

### Export an inspection report

Use the same date and model filters as analytics, plus an optional
`predicted_class` of `0` or `1`. Reports include the saved prediction and latest
human review for each matching inspection. Set `MAX_REPORT_ROWS` in `.env`
to change the default 10,000-row limit. Use `pdf` for a paginated report or
`csv` for a spreadsheet export with the full text of each field.

```powershell
$body = @{ format = 'pdf'; filters = @{ model_version = '1.0.0' } } | ConvertTo-Json -Depth 4
$report = Invoke-RestMethod 'http://127.0.0.1:8000/reports/generate' -Method Post -ContentType 'application/json' -Body $body
Invoke-RestMethod 'http://127.0.0.1:8000/reports?page=1&page_size=25'
Invoke-WebRequest "http://127.0.0.1:8000$($report.download_url)" -OutFile "$($report.report_id).$($report.format)"
```

Keep `.env`, `.venv`, model weights, and the contents of `storage/` local.
The tracked `artifacts/` metadata is needed for validation and reproducibility.

The API returns an `X-Request-ID` header for log correlation. The application
logs the route template, status, and elapsed time. The Uvicorn command above
disables its separate raw access log. `CORS_ORIGINS` lists browser origins,
with `http://localhost:5173` as the development default. Keep this local API on
loopback. A shared deployment requires a private gateway or equivalent access
controls before exposing inspection data or write endpoints.

The [Module 12 development report](docs/module_reports/module_12_fastapi_backend.pdf)
covers implementation, verification, known limits, and interview questions.

## API smoke tests

Start Hallmark on loopback, then import the
[Postman collection](backend/tests/postman/hallmark.postman_collection.json).
In Postman Desktop, set **Settings → General → Working Directory** to
`D:\Hallmark\backend\tests\postman` for the included files. If Postman asks
for an upload file, choose it from the collection's `fixtures` directory.

To run the same collection from the repository root with Node.js and npm:

```powershell
node --version
npm.cmd --version
npx.cmd --yes --package newman@6.2.1 newman run .\backend\tests\postman\hallmark.postman_collection.json --working-dir .\backend\tests\postman --no-insecure-file-read
```

The readiness and rejected-requests folder makes no persistent writes. The
persisted workflow creates three synthetic inspections and a batch in the
connected database. Run it against local test data.

### Automated unit and API contract tests

From the repository root, install the test dependencies into the existing
backend environment and run the suite:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r .\backend\requirements-test.txt
& .\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -c .\backend\pytest.ini -q .\backend\tests
```

These tests use synthetic uploads, controlled model outputs, and substituted
storage and database dependencies. They run without Uvicorn, PostgreSQL, or
the exported model weights.

To include the live PostgreSQL and CPU model tests, configure both database URLs
and provision the trusted `.pt` and `.pth` artifacts as described in setup.
The test suite applies Alembic in a disposable schema using `steel_migrator`
and removes that schema and its separate `tmp/` storage after the run.

```powershell
& .\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -c .\backend\pytest.ini -q .\backend\tests --run-postgres
```

Run the CPU benchmark separately so its first prediction starts with a newly
loaded model. It uses the same isolated PostgreSQL schema and storage setup.

```powershell
& .\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -c .\backend\pytest.ini -q -s .\backend\tests\integration\test_cpu_benchmark.py --run-benchmark
```

It measures one cold request and 20 warm requests each for 1, 4, and 20 images.
Request timings include multipart processing and persistence through the
in-process ASGI client. Predictor timings cover preprocessing and model work.
RSS includes the test process and the loaded model.

See the [Module 13 validation report](docs/module_reports/module_13_api_testing_and_validation.pdf)
for the measured results and coverage.
