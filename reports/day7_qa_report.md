# VisionGuard AI - Day 7 Quality Assurance Report

Date: 27 December 2026

Source revision: `13fa69baac3b4637f0121b999617293a3e1c9a27`

## Scope

System integration, regression testing, browser QA, database isolation,
performance, failure recovery and local API safeguards.

No application source changes were observed during final Git inspection.

## Verification results

| ID | Area | Actual result | Status |
|---|---|---|---|
| QA-001 | Backend regression | 52 tests and 17 subtests passed | PASS |
| QA-002 | AI components | All three standalone component tests passed | PASS |
| QA-003 | Frontend build | All three exit codes were zero | PASS |
| QA-004 | API compatibility | 19 operations unchanged; nine read-only checks returned HTTP 200 | PASS |
| QA-005 | Dashboard navigation | Eight pages passed manual browser tests | PASS |
| QA-006 | Responsive interface | 24 page/viewport checks passed | PASS |
| QA-007 | Accessibility and navigation | Manual interaction checks passed; not a formal accessibility audit | PASS |
| QA-008 | Analytics and filters | Overview, charts, category filters and pagination passed | PASS |
| QA-009 | Image analysis | All tested image workflows passed | PASS |
| QA-010 | Upload validation | Unsupported type 415, corrupt image 422, oversized image 413 | PASS |
| QA-011 | Image recovery | Valid analysis succeeded again after recovery | PASS |
| QA-012 | Webcam monitoring | Real webcam sessions completed and persisted | PASS |
| QA-013 | Video monitoring | Direct API and frontend sessions each processed 577 frames | PASS |
| QA-014 | Concurrent start protection | HTTP 202 and HTTP 409; accepted session finalized | PASS |
| QA-015 | Monitoring request validation | HTTP 422 for tested invalid inputs | PASS |
| QA-016 | Camera failure recovery | Camera 3 failed gracefully; camera 0 subsequently worked | PASS |
| QA-017 | Database reconciliation | All four reconciliation checks passed | PASS |
| QA-018 | Incident lifecycle | Three synthetic lifecycle fixtures passed in a separate QA database | PASS |
| QA-019 | Human review persistence | One confirmed, one dismissed and one pending synthetic incident persisted | PASS |
| QA-020 | Extended video stability | 600.004 seconds, 16456 frames, 27.427 FPS | PASS |
| QA-021 | Extended webcam stability | 120.006-second duration test passed; 326.54-second session ended by server shutdown | PARTIAL |
| QA-022 | Repeated monitoring | 10/10 passed; 162 frames; all completed and persisted | PASS |
| QA-023 | Graceful server shutdown | 6245 frames, 326.54 seconds, interrupted/server_shutdown, zero remaining active incidents | PASS |
| QA-024 | CORS validation | HTTP 200 trusted, HTTP 400 untrusted; backend health OK | PASS |
| QA-025 | Original database integrity | SHA-256 comparison passed | PASS |
| QA-026 | Selected model integrity | SHA-256 comparison passed | PASS |
| QA-027 | Incident identifier display | Four full IDs were unique; shortened prefixes can collide | OPEN |
| QA-028 | Crowded image readability | Some labels overlap | OPEN |
| QA-029 | Image result freshness | Previous annotations may remain visible after a failed request | OPEN |
| QA-030 | Unexpected monitoring termination | A stop POST was observed; its initiator was not established | OPEN |

## Final isolated live QA database

- Sessions: 25
- Completed: 24
- Interrupted: 1
- Potential incidents: 15
- Active incidents: 0
- Frames processed: 27079
- Worker-frame observations: 37790
- Aggregate pipeline FPS: 19.514

The separate synthetic incident lifecycle database is excluded
from these live QA totals.

## Extended video resource measurements

| Resource | Average | Minimum | Maximum |
|---|---:|---:|---:|
| CPU_Percent | 20.5 | 0.0 | 63.0 |
| RAM_Used_MiB | 11178.32 | 10169.83 | 11893.61 |
| GPU_Percent | 14.46 | 0.0 | 22.0 |
| VRAM_Used_MiB | 1869.85 | 1749.0 | 2027.0 |
| GPU_Temperature_C | 59.31 | 53.69 | 62.0 |

## Data and model preservation

Original database SHA-256: `A096EC95203137009416308E4A782053F43BC6D97D821CAA3980ADBF0804BA9B`

Selected model SHA-256: `E539A255C6B900F397CA6D2322A05D31129758FD64D7D7F98ABEB9635898379D`

Both checksums matched their recorded pre-QA values.

## Limitations

The 900-second webcam endurance target remains incomplete.
The unexpected stop request initiator remains unresolved.
The repeated video is a stability fixture, not independent evaluation data.
Manual accessibility checks are not full accessibility certification.
CORS is not authentication or comprehensive security assurance.
The system is a local safety decision-support prototype.
Detected missing PPE does not establish a real-world safety violation.
Human review is required.

The older V1 evaluation report must not be presented as
an evaluation of the selected V2-A model.

## Evidence

Raw terminal, XML, CSV and session evidence is retained locally.
See day7_test_results.json and day7_performance_report.json
for sanitized structured results.

See day7_bug_register.md for open findings.
