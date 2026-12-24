# VisionGuard AI — Day 2 Development Checkpoint

**Date:** 24 December 2026  
**Milestone:** PPE model training, optimization, evaluation and model selection  
**Status:** Model development and evaluation completed; repository checkpoint pending local commit.

## Development environment

- Windows 11, Visual Studio Code, Python 3.12.10
- NVIDIA GeForce RTX 5050 Laptop GPU (8,124 MiB reported)
- PyTorch 2.12.0+cu130, Ultralytics 8.4.254
- Model architecture: YOLO11n, 2,598,023 parameters (fused summary)
- Project: `C:/my proj/VisionGuard-AI`

## Dataset

Five target classes: Person, helmet, vest, no_helmet, no_vest.

Original processed dataset: 638 training images (4,627 annotations), 160 validation images (1,158 annotations), and 202 test images (1,430 annotations).

Dataset preparation included class remapping, bounding-box checks, grouped splitting of identified duplicate candidates, and preservation of source attribution.

Additional experiments:

- V2-B: training-only targeted oversampling (372 repeated image entries; 1,010 total training entries). No new unique images.
- V2-C: selected violation-bearing training images from Roboflow Construction Site Safety v30. Added 279 no_helmet and 369 no_vest annotations; 16 near-duplicate candidates excluded. Validation and test sets remained unchanged. The combined training dataset contains 6,013 annotations. Cross-dataset label semantics and scene-level independence remain limitations to investigate.

Sources:

- Ultralytics Construction-PPE, November 2026, CC BY 4.0: https://docs.ultralytics.com/datasets/detect/construction-ppe
- Roboflow Universe Projects, Construction Site Safety v30, CC BY 4.0: https://universe.roboflow.com/roboflow-universe-projects/construction-site-safety/dataset/30

## Experiments

- V1: 50 epochs, 640 image size, batch 8, AdamW, initial learning rate 0.001.
- V1 960: evaluation at higher resolution without retraining.
- V2-A: fine-tuning from V1 best weights for 30 epochs, 960 image size, batch 4, AdamW, initial learning rate 0.0005.
- V2-B: same starting checkpoint and fine-tuning configuration as V2-A, using oversampled data.
- V2-C: same starting checkpoint and fine-tuning configuration as V2-A, using the expanded dataset.

The experiments have different training iteration counts where dataset sizes differ; they are practical comparisons, not a perfectly controlled ablation of single factors.

## Validation results (%)

| Metric | V1 (640) | V1 (960) | V2-A | V2-B | V2-C |
|---|---:|---:|---:|---:|---:|
| Precision | 90.9 | 92.3 | 89.7 | 90.1 | 89.5 |
| Recall | 71.6 | 75.5 | 78.6 | 77.4 | 76.7 |
| mAP50 | 76.1 | 81.9 | 82.5 | 82.5 | 81.8 |
| mAP50–95 | 57.7 | 57.8 | 61.3 | 61.3 | 61.0 |
| No helmet recall | 45.3 | 48.4 | 56.2 | 56.3 | 55.5 |
| No helmet mAP50 | 47.1 | 56.1 | 59.6 | 60.0 | 57.5 |
| No vest recall | 62.8 | 65.0 | 66.7 | 65.1 | 64.0 |
| No vest mAP50 | 66.5 | 73.3 | 72.9 | 72.1 | 72.3 |

Selected model: **V2-A**, based on validation performance, especially overall recall and missing-vest recall.

## Final test comparison (%)

Evaluated on the same original 202-image test split, using batch 2.

| Metric | V1 at 640 | V2-A at 960 | Change (percentage points) |
|---|---:|---:|---:|
| Precision | 90.8 | 90.7 | -0.1 |
| Recall | 76.9 | 82.5 | +5.6 |
| mAP50 | 81.8 | 87.0 | +5.2 |
| mAP50–95 | 60.6 | 64.2 | +3.6 |
| No helmet recall | 59.5 | 68.7 | +9.2 |
| No helmet mAP50 | 66.2 | 75.7 | +9.5 |
| No vest recall | 67.9 | 71.0 | +3.1 |
| No vest mAP50 | 72.3 | 78.5 | +6.2 |

### Per-class test mAP50 (%)

| Class | Test instances | V1 | V2-A |
|---|---:|---:|---:|
| Person | 483 | 93.5 | 96.3 |
| Helmet | 296 | 84.1 | 89.1 |
| Vest | 341 | 92.9 | 95.3 |
| No helmet | 179 | 66.2 | 75.7 |
| No vest | 131 | 72.3 | 78.5 |

Inference time reported in these specific batch-2 test runs: V1 4.2 ms/image; V2-A 5.9 ms/image. These are not end-to-end live camera FPS measurements.

## Selected checkpoint

- Source: `runs/detect/ppe_v2a_960/weights/best.pt`
- Recommended deployment-development copy: `models/ppe_v2a_960_best.pt`
- Preferred image size: 960
- Class order: Person, helmet, vest, no_helmet, no_vest

## Conclusions and limitations

Increasing image resolution and fine-tuning improved the overall detector and violation classes. Oversampling and external-data expansion did not outperform V2-A on the original validation split. This does not establish that external data cannot improve performance in other environments.

The test set had already been examined earlier in development; a fresh independent real-world holdout is needed for unbiased final assessment. The comparison combines fine-tuning with higher inference resolution. Missing PPE recall remains insufficient for stand-alone safety enforcement. The prototype should support, not replace, human oversight.

## Day 3 plan

1. Load the selected checkpoint and implement real-time webcam/video inference.
2. Display labeled PPE detections, confidence and FPS.
3. Begin worker tracking and PPE-to-person association.
4. Introduce safe, unsafe and uncertain states; do not infer safety from a missing detection.
5. Prepare incident logging and alert logic for subsequent milestones.
