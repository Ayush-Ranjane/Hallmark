# Hallmark Module 15.3 Part B database integration

## Preflight and current status

Repository baseline is `main` at `b71e1f6`. The root development environment and local PostgreSQL database are outside this migration. The user confirmed the project reference, shared session pooler, port 5432, and that the Data API is disabled.

## Private setup on Windows

1. In the intended Supabase project's **Connect** dialog, select **Session pooler** and copy its host, username, database and port. Use the dashboard values with port `5432`. Session mode supports the existing Psycopg 3 and SQLAlchemy setup over the shared IPv4 pooler. [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. In **Database Settings**, download the root CA certificate for the project. Save it outside the repository. The cloud database commands will pass its absolute path and `sslmode=verify-full` to Psycopg so the client verifies the CA and hostname. [Supabase TLS configuration](https://supabase.com/docs/guides/platform/ssl-enforcement)
3. Create the private configuration and edit the copy locally. If the file already exists, open it directly.

   ```powershell
   $hallmarkPrivate = Join-Path $env:LOCALAPPDATA 'Hallmark'
   New-Item -ItemType Directory -Force -Path $hallmarkPrivate | Out-Null
   $hallmarkSupabase = Join-Path $hallmarkPrivate 'supabase.env'
   if (!(Test-Path -LiteralPath $hallmarkSupabase)) {
       Copy-Item -LiteralPath backend/supabase.env.example -Destination $hallmarkSupabase
   }
   notepad.exe $hallmarkSupabase
   ```

4. Fill in the project reference, exact dashboard pooler host, absolute CA path, and `MIGRATION_DATABASE_URL`. Use the `postgresql+psycopg` scheme. Encode reserved characters in the password component, for example `@` as `%40`, `#` as `%23`, and literal `%` as `%25`. Keep `DATABASE_URL` blank until the restricted role exists.
5. Confirm the intended project reference in the conversation. Keep passwords, complete database URLs, and keys in the private file. If known, confirm whether the Data API is enabled and which schemas it exposes.

## Verified target and migration

The read-only preflight loaded the private file explicitly and matched the independently confirmed project reference to the configured session pooler username and host. Psycopg authenticated to database `postgres` as `postgres` on PostgreSQL 17.12, with active `verify-full` TLS. The original CA path was missing. The public certificate at `certs/prod-ca-2021.crt` matched Supabase's published distribution and was used as the trust anchor. The private configuration now points to the verified copy at `%LOCALAPPDATA%\Hallmark\supabase-ca.crt`. [Supabase certificate distribution](https://supabase-downloads.s3-ap-southeast-1.amazonaws.com/prod/ssl/prod-ca-2021.crt)

The preflight found no Hallmark or public application objects and no Alembic version table. The migration created an isolated `hallmark` schema, set its transaction search path, and invoked Alembic `upgrade head` with `backend/alembic.ini` and the explicitly verified connection. The migration and initial access restrictions committed together. The observed revision changed from no revision to `0001`, the only repository head. No local data was transferred. The standard local Alembic command retains its existing settings-based behavior.

| Verified object in `hallmark` | Purpose |
| --- | --- |
| `alembic_version` | Applied migration revision |
| `model_versions` | Registry and model configuration |
| `model_metrics` | Model metric records |
| `inspection_batches` | Batch status and totals |
| `inspections` | Prediction history and media references |
| `inspection_feedback` | Human review records |
| `reports` | Report metadata and storage references |
| `drift_reports` | Model drift records |

For future revisions, create a single verified SQLAlchemy migration connection, put it in `Config.attributes["connection"]`, set `SET LOCAL search_path TO hallmark` inside the caller's transaction, and invoke Alembic with `backend/alembic.ini`. Apply explicit grants and RLS policies in the same transaction when adding tables. The FastAPI production pool is bounded to two connections with zero overflow and a five-second checkout timeout.

The `hallmark_app` login is scoped to the `hallmark` search path and has database CONNECT and schema USAGE. It can SELECT the seven application tables and INSERT into `inspection_batches`, `inspections`, `inspection_feedback`, and `reports`. It can UPDATE only `success_count`, `failure_count`, `status`, `errors`, and `completed_at` on batches, and `heatmap_key` and `explanation_version` on inspections. RLS policies admit this role and the table grants constrain operations. There is no runtime permission on `alembic_version`. The role has no memberships, database or permanent schema CREATE, role creation, replication, or RLS bypass. The existing database-wide PUBLIC TEMP privilege permits temporary tables. No table or schema privileges were detected for `anon` or `authenticated` on Hallmark objects. The user confirmed that the Data API is disabled.

The metadata-only registration reuses the registry insert and validation with the original committed configuration and manifest, without importing PyTorch. It registered one row for version `1.0.0`, ResNet18, threshold `0.16132855415344238`, FP32 input `[N, 3, 128, 800]`, and artifact `steel_defect_resnet18.pt` with the committed manifest SHA-256. A second registration returned the same row. The initial registration attempt rolled back after PostgreSQL returned rounded float text with `extra_float_digits=0`. The registry now compares the stored double's binary representation against the configured threshold, preserving exact matching in both registration and application readiness.

## Validation and recovery

The migration verified the live revision and table inventory, inspected each table's columns, primary key, foreign keys, indexes and uniqueness, and enabled RLS on the eight new tables. For connectivity errors, recheck the dashboard host and the `ROLE.PROJECT_REF` username format. For TLS errors, recheck the downloaded CA and hostname. Preserve `verify-full`. If a future migration fails, inspect the committed revision and object inventory before choosing recovery. The existing downgrade drops application tables, so review the state and obtain authorization before a destructive rollback.

A separate restricted-role connection passed verified TLS, grant and membership checks, and a synthetic batch insert and column-level update inside a rolled-back transaction. No effective unrelated table access was found outside standard catalog metadata in the privilege inspection. The production engine successfully ran the database readiness query and exact registry match as the restricted role. Live column names, PostgreSQL types and nullability matched the ORM. The UUID and float encoding functions were executable, and there were no Hallmark sequences. All six non-registry application tables were empty after validation.

Keep privileged migration settings out of the Render runtime configuration. Before Render deployment, make the verified CA available to the service and set the runtime URL's certificate path accordingly. This checkpoint verified database readiness only. The full HTTP health check and model, storage and Render tests remain pending.

Public API access control, persistent file storage, model artifact delivery, full readiness and Render feasibility remain prerequisites for public deployment.
