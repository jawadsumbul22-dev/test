# Verification guide

Run PowerShell: powershell -ExecutionPolicy Bypass -File .\scripts\run-tests.ps1

The local verification directory records dated outputs rather than unsupported completion claims. The backend regression suite contains 20 passing tests in the recorded run, with approximately 90 percent application line coverage. Coverage does not prove all behaviours correct; branch coverage and production load are not measured.

The suite covers authentication, roles and object ownership, administration, stock capacity, stock adjustments, receipt retries, order cost components, idempotency conflicts, invalid shipment transitions, cancellation, CSV import validation, report exports, forecast dates and evaluation output, and rate-limit response headers. SQLite isolates most functional tests from the user's database.

A separate PostgreSQL test verifies actual concurrent transactions in a disposable database. Eight identical concurrent requests return one order ID. Competing reservations do not oversell the available stock. Concurrent delivery requests produce one success and no duplicate deduction. The saved JSON records exact outcomes. This is focused safety testing, not an enterprise throughput benchmark.

The final dependency, source and container reports must be read with their scope and date. Source scanning is not a penetration test. Filesystem dependency scans do not cover every operating-system package in an image. Development tools and non-production default credentials require review before any public deployment.

Security controls include Argon2 password hashing, signed expiring JWTs, active-account checks, role and ownership enforcement, input validation, transactional locks, request IDs, security headers and Redis rate limiting. Redis failures currently fail open to preserve local availability. A production policy should explicitly decide fail-open versus fail-closed behaviour.


Concurrency checks require a newly created, empty database named globalcommerce_test_*. Set TEST_DATABASE_URL only for that database and execute backend/scripts/verify_postgres.py. The script refuses ordinary database names and non-empty test databases. Never substitute the live database.

Final browser smoke checks and scanner outcomes are recorded in reports/verification/README.md. Re-run after changing dependencies or business logic. Negative tests are at least as important as the normal demo.
