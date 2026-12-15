# Hallmark

Hallmark is a steel-surface inspection backend. It classifies JPEG and PNG
images with a frozen ResNet18 model, stores the original images locally, and
saves inspection results in PostgreSQL. Supported workflows are single-image
inspection, synchronous batch inspection, and searchable inspection history.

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
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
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

Keep `.env`, `.venv`, model weights, and the contents of `storage/` local.
The tracked `artifacts/` metadata is needed for validation and reproducibility.
