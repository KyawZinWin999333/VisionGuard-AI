<p align="center">
  <img src="frontend/public/visionguard-logo.svg" alt="VisionGuard AI shield and eye logo" width="88">
</p>

<h1 align="center">VisionGuard AI</h1>

<p align="center"><strong>Real-time workplace safety monitoring and PPE compliance decision support</strong></p>

<p align="center">
  See risks. Support safer decisions. Protect people.
</p>

<p align="center">
  YOLO11n · PyTorch CUDA · ByteTrack · FastAPI · React · SQLite
</p>

**Status:** Functional, locally deployed MVP · Windows 11 / NVIDIA GPU · Human review required

VisionGuard AI is an end-to-end computer vision engineering project that detects people and personal protective equipment (PPE), associates equipment evidence with tracked workers, evaluates that evidence over time, and surfaces potential safety incidents through a responsive web dashboard.

Developed by **Kyaw Zin Win**, a final-year Computer Science student at Albukhary International University, Malaysia, the project covers the full path from dataset preparation and custom model training to GPU inference, backend persistence, frontend integration, testing and local deployment.

> **Scope:** A research and portfolio prototype, not a certified occupational safety system. The system supports human decisions; its outputs do not prove real-world compliance, prevent incidents by themselves or replace qualified supervision.

## Engineering results at a glance

| 87.0% mAP@50 | 82.5% recall | 27.427 FPS | 58 + 17 |
| :---: | :---: | :---: | :---: |
| Selected detector, reported test split | Selected detector, reported test split | Extended video pipeline test at 960 px | Backend tests and subtests reported passed |

