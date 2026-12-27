# Recorded verification evidence

Core verification was run on 6 September 2026. These are dated results, not a claim that dependencies remain vulnerability-free indefinitely.

| Check | Recorded result | Evidence |
|---|---|---|
| Backend regression | 20 tests passed | backend-tests.xml |
| Python line coverage | 1,337 / 1,487 lines, 89.91%; not branch coverage | coverage.xml |
| PostgreSQL concurrency | Duplicate requests created one order; competing reservations did not oversell; delivery deducted stock once | postgres-concurrency.json |
| Forecast evaluation | 9 series, 63 future predictions, 9 recommendations; isolated synthetic data | forecast-evaluation.json |
| Frontend dependency audit | 0 reported vulnerabilities | frontend-audit.json |
| Python installed-package advisory check | 0 findings, 0 query errors, using PyPI release vulnerability metadata; excludes OS packages | python-audit-final.json |
| Source scanning | 0 findings from the configured Semgrep rules | semgrep.json |
| Filesystem/container configuration | Earlier scan retained; API Dockerfile healthcheck subsequently added | trivy-filesystem.json |

The initial Python audit is retained separately to show the pre-upgrade findings. It is not the final result.

## Other completed checks

Frontend source tests, TypeScript checking and production build passed during the September 6 verification. A database backup was restored into a separate database and compared with live totals without replacing the live database. The 11-page report PDF and 19-slide presentation were rendered and visually reviewed. All 18 Mermaid diagrams rendered successfully.

## Verification boundaries

- The full container OS vulnerability scan did not finish because downloading the scanner database timed out. Do not describe the container images as security-certified or fully scanned.
- Word report content was structurally checked, but native Word page layout still needs a manual check. Use the reviewed PDF for the stable layout.
- No production load test, penetration test, real payment transaction or live carrier integration was performed.
- Browser checks covered administration, analytics and forecasting. Order concurrency/lifecycle verification used automated backend tests, not a claim of complete browser end-to-end coverage.
- Final September 19 changes improve explanatory-text spacing, image file ownership and startup error handling. Their current verification status is listed in the completion checklist.
- September 19 frontend source contracts and TypeScript checks passed. Production build failed during Vite configuration loading with `spawn EPERM`; Docker's Linux engine was unavailable. The final live rebuild and visual recheck remain pending, distinct from the successful September 6 build.

Run the supplied test scripts again after substantive changes. Keep test databases separate from the demonstration database. Never reset live data to obtain a passing result.
