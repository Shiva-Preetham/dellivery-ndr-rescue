# Development and verification

This is an individual competition project. Keep review and commits attributable to the participant. Never commit a TMS key, customer transcript, grader payload, database export, starter archive, local screenshot or an operator password. The sample and test data in source are synthetic.

## Clean Windows setup

Use PowerShell 7, Git, uv, Python 3.12 and PostgreSQL 18 with command-line tools. Run commands at the repository root. The environment file and virtual environment stay local. Skip clone in an existing checkout.

```powershell
git clone https://github.com/Shiva-Preetham/dellivery-ndr-rescue.git
Set-Location dellivery-ndr-rescue
uv python install 3.12
uv sync --frozen --python 3.12
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py --version
```

**Only for a new development database.** Use an empty directory and an unused loopback port. Skip this block for an existing cluster. Choose distinct passwords when prompted. Use a long URL-safe password for ndr_app or percent-encode the password in both connection URLs.

```powershell
$bin = Join-Path $env:ProgramFiles 'PostgreSQL\18\bin'
$root = Join-Path $env:LOCALAPPDATA 'NDRRescueDev'
$pg = Join-Path $root 'pgdata'
if (Test-Path $pg) { throw 'Use your existing cluster or choose a new directory' }
if (Get-NetTCPConnection -State Listen -LocalPort 55541 -ErrorAction SilentlyContinue) { throw 'Port occupied' }
New-Item -ItemType Directory -Force -Path $root | Out-Null
& "$bin\initdb.exe" -D $pg --locale=C -E UTF8 -U ndradmin -A scram-sha-256 -W
& "$bin\pg_ctl.exe" -D $pg -l "$root\pg.log" -o "-h 127.0.0.1 -p 55541" -w start
& "$bin\createuser.exe" -h 127.0.0.1 -p 55541 -U ndradmin -P -S -D -R ndr_app
& "$bin\createdb.exe" -h 127.0.0.1 -p 55541 -U ndradmin -O ndr_app ndr_dev
& "$bin\createdb.exe" -h 127.0.0.1 -p 55541 -U ndradmin -O ndr_app ndr_test
```

If any native command fails, stop and check its exit code and the PostgreSQL log. Avoid port 5432 if another project owns it. For subsequent starts set the same bin, root and pg variables and run only pg_ctl start if stopped.

## Local secrets and migrations

The following block creates a fresh private file. It preserves existing files and generates distinct secrets. Never regenerate the encryption key for a populated database.

```powershell
if (Test-Path .env) { throw 'Keep the current private configuration' }
$key = & $py -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
$pass = & $py -c "import secrets; print(secrets.token_urlsafe(32))"
$cfg = (Get-Content .env.example -Raw).Replace('DATA_KEY=',"DATA_KEY=$key").Replace('OPS_PASSWORD=',"OPS_PASSWORD=$pass").Replace('SECURE_COOKIES=true','SECURE_COOKIES=false')
Set-Content -LiteralPath .env -Value $cfg -Encoding utf8NoBOM -NoNewline
notepad.exe .env
```

