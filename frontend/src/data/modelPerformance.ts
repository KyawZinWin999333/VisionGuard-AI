// Curated evaluation snapshot from the supplied Day 2 checkpoint and Day 3 benchmark JSON reports.
// Values are stored at the precision reported by the original sources.
export const modelPerformance = {
  "modelFile": "ppe_v2a_960_best.pt",
  "evaluatedModel": "YOLO11n V2-A",
  "evaluationDate": "2026-12-24",
  "testImages": 202,
  "testInstances": 1430,
  "testBatch": 2,
  "validationImages": 160,
  "pairedMetrics": [
    {
      "label": "Precision",
      "baseline": 90.8,
      "selected": 90.7,
      "delta": -0.1
    },
    {
      "label": "Recall",
      "baseline": 76.9,
      "selected": 82.5,
      "delta": 5.6
    },
    {
      "label": "mAP50",
      "baseline": 81.8,
      "selected": 87.0,
      "delta": 5.2
    },
    {
      "label": "mAP50-95",
      "baseline": 60.6,
      "selected": 64.2,
      "delta": 3.6
    },
    {
      "label": "No helmet recall",
      "baseline": 59.5,
      "selected": 68.7,
      "delta": 9.2
    },
    {
      "label": "No helmet mAP50",
      "baseline": 66.2,
      "selected": 75.7,
      "delta": 9.5
    },
    {
      "label": "No vest recall",
      "baseline": 67.9,
      "selected": 71.0,
      "delta": 3.1
    },
    {
      "label": "No vest mAP50",
      "baseline": 72.3,
      "selected": 78.5,
      "delta": 6.2
    }
  ],
  "classMetrics": [
    {
      "label": "Person",
      "instances": 483,
      "baseline": 93.5,
      "selected": 96.3
    },
    {
      "label": "Helmet",
      "instances": 296,
      "baseline": 84.1,
      "selected": 89.1
    },
    {
      "label": "Vest",
      "instances": 341,
      "baseline": 92.9,
      "selected": 95.3
    },
    {
      "label": "No helmet",
      "instances": 179,
      "baseline": 66.2,
      "selected": 75.7
    },
    {
      "label": "No vest",
      "instances": 131,
      "baseline": 72.3,
      "selected": 78.5
    }
  ],
  "validationModels": [
    "V1 (640)",
    "V1 (960)",
    "V2-A",
    "V2-B",
    "V2-C"
  ],
  "validationMetrics": [
    {
      "label": "Precision",
      "values": [
        90.9,
        92.3,
        89.7,
        90.1,
        89.5
      ]
    },
    {
      "label": "Recall",
      "values": [
        71.6,
        75.5,
        78.6,
        77.4,
        76.7
      ]
    },
    {
      "label": "mAP50",
      "values": [
        76.1,
        81.9,
        82.5,
        82.5,
        81.8
      ]
    },
    {
      "label": "mAP50-95",
      "values": [
        57.7,
        57.8,
        61.3,
        61.3,
        61.0
      ]
    },
    {
      "label": "No helmet recall",
      "values": [
        45.3,
        48.4,
        56.2,
        56.3,
        55.5
      ]
    },
    {
      "label": "No helmet mAP50",
      "values": [
        47.1,
        56.1,
        59.6,
        60.0,
        57.5
      ]
    },
    {
      "label": "No vest recall",
      "values": [
        62.8,
        65.0,
        66.7,
        65.1,
        64.0
      ]
    },
    {
      "label": "No vest mAP50",
      "values": [
        66.5,
        73.3,
        72.9,
        72.1,
        72.3
      ]
    }
  ],
  "testBatchInferenceMs": {
    "baseline": 4.2,
    "selected": 5.9
  },
  "benchmarks": [
    {
      "model": "ppe_v2a_960_best.pt",
      "gpu": "NVIDIA GeForce RTX 5050 Laptop GPU",
      "pytorch": "2.12.0+cu130",
      "ultralytics": "8.4.254",
      "opencv": "5.1.0",
      "source": "worker_video.mp4",
      "imgsz": 640,
      "confidence_threshold": 0.25,
      "warmup_frames": 20,
      "repeats": 3,
      "total_measured_frames": 450,
      "inference_ms": {
        "mean": 8.497,
        "p95": 14.418
      },
      "service_ms": {
        "mean": 12.313,
        "p95": 19.302
      },
      "pipeline_ms": {
        "mean": 18.631,
        "p95": 27.526
      },
      "pipeline_fps": 53.674,
      "gpu_memory_mib": {
        "baseline_allocated": 52.269,
        "peak_allocated": 75.925,
        "peak_reserved": 98.0
      },
      "runs": [
        {
          "run": 1,
          "frames": 150,
          "pipeline_fps": 58.519,
          "inference_ms": {
            "mean": 7.888,
            "p95": 12.943
          },
          "service_ms": {
            "mean": 11.387,
            "p95": 18.077
          }
        },
        {
          "run": 2,
          "frames": 150,
          "pipeline_fps": 51.884,
          "inference_ms": {
            "mean": 8.89,
            "p95": 14.286
          },
          "service_ms": {
            "mean": 12.897,
            "p95": 19.006
          }
        },
        {
          "run": 3,
          "frames": 150,
          "pipeline_fps": 51.201,
          "inference_ms": {
            "mean": 8.714,
            "p95": 15.145
          },
          "service_ms": {
            "mean": 12.654,
            "p95": 20.143
          }
        }
      ]
    },
    {
      "model": "ppe_v2a_960_best.pt",
      "gpu": "NVIDIA GeForce RTX 5050 Laptop GPU",
      "pytorch": "2.12.0+cu130",
      "ultralytics": "8.4.254",
      "opencv": "5.1.0",
      "source": "worker_video.mp4",
      "imgsz": 960,
      "confidence_threshold": 0.25,
      "warmup_frames": 20,
      "repeats": 3,
      "total_measured_frames": 450,
      "inference_ms": {
        "mean": 8.484,
        "p95": 13.553
      },
      "service_ms": {
        "mean": 12.627,
        "p95": 18.915
      },
      "pipeline_ms": {
        "mean": 18.326,
        "p95": 24.671
      },
      "pipeline_fps": 54.568,
      "gpu_memory_mib": {
        "baseline_allocated": 52.389,
        "peak_allocated": 105.303,
        "peak_reserved": 146.0
      },
      "runs": [
        {
          "run": 1,
          "frames": 150,
          "pipeline_fps": 52.834,
          "inference_ms": {
            "mean": 9.112,
            "p95": 14.486
          },
          "service_ms": {
            "mean": 13.38,
            "p95": 19.336
          }
        },
        {
          "run": 2,
          "frames": 150,
          "pipeline_fps": 50.549,
          "inference_ms": {
            "mean": 9.457,
            "p95": 14.813
          },
          "service_ms": {
            "mean": 13.855,
            "p95": 19.955
          }
        },
        {
          "run": 3,
          "frames": 150,
          "pipeline_fps": 61.471,
          "inference_ms": {
            "mean": 6.884,
            "p95": 8.222
          },
          "service_ms": {
            "mean": 10.645,
            "p95": 12.047
          }
        }
      ]
    }
  ],
  "baselineArtifact": {
    "model": "V1 baseline",
    "source": "reports/test_evaluation.json",
    "split": "test",
    "metrics": {
      "precision": 0.9054847600279343,
      "recall": 0.76857580824411,
      "mAP50": 0.8185800407021304,
      "mAP50_95": 0.6047946657649012
    }
  }
}
