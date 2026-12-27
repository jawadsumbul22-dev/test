# Local assessment completion checklist

Updated 19 September 2026. This tracks the local proof of concept, not an examination mark or production certification. Nothing was uploaded to GitHub.

- [x] Account registration, verification, status and catalogue administration
- [x] Warehouse controls, reservations and protected order lifecycle
- [x] CSV history import, chronological forecast evaluation and illustrative uncertainty
- [x] Executive analytics and seven downloadable operational reports
- [x] Bento interface, product/quantity lifecycle details and stock labels
- [x] 20 backend tests passed; 89.91% line coverage (6 September)
- [x] PostgreSQL duplicate-request, overselling and repeated-delivery checks
- [x] Dated dependency and source security evidence saved
- [x] Administration, analytics and forecasting browser checks (6 September)
- [x] Eighteen editable diagrams, rendered SVGs and offline viewer
- [x] Final 11-page PDF report, editable Word report, 19-slide PowerPoint and slide PDF
- [x] Demonstration script, speaker notes, viva preparation and requirements mapping
- [x] Backup and separate-database restore scripts; restore tested
- [x] Final text-spacing fix and safer startup; frontend source tests and TypeScript passed (19 September)

## Remaining verification and personal submission steps

- [ ] Re-run the production build outside this restricted execution session. The 19 September attempt stopped with `spawn EPERM` while Vite loaded its configuration. No new successful production build is claimed for the final CSS change.

- [ ] Start Docker Desktop successfully and rebuild final frontend changes. Its Linux-engine pipe was unavailable after a launch attempt on 19 September; current live verification cannot be claimed.
- [ ] Repeat the full container OS vulnerability scan when the scanner database download works. Earlier attempts timed out; package audits do not replace this scan.
- [ ] Check editable Word layout in Microsoft Word. The supplied PDF report was visually reviewed.
- [ ] Jawad rehearses, reviews and uploads to his own repository when satisfied.

After Docker reports its engine running, run from this project folder:

```text
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -Rebuild
```

For later starts omit -Rebuild. Do not reset data during the exam. See [verification evidence](../reports/verification/README.md) and [Start Here](../START_HERE.md).

Payments, rates, customs and carriers are simulated. Production scale, real provider integrations, split fulfilment, returns and procurement are outside this local assessment build. Explain these boundaries honestly.
