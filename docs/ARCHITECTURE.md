# VisionGuard AI — System Architecture

**Architecture baseline:** Day 8 source revision `4762952` · Portfolio documentation milestone: 28 December 2026  
**Deployment scope:** Local Windows 11, one FastAPI backend worker, CUDA-capable GPU, SQLite, browser-based operator interface.

This guide documents the implemented system at the Day 8 source baseline. It describes component responsibilities, processing paths, data relationships and decision-state semantics. It does not assert a public production architecture, certified safety thresholds, real-world incident accuracy or automatic evidence-media capture.

[Repository overview](../README.md) · [Windows deployment](DEPLOYMENT.md) · [Security and privacy](SECURITY.md) · [Third-party licensing](THIRD_PARTY_LICENSES.md)

## Reading the demonstration

The [narrated walkthrough](https://youtu.be/fn5oBB4Hs-s) uses recorded dashboard views. At [0:27](https://youtu.be/fn5oBB4Hs-s?t=27), follow the equipment assignment in diagram 3 and the evidence window in diagram 4. At [1:04](https://youtu.be/fn5oBB4Hs-s?t=64), compare diagrams 6 and 8. A session can end with a closed incident whose human review remains pending. The [final report](../reports/final_project_report.md) explains the measurement limits.

## Diagram index

| Diagram | Engineering concern |
| --- | --- |
| [01 — System architecture](#1-system-architecture) | Component boundaries, GPU and database ownership |
| [02 — AI inference pipeline](#2-ai-inference-pipeline) | Frame and still-image inference paths |
| [03 — Tracking and PPE association](#3-tracking-and-ppe-association) | Detection assignment and ambiguity handling |
| [04 — Temporal incident detection](#4-temporal-incident-detection) | Evidence continuity and state transitions |
| [05 — Frontend/backend communication](#5-frontend-and-backend-communication) | HTTP routes, stream and deployment modes |
| [06 — Database persistence](#6-database-persistence) | Transactions, tables, keys and relationships |
| [07 — Monitoring session lifecycle](#7-monitoring-session-lifecycle) | Start, processing, stop, failure and cleanup |
| [08 — Human incident review](#8-human-incident-review) | Operator judgment separate from AI lifecycle |

Blue cells identify API, UI or data-facing components; teal cells identify core processing or successful evidence-related outcomes; amber cells highlight uncertainty, review or operational boundaries; pale red cells highlight violation or failure handling. Diagrams summarize implementation logic, not certification decisions.

Each diagram is embedded as a high-resolution PNG so the full figure fits the GitHub page. Open the full-size PNG for a closer view, or open the scalable SVG for vector zoom. Editable Graphviz DOT sources are also included. The diagrams deliberately omit implementation details that are explained in the accompanying text.

## 1. System architecture

![System architecture — local browser, FastAPI, GPU services and SQLite](diagrams/01-system-architecture.png)

[Full-size PNG](diagrams/01-system-architecture.png) · [Scalable SVG](diagrams/01-system-architecture.svg) · [Editable diagram source](diagrams/01-system-architecture.dot)

VisionGuard AI is a modular monolithic application. Its compiled React dashboard and API can be served together by one FastAPI/Uvicorn process on IPv4 loopback. The live monitoring manager owns one background worker thread. The image analysis endpoint and live worker share a process-local inference reservation and lazily loaded detector.

| Component | Responsibility | Source |
| --- | --- | --- |
| Browser dashboard | Route navigation, monitoring controls, visualization, analytics, review | [App.tsx](../frontend/src/App.tsx), [pages](../frontend/src/pages) |
| FastAPI entry point | App lifecycle, API routers, browser guards and conditional compiled frontend hosting | [main.py](../backend/main.py), [frontend_hosting.py](../backend/frontend_hosting.py) |
| Live manager | Source validation, session thread, state, frame cache and cleanup | [live_monitor.py](../backend/services/live_monitor.py) |
| Image service | JPEG/PNG validation, lazy shared detector and single-frame response | [image_detection.py](../backend/services/image_detection.py) |
| AI domain | Detection, person tracking, spatial association, temporal evidence and incidents | [visionguard](../visionguard) |
| Data layer | Persistence, repositories, SQLAlchemy models, transactions and queries | [persistence.py](../backend/services/persistence.py), [repositories](../backend/repositories), [models.py](../backend/db/models.py) |
| Shared GPU reservation | Prevent image and live workloads from running concurrently in the intended single process | [inference_gate.py](../backend/services/inference_gate.py) |

**Boundary:** The production launcher checks the selected model hash, database integrity and expected schema revision before starting Uvicorn on port 8000 with one worker. No authentication or encrypted transport is provided for public operation. The process-local reservation does not coordinate multiple backend processes.

## 2. AI inference pipeline

![Live video and single-image inference paths](diagrams/02-ai-inference-pipeline.png)

[Full-size PNG](diagrams/02-ai-inference-pipeline.png) · [Scalable SVG](diagrams/02-ai-inference-pipeline.svg) · [Editable diagram source](diagrams/02-ai-inference-pipeline.dot)

### Shared detector

The selected checkpoint `models/ppe_v2a_960_best.pt` is a YOLO11n V2-A object detector. The detector validates its expected 5-class mapping and CUDA availability, then reuses its loaded model. The input image must be a non-empty three-channel BGR uint8 NumPy array. Supported inference sizes are 640 and 960 pixels.

| Model class ID | Label |
| ---: | --- |
| 0 | Person |
| 1 | helmet |
| 2 | vest |
| 3 | no_helmet |
| 4 | no_vest |

### Live video and webcam

The monitoring worker obtains BGR frames using OpenCV and supplies the correct timestamp basis: a monotonic clock for webcam frames, or media time from `CAP_PROP_POS_MSEC` for local video. For each successful frame, it calls detection at confidence 0.10, updates ByteTrack, assigns PPE evidence, advances the temporal engine, records aggregate statistics and incident changes, draws annotations, and encodes the newest frame as JPEG.

The association and displayed detection confidence default is 0.25; this is separate from the lower live detection threshold. The latest annotated JPEG lives in memory. The stream endpoint sends new JPEG parts when the frame sequence changes; the manager does not encode or store an additional video file for every session.

### Single-image analysis

The upload API accepts validated single-frame JPEG/PNG images, with an 8 MiB image limit and a 4096 × 4096 maximum dimension. The route also checks request size and declared content type. It reserves the shared inference slot and returns detections, image dimensions, timings and `temporal_incident_created=false`. The React client renders the image and detection overlay. It does not invoke ByteTrack or the temporal engine for a standalone image.

**Source:** [detection.py](../visionguard/detection.py), [live_monitor.py](../backend/services/live_monitor.py), [detection API](../backend/api/v1/detection.py), [image_detection.py](../backend/services/image_detection.py), [ImageAnalysis.tsx](../frontend/src/pages/ImageAnalysis.tsx).

## 3. Tracking and PPE association

![ByteTrack person indices, spatial PPE scoring, eligibility checks and evidence assignment](diagrams/03-tracking-and-ppe-association.png)

[Full-size PNG](diagrams/03-tracking-and-ppe-association.png) · [Scalable SVG](diagrams/03-tracking-and-ppe-association.svg) · [Editable diagram source](diagrams/03-tracking-and-ppe-association.dot)

Only class 0 detections are sent to ByteTrack. A returned track stores its temporary track ID and the index of the original detection, so association can retain the mapping to the observed person.

The association service considers qualified person detections, including untracked people who could compete for the same evidence. This prevents equipment from being assigned to a tracked person merely because a plausible competing person was not tracked.

### Geometry and ambiguity

| Rule | Implemented default |
| --- | --- |
| PPE confidence | At least 0.25 |
| Candidate geometry | PPE center inside person box |
| PPE box containment | At least 60% |
| Helmet/no-helmet center | 0–45% of person box height from top |
| Vest/no-vest center | 20–85% of person box height from top |
| Spatial score | 0.8 × containment + 0.2 × horizontal alignment |
| Ambiguity rejection | Best-minus-second score at most 0.10 is rejected |
| Final selected person | Must be tracked and meet person confidence threshold |

The geometric score is **not** a calibrated probability. A rejected detection does not contribute evidence to any worker. For each tracked worker, helmet and vest are evaluated independently based on accepted positive and negative evidence:

| Evidence combination | State |
| --- | --- |
| Positive only | `present_evidence` |
| Negative only | `missing_evidence` |
| Neither | `unknown` |
| Both | `conflicting_evidence` |

No helmet detection does not itself establish a missing helmet. Track IDs identify temporary tracks, not unique physical people.

**Source:** [tracking.py](../visionguard/tracking.py), [association.py](../visionguard/association.py), [test_person_tracking.py](../scripts/test_person_tracking.py), [test_ppe_association.py](../scripts/test_ppe_association.py).

## 4. Temporal incident detection

![Temporal evidence continuity, missing evidence, recovery and uncertainty outcomes](diagrams/04-temporal-compliance.png)

[Full-size PNG](diagrams/04-temporal-compliance.png) · [Scalable SVG](diagrams/04-temporal-compliance.svg) · [Editable diagram source](diagrams/04-temporal-compliance.dot)

The temporal engine creates one state per tracked worker generation and per PPE category. State advances only using validated observation timestamps. A reused or reappearing stale track ID may receive a new generation.

| Threshold | Engineering default | Behavior |
| --- | ---: | --- |
| Missing confirmation | 2.0 s | Sustained compatible negative evidence opens a potential incident if none is active |
| Recovery confirmation | 1.0 s | Sustained positive evidence establishes compliant state or closes active incident as recovered |
| Cooldown | 10.0 s | Flags a new incident as notification-suppressed if it occurs inside the notification interval |
| Stale-worker timeout | 5.0 s | Retires old track, closes unresolved active incidents as `track_lost` |
| Maximum evidence gap | 0.5 s | An observation gap greater than the limit breaks continuous evidence accumulation |

The engine also interrupts evidence when a worker is explicitly absent on a processed frame, when the evidence changes, or when it is unknown/conflicting. Uncertainty never closes an active incident. It also cannot confirm recovery.

**Cooldown is not incident suppression:** the engine still creates the incident record and sets its `notification_suppressed` flag. This is not evidence that an external notification system has been implemented.

### Automated category and incident state

Category states include `unknown`, `pending_compliance`, `compliant`, `pending_violation`, `violation_active` and `pending_recovery`. Automated incident lifecycle states are only `active` and `closed`; a close reason distinguishes `recovered`, `track_lost` and `session_ended`. Losing a track or ending a session is not a confirmed recovery.

The thresholds are design defaults, not validated regulatory or operational safety thresholds.

**Source:** [compliance.py](../visionguard/compliance.py), [compliance_config.py](../visionguard/compliance_config.py), [incidents.py](../visionguard/incidents.py), [test_compliance.py](../scripts/test_compliance.py).

## 5. Frontend and backend communication

![Development proxy, local production, browser guard and API operation groups](diagrams/05-frontend-backend-communication.png)

[Full-size PNG](diagrams/05-frontend-backend-communication.png) · [Scalable SVG](diagrams/05-frontend-backend-communication.svg) · [Editable diagram source](diagrams/05-frontend-backend-communication.dot)

Production serves the compiled frontend at `http://127.0.0.1:8000` and uses the relative `/api/v1` API origin. Development uses the Vite server on `127.0.0.1:5173`, with its `/api` proxy targeting port 8000. Only the first mode is needed for the intended single-server demo.

Axios is used for JSON and multipart HTTP requests. The live dashboard polls `GET /api/v1/live/status` (approximately once per second after requests complete) and uses an image element for the MJPEG stream or final JPEG snapshot. Navigating away cancels the UI polling, not the live capture session.

### API route inventory

All listed paths are relative to `/api/v1`.

| Domain | Method and endpoint | Purpose |
| --- | --- | --- |
| System | GET `/health` | Backend health |
| System | GET `/model` | Model metadata and weight availability |
| Sessions | GET `/sessions` | Paginated historical session records |
| Sessions | POST `/sessions` | Create a session record (not a live capture start) |
| Sessions | GET `/sessions/{session_id}` | Session and statistics detail |
| Sessions | POST `/sessions/{session_id}/terminate` | Terminate eligible persistent session record |
| Incidents | GET `/incidents` | Filtered list |
| Incidents | GET `/incidents/{incident_id}` | Incident and available evidence metadata |
| Incidents | PATCH `/incidents/{incident_id}/review` | Update human review fields |
| Analytics | GET `/analytics/summary` | Aggregate metrics |
| Analytics | GET `/analytics/trends` | Incident trend data |
| Analytics | GET `/analytics/categories` | Category distribution |
| Detection | POST `/detection/image` | Validated single-image detection |
| Live | GET `/live/sources` | Enumerated local sources |
| Live | GET `/live/status` | Latest in-memory state |
| Live | POST `/live/start` | Start background capture (202 accepted) |
| Live | POST `/live/{session_id}/stop` | Request explicit stop |
| Live | GET `/live/{session_id}/frame` | Latest annotated JPEG |
| Live | GET `/live/{session_id}/stream` | multipart/x-mixed-replace MJPEG |

The six API groups total 19 documented operations. Production UI routes are separately registered, and static serving is restricted to the compiled dashboard paths/assets. The `LocalBrowserGuard` checks permitted host and API origin conditions; CORS and browser protections are not authentication mechanisms.

**Source:** [API routers](../backend/api/v1), [main.py](../backend/main.py), [local_security.py](../backend/local_security.py), [frontend_hosting.py](../backend/frontend_hosting.py), [api.ts](../frontend/src/api.ts), [vite.config.ts](../frontend/vite.config.ts), [LiveMonitoring.tsx](../frontend/src/pages/LiveMonitoring.tsx), [recorded OpenAPI](../reports/day6_openapi.json).

## 6. Database persistence

![Four database tables, relationships, key fields and persistence boundaries](diagrams/06-database-persistence.png)

[Full-size PNG](diagrams/06-database-persistence.png) · [Scalable SVG](diagrams/06-database-persistence.svg) · [Editable diagram source](diagrams/06-database-persistence.dot)

The supported local deployment uses SQLite with SQLAlchemy ORM and Alembic migrations. The backend enables SQLite foreign-key constraints. Database request handlers obtain isolated SQLAlchemy sessions, while the monitoring worker opens transactions through the session factory.

The schema has four core tables:

| Table | Key and relationship |
| --- | --- |
| `monitoring_sessions` | Primary key `session_id`; unique composite `(session_id, time_basis)` |
| `incidents` | Primary key `incident_id`; composite foreign key to session ID and time basis, DELETE RESTRICT; one session to zero or many incidents |
| `session_statistics` | Primary key and foreign key `session_id`; DELETE CASCADE; one session to zero or one statistics row |
| `incident_evidence` | Primary key `evidence_id`; foreign key `incident_id`, DELETE CASCADE; one incident to zero or many metadata rows; unique `storage_key` |

The fourth table is an **evidence metadata schema** used by the incident details query. The reviewed production live path does not automatically write or attach evidence image/video files. The current media feedback is the latest in-memory annotated JPEG.

### Write strategy

- **Start:** create and transition a monitoring session to running in one transaction.
- **Observe:** immediately persist incident-open/close events and observation timestamps; when no events occur, checkpoint timestamps roughly every five seconds of wall-clock processing time. This is not a transaction for every video frame.
- **Finish:** reconcile all final incident snapshots, persist aggregated statistics and terminate the session atomically. Unresolved active incidents are closed before finalization.
- **Review:** an independent incident PATCH transaction updates review status, notes and review timestamp. The incident repository preserves review fields when processing AI lifecycle updates and prevents a stale active update from reopening a closed incident.

The statistics row contains aggregate frames, worker-frame observations, track IDs/generations and processing throughput. These values are not equivalent to the number of unique people at a workplace.

**Source:** [database.py](../backend/db/database.py), [models.py](../backend/db/models.py), [persistence.py](../backend/services/persistence.py), [incidents repository](../backend/repositories/incidents.py), [monitoring repository](../backend/repositories/monitoring.py), [schema migration](../migrations/versions/2f81eba0a14f_create_visionguard_monitoring_schema.py).

## 7. Monitoring session lifecycle

![Live monitoring start, processing, stop, failure, and release](diagrams/07-monitoring-session-lifecycle.png)

[Full-size PNG](diagrams/07-monitoring-session-lifecycle.png) · [Scalable SVG](diagrams/07-monitoring-session-lifecycle.svg) · [Editable diagram source](diagrams/07-monitoring-session-lifecycle.dot)

There are distinct runtime and persisted state models:

- **Live runtime:** `idle`, `starting`, `running`, `stopping`, `completed`, `failed`, `interrupted`.
- **Database record:** `created`, `running`, `completed`, `failed`, `interrupted`.

The live start operation validates the source and checks that no active worker or inference reservation prevents startup. An accepted request spawns the live thread, which opens the source and initializes the shared detector and session-specific AI components. A persistent session is created only after capture/model initialization.

The worker processes frames until stop, frame/time limits, natural video end or a failure. The normal stop API signals the worker and reports stopping; finalization occurs asynchronously. A server shutdown requests interruption and attempts to join the worker. Cancellation before persistent session creation can terminate without a database row.

The final cleanup releases the capture, ends the temporal engine, closes unresolved incidents and writes the final database transaction if persistence was started. The reservation is always released in final cleanup; the manager publishes the terminal state. If finalization fails after persistence started, `persistence_state=failed_or_unconfirmed` is exposed rather than claiming saved data.

A response to a start/stop request or a browser navigation event is not proof that the session has finished or that a final database commit succeeded. Verify the reported terminal outcome and persistence state.

**Source:** [live_monitor.py](../backend/services/live_monitor.py), [live schemas](../backend/schemas/live.py), [live API](../backend/api/v1/live.py), [persistence.py](../backend/services/persistence.py), [tests/test_live_monitoring.py](../tests/test_live_monitoring.py).

## 8. Human incident review

![Human review choices and independently preserved automated incident lifecycle](diagrams/08-human-incident-review.png)

[Full-size PNG](diagrams/08-human-incident-review.png) · [Scalable SVG](diagrams/08-human-incident-review.svg) · [Editable diagram source](diagrams/08-human-incident-review.dot)

When the incident repository inserts a record, its review status starts as `pending`. The Incident Management page retrieves incident details and any evidence metadata, then lets a human operator select the review status and submit optional notes.

| Review status | Meaning |
| --- | --- |
| `pending` | Awaiting independent review |
| `confirmed` | Operator accepts the incident finding |
| `dismissed` | Operator rejects the incident finding |

The PATCH endpoint validates the request, finds the incident, and updates review fields within a database transaction. If status or notes change, it records the UTC review timestamp for confirmed/dismissed or clears it for pending. The updated incident is returned to the frontend, which refreshes the displayed review and list data.

The automated lifecycle (`active` or `closed` with its close reason) and independent review status are different fields. A dismissed incident is not automatically closed, a confirmed incident is not automatically recovered, and a review does not erase the machine-generated event.

**Source:** [IncidentManagement.tsx](../frontend/src/pages/IncidentManagement.tsx), [incident API](../backend/api/v1/incidents.py), [incident schemas](../backend/schemas/incidents.py), [incidents repository](../backend/repositories/incidents.py), [models.py](../backend/db/models.py).

## Architecture constraints

The diagrams show the reviewed implementation, not a proposed microservice/cloud architecture. They do not introduce any new code, database migrations, dependencies, IoT devices, authentication, public exposure, external notifications or automatic media evidence capture. Track identifiers and per-frame evidence are not unique-person identification. Human review is necessary; this is not a certified occupational safety system.

Day 8 findings concerning Python dependency advisories, licensing obligations and release clearance remain open. See [SECURITY.md](SECURITY.md) and [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

### Diagram maintenance

The PNG and SVG diagrams are rendered from the corresponding DOT sources. When a component or contract changes, update the related DOT file, regenerate both formats, and review the full figure and source references. Use 72 DPI for SVG export to keep the internal drawing scale and viewBox aligned; use higher DPI for the raster PNG. Graphviz is only a documentation tool here, not an added VisionGuard runtime dependency.

Example (optional, for a machine with Graphviz installed):

```powershell
dot -Tsvg -Gdpi=72 ".\docs\diagrams\01-system-architecture.dot" -o ".\docs\diagrams\01-system-architecture.svg"

dot -Tpng -Gdpi=216 ".\docs\diagrams\01-system-architecture.dot" -o ".\docs\diagrams\01-system-architecture.png"
```

The portfolio diagram package was rendered and visually checked against the inspected Day 8 source snapshot. No application runtime test or model evaluation was rerun for this documentation-only milestone.
