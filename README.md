# VisionGuard AI

Intelligent Real-Time Workplace Safety Monitoring System

**See Risks. Prevent Incidents. Protect People.**

## Project Overview

VisionGuard AI is an AI-powered workplace safety monitoring prototype designed to detect personal protective equipment (PPE) and identify potential safety violations using computer vision.

## Technology Stack

- Python 3.12
- PyTorch with CUDA
- Ultralytics YOLO11
- OpenCV
- FastAPI (planned)
- React and TypeScript (planned)
- PostgreSQL (planned)

## Development Environment

- Windows 11
- NVIDIA GeForce RTX 5050 Laptop GPU
- PyTorch 2.12.0+cu130
- Torchvision 0.27.0+cu130
- Ultralytics 8.4.254
- OpenCV 5.1.0

## Development Progress

- [x] Python environment setup
- [x] CUDA GPU computation verification
- [x] Pretrained YOLO11n inference test
- [ ] PPE dataset preparation
- [ ] Custom model training
- [ ] Model evaluation
- [ ] Safety compliance engine
- [ ] Backend development
- [ ] Frontend development
- [ ] Testing and deployment

## Initial Inference Test

The pretrained YOLO11n model successfully detected four people and one bus, with a reported inference time of 6.0 ms on a single sample image.

This is an initial smoke test, not a formal model performance benchmark.

## Disclaimer

This project is a workplace safety decision-support prototype, not a certified safety system or replacement for human supervision.

## Developer

Kyaw Zin Win
Bachelor of Computer Science
Albukhary International University

## VisionGuard PPE Model V1

Custom-trained YOLO11n model for construction PPE detection.

### Supported Classes

- Person
- Helmet
- Safety vest
- Missing helmet
- Missing safety vest

### Dataset

- Source: Ultralytics Construction-PPE, Ultralytics team
- License: CC BY 4.0
- Dataset: https://docs.ultralytics.com/datasets/detect/construction-ppe
- License URL: https://creativecommons.org/licenses/by/4.0/
- Changes: Class filtering, annotation correction and grouped dataset splitting
- Total images: 1,000
- Training: 638
- Validation: 160
- Testing: 202
- Epochs: 50

### Held-Out Test Results

| Metric | Result |
|---|---:|
| Precision | 90.55% |
| Recall | 76.86% |
| mAP@50 | 81.86% |
| mAP@50-95 | 60.48% |

### Current Status

Model training, held-out test evaluation and external image
inference completed successfully.

V1 is a research prototype. Further improvement is required
before operational workplace safety use.

