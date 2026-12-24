
# VisionGuard AI — Day 3 Development Checkpoint

**Date:** 24 December 2026  
**Milestone:** Real-Time PPE Detection Engine  
**Status:** Technical objectives completed

## 1. Development Environment

- Windows 11
- Python 3.12.10
- PyTorch 2.12.0+cu130
- Torchvision 0.27.0+cu130
- Ultralytics 8.4.254
- OpenCV 5.1.0
- LAP 0.5.13
- NVIDIA RTX 5050 Laptop GPU, 8 GB VRAM

## 2. Model Verification

- Official model: YOLO11n V2-A
- Weights: models/ppe_v2a_960_best.pt
- Original and deployment model SHA256 hashes matched.
- Five-class mapping validated.
- CUDA inference verified on cuda:0.
- Day 2 repository commit 7792044 verified locally
  and synchronized with origin/main.
- No model retraining performed.

Class mapping:

0. Person
1. helmet
2. vest
3. no_helmet
4. no_vest

## 3. Application Development

Implemented modular components:

- visionguard/detection.py
- visionguard/visualization.py
- visionguard/tracking.py
- visionguard/tracking_visualization.py
- visionguard/association.py
- visionguard/association_visualization.py

The inference service is independent of media handling,
tracking, API routes, databases and compliance decisions.

Implemented image, video, webcam, tracking, benchmarking
and integrated PPE monitoring scripts.

## 4. Detection Performance

### 1080p Video Detection

- Run 1: 26.69 FPS; mean inference 7.62 ms
- Run 2: 29.17 FPS; mean inference 7.30 ms
- 150 frames per run
- Source FPS: 23.98
- Inference resolution: 960

### 4K Video Detection

- Landscape: 14.88 FPS
- Portrait: 13.37 FPS

### Live Webcam Detection

- Camera resolution: 1280 x 720
- 960 inference, two 300-frame tests:
  - 26.39 and 26.41 pipeline FPS
  - 7.28 and 7.08 ms average inference
- Extended test:
  - 2,017 frames
  - 68.80 seconds
  - 29.32 average pipeline FPS

## 5. Controlled Performance Benchmark

Same source video and model weights.

Configuration:

- 20 warm-up frames
- 150 measured frames per repetition
- 3 repetitions per resolution
- 900 total measured frames
- Confidence threshold: 0.25

| Metric | 640 | 960 |
|---|---:|---:|
| Mean inference (ms) | 8.497 | 8.484 |
| P95 inference (ms) | 14.418 | 13.553 |
| Mean service latency (ms) | 12.313 | 12.627 |
| Pipeline FPS | 53.674 | 54.568 |
| Peak allocated memory (MiB) | 75.925 | 105.303 |
| Peak reserved memory (MiB) | 98 | 146 |

Benchmark excludes display and video encoding.

The measured throughput difference is small relative to
run-to-run variation. No new labeled accuracy comparison
was conducted at 640.

GPU memory figures represent PyTorch allocator statistics,
not total device-wide VRAM consumption.

Selected development inference resolution: 960.

## 6. ByteTrack Person Tracking

- Person-only tracking implemented.
- Persistent tracking IDs across frames verified
  in synthetic tests and real-video demonstrations.
- Empty-frame handling and tracker reset tested.
- Lower-confidence person candidates retained
  for tracking recovery.
- One detector inference per frame.

1080p tracking test:

- 150 frames
- 2 unique track IDs
- Maximum simultaneous tracks: 2
- Pipeline FPS: 24.21

4K tracking test:

- 150 frames
- 2 unique track IDs
- Pipeline FPS: 11.45

Tracking IDs are temporary identifiers, not verified
individual identities.

## 7. Worker-Level PPE Association

Geometric association implemented using:

- PPE center-point containment
- Intersection relative to PPE bounding-box area
- Approximate head and torso regions
- Candidate ambiguity rejection

Supported evidence states:

- present_evidence
- missing_evidence
- unknown
- conflicting_evidence

No safety violation is automatically inferred from an
undetected helmet or vest.

Association thresholds are preliminary heuristics and
require further validation.

## 8. Integrated Video Monitoring

- 150 frames processed
- 2 unique tracking IDs
- 272 worker-frame observations
- Monitoring throughput: 23.031 FPS

Helmet observations:

- Present evidence: 150
- Missing evidence: 7
- Unknown: 113
- Conflicting evidence: 2

Vest observations:

- Present evidence: 265
- Unknown: 7

Unassigned PPE detections: 17.

## 9. Integrated Live Webcam Monitoring

- Camera resolution: 1280 x 720
- Model inference resolution: 960
- Frames processed: 300
- Monitoring duration: 11.355 seconds
- Pipeline FPS: 26.421
- Unique tracking IDs: 2
- Worker-frame observations: 577

Helmet observations:

- Missing evidence: 496
- Unknown: 81

Vest observations:

- Present evidence: 300
- Missing evidence: 185
- Unknown: 92

No confirmed safety incidents were produced.

Webcam footage was not recorded by the integrated
monitoring script.

## 10. Testing and Validation

- Model loading and CUDA verification: passed
- Detection service test: passed
- Image and video detection: passed
- Webcam detection: passed
- Synthetic person tracking test: passed
- PPE association tests: passed
- Integrated video and webcam monitoring: passed
- Python dependency check: no broken requirements found

## 11. Development Configuration

- Model: YOLO11n V2-A
- Default inference resolution: 960 x 960
- Initial PPE evidence threshold: 0.25
- Lower detection threshold during tracking: 0.10
- Recommended MVP camera input: 720p or 1080p

## 12. Known Limitations

- Frame-level evidence only; no temporal compliance.
- Low-confidence detections can produce false positives.
- Unknown and conflicting PPE evidence still occur.
- Worker tracking may experience identity switches.
- Association heuristics require real-world validation.
- 4K media processing has substantially lower throughput.
- No formal real-world tracking or association accuracy
  dataset has been evaluated.
- The system must not replace human safety oversight.

## 13. Reproducibility

Benchmark and monitoring JSON reports are retained.

Local downloaded videos, generated video outputs,
datasets, model weights and virtual environments remain
excluded from Git according to repository policy.

LAP 0.5.13 added to the dependency lock file.

## 14. Day 4 Objectives

- Implement temporal worker-level compliance logic.
- Track evidence across consecutive frames.
- Preserve uncertain and conflicting observations.
- Reduce transient false violation alerts.
- Implement violation lifecycle and recovery logic.
- Prepare structured incident records.
- Test compliance behavior under occlusion and
  fluctuating detection confidence.