Replace both REPLACE strings, set the demo key and enable the jobs for live mode. On an empty local demo account the [TMS documentation](https://d2fx6o52qv8n2b.cloudfront.net/) permits a dedicated tenant. This optional command creates a remote tenant. Only run once when needed, never inside a retry loop. If provisioning is unavailable, continue with the isolated tests.

```powershell
$tenant = Invoke-RestMethod -Uri 'https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants' -Method Post -ContentType 'application/json' -Body '{"name":"NDR Rescue development"}'
$tenant.api_key | Set-Clipboard
```

Paste the key privately into .env and clear the clipboard. Never share a demo key with the evaluation hooks. No external model key is needed.

| Variable | Meaning and constraint |
|---|---|
| DATABASE_URL | Required PostgreSQL URL. Use postgresql+psycopg |
| TEST_DATABASE_URL | Disposable local database ending in _test. The test fixture deletes all mapped rows before each test |
| DATA_KEY | Required stable Fernet key. Protect backups separately |
| OPS_PASSWORD | Required operator password, minimum 16 characters. Only in local configuration or host secrets |
| TMS_API_KEY | Dedicated synthetic demo tenant. No production data |
| PUBLIC_ORIGIN | Exact origin without trailing slash. Defaults to RENDER_EXTERNAL_URL when present, otherwise http://127.0.0.1:8765 |
| MIGRATE_ON_START | Default false. Set true for the single-instance Docker startup on Render. Local Alembic remains explicit |
| PORT | Assigned by the host. The Docker runner defaults to 8000 |
| SECURE_COOKIES | True outside loopback. False for local HTTP only |
| EVAL_ENABLED | Default false. Enable on the intended evaluator instance |
| JOBS_ENABLED | Default false. Enable with a demo key for scanning, reminders and recovery |
| REMINDER_MINUTES / HANDOFF_MINUTES | Defaults 30 and 60. Handoff must be later than reminder |
| RUN_BROWSER, CHROME_CHANNEL, SAVE_SHOTS | Test-only browser options |
| PILOT_ZIP, RUN_TMS_SANDBOX | Test-only archive location and explicit live mutation switch |

```powershell
& $py -m alembic upgrade head
& $py -m alembic check
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8765 --no-access-log
```

Visit [chat](http://127.0.0.1:8765/chat) and [desk](http://127.0.0.1:8765/ops). Use the local OPS_PASSWORD for the desk. In another PowerShell window run the checks below at repository root. The default suite uses real PostgreSQL, frozen inputs and isolated transport. The browser suite binds an ephemeral loopback port. Do not run simultaneous suites against one test database.

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
Invoke-RestMethod http://127.0.0.1:8765/health/ready
& $py -m ruff format --check app tests scripts
& $py -m ruff check app tests scripts
& $py -m pytest -q
& $py -m pytest -q tests/test_operations.py tests/test_desk.py
$env:RUN_BROWSER = '1'
$env:CHROME_CHANNEL = 'chrome'
$env:SAVE_SHOTS = '1'
& $py -m pytest -q tests/test_browser.py
```

Without Chrome, install Chromium with `& $py -m playwright install chromium` and omit CHROME_CHANNEL. For the optional replay, point PILOT_ZIP to your private v1.1 archive. For the separate hosted check, the test provisions one tenant, changes six sample shipments and waits one minute for quota replenishment. The first successful POST result is deliberately discarded locally. Do not combine this check with production credentials.

```powershell
$env:PILOT_ZIP = Read-Host 'Absolute path of private starter ZIP'
& $py -m pytest -qs tests/test_pilot.py
$env:RUN_TMS_SANDBOX = '1'
try { & $py -m pytest -qs tests/test_sandbox.py --tb=short }
finally { Remove-Item Env:RUN_TMS_SANDBOX }
```

## Review and commit

Read [architecture](ARCHITECTURE.md), [execution plan](docs/engineering-plan.md) and [release guide](docs/deployment.md) before changing data boundaries. For schema edits run Alembic revision with autogenerate, inspect keys, constraint ordering and reversibility, then upgrade a disposable database and run the drift check. Run the smallest relevant test first, then the wider suite. Review the actual staged patch including the changelog. Example for a policy change on the current branch:

```powershell
git status --short --branch
git fetch origin
git log --oneline -8
& $py -m ruff format app tests scripts
& $py -m pytest -q tests/test_policy.py
git add -- app/policy.py tests/test_policy.py CHANGELOG.md
git diff --cached --check
git diff --cached
git commit -m "Validate the revised delivery window"
git push origin HEAD
```

Commit only after the described change exists. Preserve history. Never force-push, reconstruct dates or imply that a remote outage is a pass.
