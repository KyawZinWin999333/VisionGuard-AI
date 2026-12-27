# VisionGuard AI — Application Screenshots

[Back to project README](../README.md)

These eight screenshots were captured from the running local production application on 28 December 2026 (Malaysia time), using demonstration videos and a still image. Each is an original 1920 × 1200 application viewport, not a mockup.

## Demonstration context

The final capture used five recorded monitoring sessions: four completed and one failed. The failed session is retained in history rather than omitted. The demonstration included 1,304 processed frames, 2,731 worker-frame observations, two potential incident records and an aggregate pipeline throughput of 12.148 FPS. The two potential incident records arose from repeated runs of the same demonstration video; they are not evidence of two independent real-world safety events. Worker-frame observations are repeated observations across frames, not a count of distinct workers. Performance is workload-dependent; this demonstration throughput is not the model's detection accuracy or the separately measured extended stability benchmark.

This is a local decision-support prototype. AI-generated incidents are potential violations requiring human review, not certified safety findings.

## 1. Safety Overview

A consolidated view of persisted monitoring activity, potential incidents, PPE evidence distribution, and model status.

![Safety Overview displaying the recorded demonstration totals and PPE evidence distribution](screenshots/01-safety-overview.png)

## 2. Live Monitoring

A running video monitoring session with the annotated MJPEG feed, tracking, PPE evidence, live counters and a potential incident. The visible counters are point-in-time values, not the final session or overall benchmark.

![Live Monitoring with annotated worker detections, monitoring configuration, and a potential incident](screenshots/02-live-monitoring.png)

## 3. AI Image Analysis

An uploaded demonstration image processed at the selected inference resolution and confidence threshold, with person, helmet and safety-vest detections. Single-image predictions are distinct from temporal incident decisions.

![AI Image Analysis with annotated person, helmet, and safety vest predictions](screenshots/03-ai-image-analysis.png)

## 4. Incident Management

Persisted potential incidents with filtering, incident details and independent human-review status. The displayed incidents are pending review; the AI lifecycle and human review are separate.

![Incident Management displaying two potential incident records with pending human review](screenshots/04-incident-management.png)

## 5. Monitoring History

Recorded session history with sources, lifecycle status, start timestamps, inference settings and end reasons, including the recorded failed session.

![Monitoring History including four completed sessions and one failed session](screenshots/05-monitoring-history.png)

## 6. Safety Analytics

Database-backed incident trends, category counts, session-status distribution and pending-review counts. These totals reflect demonstration activity, not real workplace safety rates.

![Safety Analytics showing demonstration incident trends and monitoring session statuses](screenshots/06-safety-analytics.png)

## 7. AI Model Performance

The model-performance dashboard presents selected model configuration, recorded detection evaluation results and model comparisons. Detection metrics such as precision, recall and mAP are separate from full-pipeline throughput.

![AI Model Performance showing selected YOLO11n V2-A configuration and detection evaluation](screenshots/07-ai-model-performance.png)

## 8. System Settings

Local monitoring defaults and read-only backend diagnostics, including health, model availability, source availability and controller state.

![System Settings displaying monitoring defaults and responding backend diagnostics](screenshots/08-system-settings.png)
