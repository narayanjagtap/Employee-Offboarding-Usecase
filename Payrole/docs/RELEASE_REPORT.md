# Release Report — Workday Payroll & Finance Clearance Simulator v1.0.0 (P0)

Date: 2026-12-14. Release type: **simulator release for internal SupportFlo testing**. Not committed to git (awaiting owner instruction).

## 1. Decision
**Release with one BLOCKED item.** The simulator meets all internal acceptance criteria with executed evidence. Live AutomationEdge workflow verification (acceptance criterion 20) is **explicitly reported as BLOCKED**, which the criterion allows; live AE compatibility is therefore **not** claimed.

## 2. Acceptance criteria (prompt §15)
| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Workday payroll behaviour researched and documented | MET | stage01 research, `WORKDAY_PAYROLL_PLATFORM_RESEARCH.md` |
| 2 | Country/provider limitations documented | MET | research §3, `OPEN_QUESTIONS_AND_ASSUMPTIONS.md` |
| 3 | AE action inventory evidence-backed | MET (all actions classified as proposed canonical ARC operations; no connector exists) | `PAYROLL_ACTION_INVENTORY.md` |
| 4 | API contracts prepared | MET | `API_CONTRACTS.md`, `/openapi.json`, captured examples |
| 5 | Compatibility matrix complete | MET | `COMPATIBILITY_MATRIX.md` (21 rows) |
| 6 | Architecture implemented | MET | `ARCHITECTURE.md`, `backend/app` |
| 7 | Database persists required state | MET | restart tests (app + container) |
| 8 | Cases initiated and retrieved | MET | S01, Newman |
| 9 | Payroll inputs tracked/handled within verified scope | MET | S02, S13 |
| 10 | Approval workflows | MET | S03–S05, security tests |
| 11 | Final-pay status tracked | MET | S04, S06 |
| 12 | External payroll status tracked | MET | S06, S07, S14 |
| 13 | Authorised completion callbacks | MET | S07–S09 |
| 14 | Independent verification | MET | S15, spoofed-completion test |
| 15 | Final clearance reports | MET | S15, Newman |
| 16 | Error handling & idempotency tests pass | MET | 19 reliability tests |
| 17 | Security & tenant isolation tests pass | MET | 10 security tests |
| 18 | Restart keeps business state | MET | `test_state_survives_restart`, Docker restart |
| 19 | End-to-end scenarios pass | MET | 16/16 scenario tests, Newman 89/89 |
| 20 | Live AE workflow verified or reported blocked | **BLOCKED (reported)** | `STAGE_01_AUTOMATIONEDGE_RESEARCH.md`, integration guide §5 |
| 21 | Documentation and release evidence complete | MET | this folder, `docs/evidence/` |

## 3. Results
- Automated tests: **54 executed, 54 passed, 0 failed**.
- Newman against the container: **49 requests, 89 assertions, 0 failed**.
- UI: 12 screens and 8 case tabs verified in headless Edge; screenshots in `docs/evidence/ui/`.
- AE workflow: validator clean, sealed; **not executed**.

## 4. Deliverables
Backend service, Alembic migration, 12-screen UI, Dockerfile/compose, Postman collection + environment, AE Process Studio project, 5 Stage 01 documents, 15 Phase 9 documents, release checklist, evidence files.

## 5. Known limitations
See `OPEN_QUESTIONS_AND_ASSUMPTIONS.md` §3. Main ones: live AE BLOCKED; only US/IN profiles; India partner API simulated; SQLite single node; dev placeholder secrets.

## 6. Next steps to close the BLOCKED item
Provide an AE Server (or a Process Studio session run by a person), start an agent, set `p_client_secret`, run `WF_Finance_Initiate_Clearance`, and store the run evidence in `docs/evidence/ae/`.
