# Jawad's local assessment release

Nothing has been uploaded to GitHub. Existing business records were preserved.

## Open the project

Start Docker Desktop and wait for its engine to run. For the final source changes, run `powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -Rebuild` from this folder. A fresh backend build downloads dependencies and can take longer. For subsequent starts, omit `-Rebuild` to reuse images and preserve data.

Docker's Linux engine was unavailable during the 19 September handover check, so the final live rebuild remains pending. Earlier working-system verification is dated 6 September. See [the completion checklist](docs/completion-checklist.md).

- Website: http://localhost:3000
- Demo login: admin@globalcommerce.local / Admin123!
- Grafana: http://localhost:3001 (initial admin / admin, unless changed)
- Prometheus: http://localhost:9090
- API documentation: http://localhost:8000/docs

All ports bind to localhost. These demo settings are not suitable for public hosting.

## Prepare your exam

1. Read [the final PDF report](docs/GlobalCommerce-Final-Report-Jawad-Ahmad.pdf).
2. Present [the final PowerPoint with speaker notes](docs/GlobalCommerce-Final-Presentation-Jawad-Ahmad.pptx), or use [its PDF copy](docs/GlobalCommerce-Final-Presentation-Jawad-Ahmad.pdf).
3. Rehearse [the live demonstration](docs/demo-script.md) and [viva answers](docs/viva-preparation.md).
4. Review [all 18 diagrams](diagrams/index.html), [speaking notes](docs/presentation-outline.md) and [requirements mapping](docs/requirements-traceability.md).
5. Review [verification evidence](reports/verification/README.md).

The final Word report is also available in docs. Its content was structurally checked, but this runtime could not render Word layout; visually check it in Word before submitting. The PDF report was rendered and reviewed. Older August report/slide files remain untouched; use files containing Final.

## Keep your data safe

Normal stop: `docker compose stop`. Backup: `powershell -ExecutionPolicy Bypass -File .\scripts\backup-local.ps1`.

Restore a backup to a separate database: `powershell -ExecutionPolicy Bypass -File .\scripts\restore-backup-copy.ps1 -BackupFile PATH_TO_DUMP`. This never replaces the live database.

Reset is deliberately separate, requires confirmation and takes a database backup first. Do not reset during the exam.

## Before you upload yourself

Review the source and limitations. Do not upload .env, tokens, .backups, database dumps, private data or node_modules. Confirm examiner access to your private repository. Rehearse personally and explain assistance honestly. A working project does not guarantee a 90% examination mark.

Real provider integrations, production scale, MFA/TLS, split fulfilment, returns and procurement remain outside this local proof of concept. See the report for the exact boundaries.
