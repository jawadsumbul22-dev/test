# Security, Governance, and Standards Mapping

## Implemented controls

- JWT authentication with signed, expiring access tokens.
- Argon2 password hashing through `pwdlib`.
- Server-side role authorization.
- SQLAlchemy parameterized queries.
- Transactional inventory locking and unique idempotency keys.
- CORS allowlist for the local frontend.
- Per-IP Redis-backed rate limiting with graceful degradation.
- Security response headers and request correlation IDs.
- Audit logs, stock movement ledger, and logistics history.
- Prometheus request/latency metrics and Grafana visualization.
- GitHub-ready Semgrep and Trivy quality gates.
- A SECRET_KEY override is supported; Compose also contains explicit localhost-only demo defaults. Replace them before any shared deployment.

## Trust boundaries

The browser is untrusted. It cannot authorize itself by hiding or displaying controls; the API validates the JWT and role on every protected request. PostgreSQL is accessible only inside the application/data boundary in a production design. All local port mappings now bind to 127.0.0.1. The deployed services use one Docker bridge; production network segmentation and TLS remain future work.

## Framework mapping

| Framework | Demonstrated consideration |
|---|---|
| GS1 standards | Product identifiers, traceability, stock and logistics records; a real system would use validated GTIN/GLN data |
| ISO 8000 | Structured master data, validation, uniqueness, data dictionary, and accountable corrections |
| ISO 9001 | Repeatable workflows, tests, traceability, corrective actions, and evidence |
| ISO 28000 | Shipment status, chain-of-custody evidence, exceptions, and supply-chain risk |
| ISO/IEC 27001 | Access control, secrets, logging, secure development, monitoring, and risk treatment |
| ISO/IEC 27017 | Container/cloud responsibility, environment isolation, monitoring, and configuration control |
| ISO/IEC 27018 | Simulated personal data, least privilege, audit, and future retention/deletion controls |
| ISO/IEC 42001 | Model purpose, human oversight, evaluation, limitations, and improvement lifecycle |
| NIST AI RMF | Govern, map, measure, and manage model risks and human decision boundaries |
| NIST CSF 2.0 | Govern, identify, protect, detect, respond, and recover controls |
| OWASP Top 10 | Authentication, access control, injection prevention, secure configuration, logging |
| OWASP API Top 10 | Object/role authorization, resource consumption limits, inventory, secure configuration |
| CIS Controls | Accounts, access, vulnerability management, logging, recovery, and secure configuration |
| COBIT 2019 | Business alignment, risk ownership, performance evidence, and governance decisions |
| ITIL 4 | Monitoring, incident scenarios, change control, service continuity, and continual improvement |

## Threat scenarios for the viva

### Broken object-level authorization

An authenticated customer attempts to retrieve another customer's order. Customer ownership and merchant-owned product/report filters are implemented and tested. Staff intentionally have wider cross-merchant operations access; production needs finer staff scopes and external identity.

### Inventory race condition

Two orders request the last unit. The order service locks balance rows and commits reservation changes atomically; one request receives a conflict instead of overselling.

### Duplicate payment/order submission

A retry uses the same idempotency key and receives the existing order rather than producing a second order and reservation.

### Credential and secret exposure

Committed `.env` files are excluded. Demo credentials are intentionally local and must be rotated before a shared environment.

### Denial of service

Redis-backed request limits provide a local control. Production requires gateway limits, quotas, autoscaling, payload limits, and alerting.

## Known security work before production

- TLS and secure reverse proxy.
- Refresh-token rotation or external identity provider.
- Per-object ownership authorization.
- Protected monitoring endpoints.
- Encrypted backups and recovery exercises.
- Dependency SBOM and signed images.
- Centralized immutable logging and alert rules.
- Privacy retention, deletion, and consent workflows.
- Formal threat model and penetration test.
