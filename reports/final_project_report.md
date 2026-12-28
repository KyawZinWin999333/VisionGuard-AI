# VisionGuard AI | Final project report

**Kyaw Zin Win · Computer Science · Albukhary International University, Malaysia**

28 December 2026 · Windows local MVP · Source reviewed at [681dcb5](https://github.com/KyawZinWin999333/VisionGuard-AI/commit/681dcb553e67daec95cf8464b88f489a11d668af)

[Watch the 2:36 demonstration](https://youtu.be/fn5oBB4Hs-s) · [Explore eight dashboard views](../docs/SCREENSHOTS.md) · [Inspect the architecture](../docs/ARCHITECTURE.md) · [Acceptance checklist](day9_checkpoint.md)

## 1. Objective and outcome

Two people stand beside each other. One wears a safety vest. A detector can find both people and the vest, but a supervisor needs to know which person the vest belongs to, whether there is positive evidence of missing gear and whether that evidence lasts.

VisionGuard AI turns those questions into a local review workflow. It associates helmet and vest evidence with temporary worker tracks, checks continuity and saves potential incidents for an operator. A single image supports inspection of detector output. A video or webcam session supplies the time history required to open an incident. No automated disciplinary or safety decision follows.

The deliverable is a Windows 11 prototype with a CUDA vision pipeline, 19 API operations and eight dashboard pages. The approved scope is a supervised demonstration on one trusted machine. The work does not establish field effectiveness or a reduction in workplace injuries.

## 2. From a frame to an incident

| Decision | Implementation and trade-off |
| --- | --- |
| Who appears in the frame? | OpenCV provides frames. YOLO11n detects person, helmet, vest, no helmet and no vest. ByteTrack links person observations across frames. IDs can change or be reused. |
| Which person owns the evidence? | The [association service](../visionguard/association.py) checks position, containment and horizontal alignment. Helmet evidence belongs in the upper 45% of a candidate box. Vest evidence must fall between 20% and 85% of its height. Close competing scores are rejected. |
| Is the evidence consistent? | Helmet and vest are evaluated separately. Missing detections alone give no proof of a violation. The [temporal engine](../visionguard/compliance.py) distinguishes present, missing, unknown and conflicting observations. |
| Is the condition sustained? | The [defaults](../visionguard/compliance_config.py) require 2.0 seconds of continuous missing evidence. A gap over 0.5 seconds, conflicting evidence or an absent worker breaks continuity. Media time drives video processing and a monotonic clock drives webcam processing. |
| When does tracking end? | One second of positive evidence confirms recovery. Track loss after the 5-second stale timeout or session termination can close an incident without proving recovery. A 10-second cooldown marks notification suppression while preserving the incident record. |
| Who decides? | The operator can confirm, dismiss or return the independent review to pending. A closed incident may still need review. No automatic capture of evidence files is assumed. |

**Example.** If vest evidence is missing for 1.8 seconds and becomes unknown, the prior interval cannot establish a violation. A new continuous interval must qualify. This reduces flags from brief ambiguity but can delay or miss real events during occlusion. The time settings are engineering defaults without field validation.

## 3. Model development

The [Day 2 record](day2_checkpoint.md) documents 638 training, 160 validation and 202 test images after remapping and duplicate grouping. V1 trained at 640 pixels. The project also evaluated V1 at 960 pixels, fine-tuned V2-A at 960 pixels for 30 epochs with AdamW, tried targeted oversampling in V2-B and expanded training data in V2-C.

| Validation recall | V1 640 | V1 960 | V2-A | V2-B | V2-C |
| --- | ---: | ---: | ---: | ---: | ---: |
| Overall | 71.6% | 75.5% | **78.6%** | 77.4% | 76.7% |
| No vest | 62.8% | 65.0% | **66.7%** | 65.1% | 64.0% |

V2-A led both selection measures. V2-B narrowly led no-helmet validation recall at 56.3% versus 56.2% for V2-A. The selected model balances these objectives. Experiments with different data volumes also had different iteration counts.

### Paired detector evaluation

Both runs below use the same 202 test images, 1,430 annotated instances and batch size 2. Changes are percentage points.

| Metric | V1 at 640 px | V2-A at 960 px | Change |
| --- | ---: | ---: | ---: |
| Precision | 90.8% | 90.7% | −0.1 |
| Recall | 76.9% | 82.5% | +5.6 |
| mAP@50 | 81.8% | 87.0% | +5.2 |
| mAP@50–95 | 60.6% | 64.2% | +3.6 |
| No-helmet recall | 59.5% | 68.7% | +9.2 |
| No-vest recall | 67.9% | 71.0% | +3.1 |

Precision measures how often detections match annotations. Recall measures how much annotated evidence the detector finds. Mean average precision summarizes precision–recall performance across classes at a specified overlap threshold or range. No single classification accuracy or incident-level success rate was reported.

The paired comparison changes both fine-tuning and input resolution. It cannot isolate either effect. The test split was inspected during development. An untouched, site-separated holdout is still necessary. The [standalone V1 file](ppe_v1/test_evaluation.json) is a separate run and does not supply the selected model's metrics.

## 4. Application engineering

One FastAPI/Uvicorn process serves the compiled React and TypeScript interface and REST API at `127.0.0.1:8000`. The background monitoring worker and still-image endpoint share a process-local inference reservation. A second server worker would bypass this coordination. The live stream uses MJPEG and the latest annotated frame in memory.

SQLAlchemy writes sessions, incidents, summary statistics and evidence metadata to SQLite. The [persistence service](../backend/services/persistence.py) records state changes and reconciles final statistics when monitoring ends. The review transaction preserves a separate operator decision. Alembic manages schema revision `2f81eba0a14f`. See [deployment](../docs/DEPLOYMENT.md) for an isolated demo database and shutdown procedure.

## 5. Verification and performance

The development laptop used an Intel Core i7-14700HX, 16 GB of RAM and an RTX 5050 Laptop GPU with 8 GB of VRAM. The validated stack used Python 3.12.10, PyTorch with CUDA 13.0 and Ultralytics. Measurements below have different workloads and denominators.

| Evidence | Recorded outcome | Interpretation |
| --- | --- | --- |
| [Day 7 repeated video](day7_performance_report.json) | 16,456 frames in 600.004 s at 960 px, averaging 27.427 FPS | Processing throughput on a repeated fixture. Scene and hardware affect the rate. |
| [Portfolio capture](../docs/SCREENSHOTS.md) | 5 sessions, 4 completed, 1 failed, 1,304 frames, 2,731 worker-frame observations, 12.148 aggregate FPS | Each person observed in a frame contributes an observation. The same worker can appear many times. |
| [Incident walkthrough](https://youtu.be/fn5oBB4Hs-s?t=64) | Two pending records from replaying one clip | Neither independent events nor confirmed violations can be counted from these records. |
| [Day 7 QA](day7_qa_report.md) | 10/10 monitoring cycles and 24/24 responsive checks passed | Bounded integration tests. A separate longer webcam run was subsequently reported by the operator. |
| [Day 8 retest](day8_qa_retest_results.json) | 58 backend tests and 17 subtests passed. Lint, build, eight routes, 19 operations, streaming, image analysis and persistence passed their recorded checks. | Historical local results. The [checkpoint](day8_checkpoint.md) separately records a user-confirmed browser pass. |

The [monitor](../backend/services/live_monitor.py) rounds elapsed time and throughput independently. Dividing by the displayed duration gives about 27.4265 FPS. The table retains the recorded 27.427 FPS. Both give 27.43 FPS to two decimals.

The operator reported a 900-second webcam run, persistence and successful camera reopening after Day 7. The reviewed Day 8 artifacts do not include a dedicated timing trace for this run. The earlier unexpected stop request still needs investigation.

## 6. Limits and next validation

The [open QA findings](day7_bug_register.md) include ambiguous shortened IDs, overlapping annotations, stale results after a failed upload and the unexpected stop request. Operators should inspect full details and disregard old overlays after an error.

Before a field trial, evaluate fresh sites with different camera angles, lighting, PPE styles, crowds and occlusions. Split by site and recording to avoid leakage. Have reviewers independently annotate worker, category, start and end time. Match events once per track and category under a predeclared timing tolerance. Report missed events, false alerts per monitored hour, time to flag and track switches separately from detector scores.

The local prototype has no login, role enforcement, TLS, application-level database encryption or automatic retention policy. Python advisories, rights to distribute model weights, source matching and third-party notices remain open. See [security](../docs/SECURITY.md) and [attribution](../docs/THIRD_PARTY_LICENSES.md). Cloud deployment is outside this release.
