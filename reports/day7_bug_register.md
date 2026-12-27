# VisionGuard AI - Day 7 Bug Register

Date: 27 December 2026

| ID | Priority | Description | Status | Recommended action |
|---|---|---|---|---|
| VG-QA-001 | P2 | Shortened incident identifiers may have identical prefixes | Open | Improve displayed identifier differentiation |
| VG-QA-002 | P2 | Detection labels overlap in crowded images | Open | Improve annotation label placement |
| VG-QA-003 | P2 | Old annotations remain visible after failed image analysis | Open | Clear or explicitly label stale results |
| VG-QA-004 | Requires further investigation | Unexpected stop POST; initiator not confirmed | Open | Trace frontend network request initiator and repeat endurance testing |

## Disposition

No critical backend defect was confirmed by the completed checks.
The unexpected stop issue has not been conclusively resolved.
The documentation recommends deferring cosmetic improvements
under feature freeze and retaining the stop investigation for follow-up.

The full 15-minute webcam endurance target remains incomplete.
No claim of complete production readiness is made.