The model metrics, recorded pipeline throughput and test counts describe different aspects of the system. They are not interchangeable measures of workplace safety performance. See [Model development and evaluation](#model-development-and-evaluation) and [Testing and performance](#testing-and-performance) for conditions and limitations.

**Explore:** [Watch the demo (2:36)](https://youtu.be/fn5oBB4Hs-s) · [Features](#key-features) · [Architecture](#system-architecture) · [Evaluation](#model-development-and-evaluation) · [Dashboard](#dashboard) · [Run locally](#run-locally-on-windows) · [Limitations](#limitations-and-release-scope)

## Problem and approach

A frame-by-frame detector can identify safety helmets and high-visibility vests, but a raw bounding box does not establish which worker owns the equipment, whether missing equipment was actually observed, or whether an apparent violation persisted long enough to warrant review. Manual monitoring can also be difficult to sustain over long video sessions.

VisionGuard AI combines object detection, temporary worker tracking, spatial association and a temporal state engine. It records potential incidents and presents supporting information for a human operator instead of treating every individual detection as a confirmed workplace violation.

## Key features

| Capability | Implemented behavior |
| --- | --- |
| GPU-accelerated inference | Custom YOLO11n V2-A detector; 640 px and 960 px inference sizes, with 960 px as the configured default. |
| Live monitoring | Local webcam or authorized video source, annotated JPEG/MJPEG feed, processing statistics and start/stop controls. |
| Worker tracking | ByteTrack assigns temporary tracking IDs to person detections within a session. |
| PPE evidence association | Geometry-based head/torso association, rejection of ambiguous matches, and separate positive, negative, unknown and conflicting evidence. |
| Temporal compliance | Missing-evidence confirmation, recovery confirmation, continuity checks, cooldown and stale-track handling. |
| Incident management | Persisted potential incidents, lifecycle status, available evidence metadata and independent human review. |
| Image analysis | Validated JPEG/PNG upload, GPU detection and detection timings; a single image does not create a temporal incident. |
| Safety analytics and history | Database-backed aggregate counts, trends, incident categories and monitoring session details. |
| Responsive dashboard | Eight pages, desktop/tablet/mobile layouts and an adjustable navigation sidebar. |
| Local deployment | One FastAPI server hosts the compiled dashboard and versioned APIs on IPv4 loopback. |

## System architecture

**[Explore the complete architecture guide — eight source-backed engineering diagrams](docs/ARCHITECTURE.md).**

```mermaid
flowchart TB
    Browser["React dashboard"]
    API["FastAPI · /api/v1"]
    Image["Image upload validation"]
    Live["Live monitoring manager"]
    Capture["OpenCV capture · webcam or local video"]
    Detector["YOLO11n V2-A · CUDA"]
    Tracker["ByteTrack · person tracks"]
    Association["Spatial PPE evidence association"]
    Temporal["Temporal compliance engine"]
    Annotation["Annotated frames · JPEG"]
    Store["SQLAlchemy repositories and persistence"]
    DB[("SQLite")]
    Browser <-->|"REST / MJPEG"| API
    API --> Image
    API --> Live
    Image --> Detector
    Live --> Capture
    Capture --> Detector
    Detector --> Tracker
    Tracker --> Association
    Association --> Temporal
    Temporal --> Store
    Temporal --> Annotation
    Annotation --> Live
    API <-->|"Queries and reviews"| Store
    Store <--> DB
    Detector -.->|"Single-image detections"| Image
```

The live monitoring path executes capture, detection, tracking, association, temporal evaluation, persistence and visualization. The single-image path returns detections and timings without creating a temporal incident. The diagram is a logical component view; the deployed system uses one backend process rather than separate microservices.

### AI inference and decision pipeline

1. **Capture or decode:** OpenCV reads local video/webcam frames; the image endpoint separately validates uploaded image bytes.
2. **Detect:** The selected YOLO model produces five-class bounding boxes and confidence scores on CUDA.
3. **Track:** ByteTrack associates person detections between frames. A track ID is not a person's identity.
4. **Associate:** The association service uses box containment, horizontal alignment and expected head/torso regions. Low-confidence and ambiguous matches can be rejected. No detection is not equivalent to missing PPE.
5. **Evaluate:** The temporal engine accumulates category-specific evidence using webcam monotonic time or video media timestamps, not an assumption of constant processing FPS.
6. **Persist and display:** Monitoring information, incident changes and statistics are recorded through SQLAlchemy. The browser displays annotated frames, worker observations and session information.
7. **Review:** An operator can independently confirm or dismiss a recorded incident or return its review status to pending.

### Temporal engineering defaults

| Parameter | Default |
| --- | ---: |
| Missing-evidence confirmation | 2.0 s |
| Recovery confirmation | 1.0 s |
| Incident cooldown | 10.0 s |
| Stale-worker timeout | 5.0 s |
| Maximum evidence gap | 0.5 s |

These values come from [the temporal configuration](visionguard/compliance_config.py). They are engineering defaults, not validated occupational safety thresholds. Unknown or conflicting evidence interrupts evidence continuity; loss of tracking or ending a session does not establish recovery.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Computer vision | Ultralytics YOLO11n, OpenCV, ByteTrack |
| AI / GPU | Python 3.12.10, PyTorch 2.12.0+cu130, Torchvision 0.27.0+cu130, CUDA 13.0 |
| API | FastAPI, Uvicorn, Pydantic |
| Data | SQLite, SQLAlchemy, Alembic |
| Web interface | React, TypeScript, Vite, Tailwind CSS, Axios, Recharts, Lucide |
| Testing and tooling | pytest, TypeScript, ESLint, PowerShell, Git |

**Tested development hardware:** Intel Core i7-14700HX, NVIDIA GeForce RTX 5050 Laptop GPU (8 GB VRAM), 16 GB RAM, Windows 11.

## Model development and evaluation

### Dataset and selected model

The primary processed dataset contains 1,000 images, split into 638 training, 160 validation and 202 test images. Preparation included class remapping, bounding-box checks, grouped splitting of identified duplicate candidates and attribution tracking.

The development experiments included V1 training, higher-resolution evaluation, V2-A fine-tuning, V2-B targeted oversampling and V2-C external training-data expansion. V2-A was selected using validation performance, especially overall recall and missing-vest recall. Oversampling and external expansion did not outperform V2-A on the original validation split.

The selected checkpoint is a YOLO11n detector fine-tuned from V1 weights for 30 epochs at 960 px using batch size 4, AdamW and an initial learning rate of 0.0005.

| Class ID | Model label | Meaning |
| ---: | --- | --- |
| 0 | `Person` | Person |
| 1 | `helmet` | Safety helmet |
| 2 | `vest` | Safety vest |
| 3 | `no_helmet` | Observed missing helmet |
| 4 | `no_vest` | Observed missing vest |

### Reported paired test comparison

Same original 202-image test split (1,430 annotated instances), batch size 2. Reported values are rounded as in the Day 2 checkpoint.

| Metric | V1 · 640 px | V2-A · 960 px | Change (percentage points) |
| --- | ---: | ---: | ---: |
| Precision | 90.8% | 90.7% | −0.1 |
| Recall | 76.9% | 82.5% | +5.6 |
| mAP@50 | 81.8% | 87.0% | +5.2 |
| mAP@50–95 | 60.6% | 64.2% | +3.6 |
| No-helmet recall | 59.5% | 68.7% | +9.2 |
| No-vest recall | 67.9% | 71.0% | +3.1 |

### Per-class test mAP@50

| Class | Instances | V1 | V2-A |
| --- | ---: | ---: | ---: |
| Person | 483 | 93.5% | 96.3% |
| Helmet | 296 | 84.1% | 89.1% |
| Vest | 341 | 92.9% | 95.3% |
| No helmet | 179 | 66.2% | 75.7% |
| No vest | 131 | 72.3% | 78.5% |

The comparison combines fine-tuning and a larger inference resolution; it is not a controlled single-factor ablation. The original test split was examined during development, so an untouched independent real-world holdout is still required. Missing-PPE recall is a detector metric, not an incident detection rate.

Reported batch-2 inference timings were 4.2 ms/image for V1 and 5.9 ms/image for V2-A. These are not end-to-end webcam or video pipeline frame rates.

**Source:** [Day 2 model evaluation and selection checkpoint](reports/day2_checkpoint.md). The separately recorded standalone [V1 evaluation artifact](reports/ppe_v1/test_evaluation.json) uses slightly different reported baseline values and is not substituted into the paired comparison.

## Dashboard

The React dashboard contains eight application pages.

| Page | Route | Purpose |
| --- | --- | --- |
| Safety Overview | `/` | Summary, KPIs and monitoring entry points |
| Live Monitoring | `/monitoring` | Local sources, annotated video feed, live observations and controls |
| AI Image Analysis | `/image-analysis` | Upload an image and inspect detections |
| Incident Management | `/incidents` | Filter incidents, view evidence and record human review |
| Monitoring History | `/history` | Explore persisted sessions, outcomes and statistics |
| Safety Analytics | `/analytics` | Aggregate incident counts, trends and categories |
| AI Model Performance | `/model` | Recorded evaluation, benchmark evidence and current model metadata |
| System Settings | `/settings` | System information, monitoring defaults and local configuration |

### Application screenshots

Captured from the running local production application using demonstration media and persisted demonstration records.

![VisionGuard AI Safety Overview](docs/screenshots/01-safety-overview.png)

![VisionGuard AI Live Monitoring](docs/screenshots/02-live-monitoring.png)

**[View all eight dashboard screenshots](docs/SCREENSHOTS.md)** - includes AI image analysis, incident management, monitoring history, safety analytics, model performance, and system settings.

The screenshots illustrate a local decision-support prototype; potential incidents require human review. Repeated worker-frame observations are not counts of unique individuals.

### Demonstration video

[![Watch VisionGuard AI on YouTube. The dashboard detects a person, a helmet and a safety vest.](https://i.ytimg.com/vi/fn5oBB4Hs-s/maxresdefault.jpg)](https://youtu.be/fn5oBB4Hs-s)

**[Watch the 2:36 demo on YouTube](https://youtu.be/fn5oBB4Hs-s)**

The demo opens with two workers and one safety vest. See how VisionGuard AI matches equipment to each worker and checks for two seconds of consistent evidence before flagging a potential incident for human review.

[Worker tracking (0:27)](https://youtu.be/fn5oBB4Hs-s?t=27) · [Incident review (1:04)](https://youtu.be/fn5oBB4Hs-s?t=64) · [Model evaluation (1:32)](https://youtu.be/fn5oBB4Hs-s?t=92)

## API overview

The versioned backend has 19 documented operations. Interactive OpenAPI documentation is available locally at `http://127.0.0.1:8000/docs` while the backend is running.

| Domain | Operations | Purpose |
| --- | ---: | --- |
| System | 2 | Health and model metadata |
| Sessions | 4 | List, create, inspect and terminate monitoring session records |
| Incidents | 3 | List, inspect and update human review |
| Analytics | 3 | Summary, trends and category distribution |
| Image detection | 1 | Single-image PPE inference |
| Live monitoring | 6 | Source list, status, start, stop, snapshot and MJPEG stream |

Examples: `GET /api/v1/health`, `POST /api/v1/detection/image`, `GET /api/v1/analytics/summary`, and `PATCH /api/v1/incidents/{incident_id}/review`.

## Run locally on Windows

The supported deployment is a **single-user local demonstration on a trusted Windows machine**, bound to `127.0.0.1:8000`. Do not expose the application or camera stream through LAN binding, tunnels, public hosting or a reverse proxy.

### Prerequisites

- Windows 11, Git, Python 3.12.10, and a Node.js/npm version compatible with the frontend lockfile.
- A CUDA-capable NVIDIA GPU and compatible installed driver. The verified baseline uses CUDA 13.0 wheels; the detector requires CUDA.
- Legitimate access to the exact selected checkpoint. Trained weights and datasets are not supplied for redistribution.
- An approved local database with the Alembic migration applied, plus optional authorized webcam or video sources.

### Existing validated checkout

Use the existing environment instead of reinstalling or upgrading its dependencies.

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
.\scripts\build_visionguard.ps1
.\scripts\start_visionguard.ps1 -DatabasePath ".\data\visionguard.db"
```

Use the existing database only if it is the intended approved database; monitoring may create or update session and incident records. For portfolio capture, a separate demonstration database is recommended.

Open `http://127.0.0.1:8000` in the browser. The compiled frontend is served by FastAPI; a separate Vite server is not needed in this mode.

### Fresh environment (baseline reproduction)

The following is a baseline reproduction procedure, not a certified fresh-install result or dependency-security clearance. Review [deployment](docs/DEPLOYMENT.md), [security](docs/SECURITY.md) and [third-party licensing](docs/THIRD_PARTY_LICENSES.md) before proceeding. Do not change an already validated environment.

```powershell
git clone https://github.com/KyawZinWin999333/VisionGuard-AI.git
cd VisionGuard-AI

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Obtain matching wheels only from the official PyTorch package index.
python -m pip install --index-url https://download.pytorch.org/whl/cu130 "torch==2.12.0+cu130" "torchvision==0.27.0+cu130"
python -m pip install -r requirements-ai-lock.txt
python -m pip install -r requirements-backend.txt
python -m pip check
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"

cd frontend
npm ci
cd ..

.\scripts\build_visionguard.ps1
```

If the documented versions or wheels are unavailable, stop and reconcile the source and compatible dependencies; do not blindly upgrade or disable Windows security protections.

The approved local model must be located at `models/ppe_v2a_960_best.pt`. Verify the file independently before use:

```powershell
Get-FileHash ".\models\ppe_v2a_960_best.pt" -Algorithm SHA256
```

Documented SHA-256 (also checked by the production launcher):

```text
E539A255C6B900F397CA6D2322A05D31129758FD64D7D7F98ABEB9635898379D
```

For a **new, isolated database**, create the directory and migrate the new file only. Do not overwrite an existing database:

```powershell
New-Item -ItemType Directory -Path ".\data" -Force | Out-Null
if (Test-Path ".\data\new_local.db") {
    throw "Choose a new database path or explicitly approve the existing file."
}
$env:VISIONGUARD_DATABASE_URL = "sqlite:///./data/new_local.db"
python -m alembic upgrade head
.\scripts\start_visionguard.ps1 -DatabasePath ".\data\new_local.db"
```

In a separate PowerShell terminal, verify the running service:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/health"
```

Stop monitoring using the dashboard, verify persistence, and then press Ctrl+C in the backend terminal to shut down. The launcher verifies model integrity, database integrity and migration revision before startup.

For detailed prerequisites, development mode and troubleshooting, see [Windows deployment](docs/DEPLOYMENT.md).

## Testing and performance

The following results are recorded by the project during development; they are not a claim that every possible configuration or production scenario has been validated.

| Verification | Recorded result | Evidence |
| --- | --- | --- |
| Backend regression | 58 tests + 17 subtests passed | [Day 8 checkpoint](reports/day8_checkpoint.md) |
| Frontend lint and compiled production build | Passed | [Day 8 checkpoint](reports/day8_checkpoint.md) |
| API compatibility / dashboard routes | 19 operations / 8 HTTP routes | [Day 8 deployment report](reports/day8_deployment_report.md) |
| Manual browser checks | User-confirmed pass | [Day 8 checkpoint](reports/day8_checkpoint.md) |
| Responsive checks | 24/24 passed | [Day 7 QA checkpoint](reports/day7_checkpoint.md) |
| Consecutive monitoring cycles | 10/10 passed (5 webcam, 5 video) | [Day 7 performance report](reports/day7_performance_report.json) |
| Extended video test | 16,456 frames in 600.004 s; 27.427 pipeline FPS | [Day 7 performance report](reports/day7_performance_report.json) |

The extended video test repeated the same video fixture and used the selected 960 px model. It does not prove equivalent performance on every camera, scene or GPU, or prove the absence of memory leaks. Worker-frame observations count repeated per-frame observations, not unique people; track IDs can be lost and reassigned.

The Day 8 retest also records successful production image analysis, video monitoring and streaming, session persistence, and original database/model integrity checks. The available Day 8 checkpoint records manual browser validation as user-confirmed; unrestricted public release remains unapproved.

Regression test source is under [tests](tests/). Use a disposable QA database, as described in [SECURITY.md](docs/SECURITY.md), rather than testing against operational records.

## Repository structure

```text
VisionGuard-AI/
├── visionguard/              # Detection, tracking, association and temporal logic
├── backend/                  # FastAPI, services, repositories, ORM and schemas
├── frontend/                 # React/TypeScript dashboard
├── migrations/               # Alembic database schema migrations
├── scripts/                  # Training, evaluation, verification and Windows launchers
├── tests/                    # Automated backend regression tests
├── reports/                  # Development, evaluation and QA evidence
├── docs/                     # Deployment, security and licensing guidance
├── requirements-ai-lock.txt  # Validated AI dependency baseline
└── requirements-backend.txt  # Backend dependency baseline
```

Local `models/`, `data/`, authorized test media, the virtual environment and build outputs are intentionally not part of this distribution.

## Documentation

- [System architecture and engineering diagrams](docs/ARCHITECTURE.md)

- [Windows local deployment](docs/DEPLOYMENT.md)
- [Security and privacy](docs/SECURITY.md)
- [Third-party licensing review](docs/THIRD_PARTY_LICENSES.md)
- [Model evaluation and selection](reports/day2_checkpoint.md)
- [System integration and QA](reports/day7_qa_report.md)
- [Day 8 deployment checkpoint](reports/day8_checkpoint.md)

## Limitations and release scope

- This is a prototype for decision support. Detection can fail with occlusion, lighting changes, camera positioning, small PPE objects, unfamiliar scenes and domain shift.
- Tracking and spatial association are approximate. Temporary tracking IDs do not represent persistent identities; ambiguous evidence is not treated as proven compliance.
- An independent real-world holdout and operational evaluation are needed before any safety-critical trial. The recorded missing-PPE recall is insufficient for stand-alone enforcement.
- The system currently covers people, helmets and safety vests; it does not provide comprehensive occupational hazard detection.
- Deployment is intentionally local, single-user and single-process. No application authentication, role-based authorization or TLS has been implemented for public use.
- The Day 8 security report records unresolved Python dependency advisories. Do not infer security clearance from successful smoke tests or the npm audit result.
- No automated retention policy or application-level database encryption was established. Use authorized footage and an isolated demo database; do not publish personal records, raw media, private logs or credentials.
- Dataset attribution, third-party obligations and permission to redistribute model weights require further review. No public operational release is implied by this repository.

### Future enhancements

- Collect an independently held-out, diverse dataset and evaluate robustness across camera angles, lighting, crowds and PPE types.
- Improve detection label placement and tracking/association reliability in crowded scenes.
- Add calibration and operational incident-level evaluation against human-reviewed ground truth.
- Complete privacy, dependency and licensing reviews; establish retention and access controls.
- Evaluate authentication, authorization, TLS and deployment hardening before considering any broader release.

## Licensing and attribution

The source code uses third-party AI and software dependencies. The project records a CC BY 4.0 notice for the primary Construction-PPE dataset and a secondary Roboflow dataset used in an experimental training branch; the exact source/version, attribution and redistribution permissions remain under review. Do not assume that a dataset notice establishes rights over every image or trained checkpoint.

No final repository-wide license or permission to redistribute trained weights is asserted here. Review [third-party licensing considerations](docs/THIRD_PARTY_LICENSES.md) and [security guidance](docs/SECURITY.md) before reuse, redistribution or deployment beyond the local prototype.

## Author

**Kyaw Zin Win**  
Final-year Bachelor of Computer Science student  
Albukhary International University, Malaysia

Focus: AI engineering, computer vision and full-stack software engineering.

[GitHub profile](https://github.com/KyawZinWin999333) · [Project repository](https://github.com/KyawZinWin999333/VisionGuard-AI)

---

VisionGuard AI — an independent engineering portfolio project demonstrating the journey from trained AI models to a tested, integrated decision-support application.
