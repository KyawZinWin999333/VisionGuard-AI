# Day 9 | Local MVP delivery checkpoint

28 December 2026 · Kyaw Zin Win · Albukhary International University, Malaysia

**Scope.** A supervised local demonstration on Windows 11. The [project report](final_project_report.md) summarizes implementation, evaluation and limitations. The status below records evidence available before the final documentation commit.

## Reviewed revisions

| Revision | Deliverable |
| --- | --- |
| `4762952` | Day 8 local runtime and security baseline |
| `30a68df` | Portfolio README |
| `292844e` and `d35f16a` | Architecture, diagrams and scaling fix |
| `72ed60f` | Eight dashboard screenshots and gallery |
| [681dcb5](https://github.com/KyawZinWin999333/VisionGuard-AI/commit/681dcb553e67daec95cf8464b88f489a11d668af) | Narrated video and chapter links on main |

The comparison from `4762952` through `681dcb5` changes only the README and 34 paths under docs. This delivery adds documentation only. The author retains control of commits and publication.

## Acceptance evidence

- [x] The [README](../README.md) links to the [2:36 demo](https://youtu.be/fn5oBB4Hs-s), its chapters and the project report. The unlisted URL is shared publicly in the README.
- [x] The [architecture guide](../docs/ARCHITECTURE.md) covers eight diagrams. The [gallery](../docs/SCREENSHOTS.md) contains eight 1920 × 1200 dashboard images.
- [x] The [Day 2 paired evaluation](day2_checkpoint.md) distinguishes detector metrics from frame throughput, repeated worker observations and incident records.
- [x] The [Day 7 performance report](day7_performance_report.json) records 10/10 reliability cycles and 27.427 FPS on repeated video. The separate 900-second webcam result is operator-reported. No dedicated timing trace appears in the reviewed Day 8 artifacts.
- [x] The [Day 8 checkpoint](day8_checkpoint.md) records 58 passing tests plus 17 passing subtests, lint and build success, eight HTTP routes and 19 API operations.
- [x] Manual browser validation is recorded as `USER_CONFIRMED_PASS` in the checkpoint and the specific `browser_qa` field of the [retest JSON](day8_qa_retest_results.json). The older [deployment draft](day8_deployment_report.md) and summary status still contain pending language. Final browser confirmation and outstanding release review are separate.
- [x] Documentation covers [isolated deployment](../docs/DEPLOYMENT.md), [security findings](../docs/SECURITY.md), [third-party attribution](../docs/THIRD_PARTY_LICENSES.md) and [open defects](day7_bug_register.md).

## Final local verification procedure

Run with the server stopped. Keep the result privately with the final commit ID. These steps describe acceptance criteria and do not claim a new runtime test pass.

1. Compare the selected model and original database to the SHA-256 baselines in [Day 7 test results](day7_test_results.json). Verify SQLite integrity and migration revision read-only. Investigate any mismatch without overwriting either file.
2. Use the existing Windows environment to run the temporal, local security and frontend hosting tests with a disposable database. The documentation review environment lacked PyTorch and SQLAlchemy for two integration checks.
3. Review the seven Markdown changes, check whitespace and confirm that no application files, packages, raw footage, credentials, weights or databases are staged.
4. Commit as the maintainer, push to main and check that the remote main reference matches local HEAD and the working tree is clean. Use Git history for the resulting revision.
5. Check the rendered report and demo links. GitHub About metadata is maintained separately from Git.

## Limits and scope decisions

Keep the service on loopback with one worker. The [security report](day8_security_report.md) records unresolved Python dependency findings. No security clearance, safety certification, unrestricted deployment or model distribution rights are claimed.

Career copy, LinkedIn, CV, portfolio website text and interview preparation were deferred by the author. Public hosting remains optional and outside the local MVP.
