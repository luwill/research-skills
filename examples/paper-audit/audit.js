const audits = {
  "loraplus": {
    "clean": {
      "summary": {
        "matched": 8,
        "mismatched": 0,
        "review": 0,
        "swaps": 0
      },
      "cells": [
        {"cell": "E2", "actual": "85.6", "source_line": 2, "source_value": "85.6", "dataset": "MNLI", "model": "RoBERTa-base", "setting": "Near-equal", "unit": "percent"},
        {"cell": "E3", "actual": "86.5", "source_line": 3, "source_value": "86.5", "dataset": "MNLI", "model": "RoBERTa-base", "setting": "Full grid", "unit": "percent"},
        {"cell": "E4", "actual": "88.5", "source_line": 4, "source_value": "88.5", "dataset": "QQP", "model": "RoBERTa-base", "setting": "Near-equal", "unit": "percent"},
        {"cell": "E5", "actual": "89.1", "source_line": 5, "source_value": "89.1", "dataset": "QQP", "model": "RoBERTa-base", "setting": "Full grid", "unit": "percent"},
        {"cell": "E6", "actual": "94.0", "source_line": 6, "source_value": "94.0", "dataset": "SST2", "model": "RoBERTa-base", "setting": "Near-equal", "unit": "percent"},
        {"cell": "E7", "actual": "94.7", "source_line": 7, "source_value": "94.7", "dataset": "SST2", "model": "RoBERTa-base", "setting": "Full grid", "unit": "percent"},
        {"cell": "E8", "actual": "90.9", "source_line": 8, "source_value": "90.9", "dataset": "QNLI", "model": "RoBERTa-base", "setting": "Near-equal", "unit": "percent"},
        {"cell": "E9", "actual": "92.1", "source_line": 9, "source_value": "92.1", "dataset": "QNLI", "model": "RoBERTa-base", "setting": "Full grid", "unit": "percent"}
      ]
    },
    "swapped": {
      "summary": {
        "matched": 6,
        "mismatched": 2,
        "review": 0,
        "swaps": 1
      },
      "cells": [
        {"cell": "E2", "actual": "86.5", "source_line": 2, "source_value": "85.6", "swap_with": "E3", "dataset": "MNLI", "model": "RoBERTa-base", "setting": "Near-equal", "unit": "percent"},
        {"cell": "E3", "actual": "85.6", "source_line": 3, "source_value": "86.5", "swap_with": "E2", "dataset": "MNLI", "model": "RoBERTa-base", "setting": "Full grid", "unit": "percent"},
        {"cell": "E4", "actual": "88.5", "source_line": 4, "source_value": "88.5", "dataset": "QQP", "model": "RoBERTa-base", "setting": "Near-equal", "unit": "percent"},
        {"cell": "E5", "actual": "89.1", "source_line": 5, "source_value": "89.1", "dataset": "QQP", "model": "RoBERTa-base", "setting": "Full grid", "unit": "percent"},
        {"cell": "E6", "actual": "94.0", "source_line": 6, "source_value": "94.0", "dataset": "SST2", "model": "RoBERTa-base", "setting": "Near-equal", "unit": "percent"},
        {"cell": "E7", "actual": "94.7", "source_line": 7, "source_value": "94.7", "dataset": "SST2", "model": "RoBERTa-base", "setting": "Full grid", "unit": "percent"},
        {"cell": "E8", "actual": "90.9", "source_line": 8, "source_value": "90.9", "dataset": "QNLI", "model": "RoBERTa-base", "setting": "Near-equal", "unit": "percent"},
        {"cell": "E9", "actual": "92.1", "source_line": 9, "source_value": "92.1", "dataset": "QNLI", "model": "RoBERTa-base", "setting": "Full grid", "unit": "percent"}
      ]
    }
  },
  "medsam": {
    "clean": {
      "summary": {
        "matched": 8,
        "mismatched": 0,
        "review": 0,
        "swaps": 0
      },
      "cells": [
        {"cell": "D2", "actual": "0.3420", "source_line": 2, "source_value": "0.3420", "dataset": "Lymph node CT", "model": "SAM", "unit": "fraction"},
        {"cell": "D3", "actual": "0.7874", "source_line": 3, "source_value": "0.7874", "dataset": "Lymph node CT", "model": "U-Net", "unit": "fraction"},
        {"cell": "D4", "actual": "0.7904", "source_line": 4, "source_value": "0.7904", "dataset": "Lymph node CT", "model": "DeepLabV3+", "unit": "fraction"},
        {"cell": "D5", "actual": "0.8208", "source_line": 5, "source_value": "0.8208", "dataset": "Lymph node CT", "model": "MedSAM", "unit": "fraction"},
        {"cell": "D6", "actual": "0.7855", "source_line": 6, "source_value": "0.7855", "dataset": "Cervical MR", "model": "SAM", "unit": "fraction"},
        {"cell": "D7", "actual": "0.8488", "source_line": 7, "source_value": "0.8488", "dataset": "Cervical MR", "model": "U-Net", "unit": "fraction"},
        {"cell": "D8", "actual": "0.8311", "source_line": 8, "source_value": "0.8311", "dataset": "Cervical MR", "model": "DeepLabV3+", "unit": "fraction"},
        {"cell": "D9", "actual": "0.9363", "source_line": 9, "source_value": "0.9363", "dataset": "Cervical MR", "model": "MedSAM", "unit": "fraction"}
      ]
    },
    "swapped": {
      "summary": {
        "matched": 6,
        "mismatched": 2,
        "review": 0,
        "swaps": 1
      },
      "cells": [
        {"cell": "D2", "actual": "0.3420", "source_line": 2, "source_value": "0.3420", "dataset": "Lymph node CT", "model": "SAM", "unit": "fraction"},
        {"cell": "D3", "actual": "0.7874", "source_line": 3, "source_value": "0.7874", "dataset": "Lymph node CT", "model": "U-Net", "unit": "fraction"},
        {"cell": "D4", "actual": "0.7904", "source_line": 4, "source_value": "0.7904", "dataset": "Lymph node CT", "model": "DeepLabV3+", "unit": "fraction"},
        {"cell": "D5", "actual": "0.8208", "source_line": 5, "source_value": "0.8208", "dataset": "Lymph node CT", "model": "MedSAM", "unit": "fraction"},
        {"cell": "D6", "actual": "0.7855", "source_line": 6, "source_value": "0.7855", "dataset": "Cervical MR", "model": "SAM", "unit": "fraction"},
        {"cell": "D7", "actual": "0.9363", "source_line": 7, "source_value": "0.8488", "swap_with": "D9", "dataset": "Cervical MR", "model": "U-Net", "unit": "fraction"},
        {"cell": "D8", "actual": "0.8311", "source_line": 8, "source_value": "0.8311", "dataset": "Cervical MR", "model": "DeepLabV3+", "unit": "fraction"},
        {"cell": "D9", "actual": "0.8488", "source_line": 9, "source_value": "0.9363", "swap_with": "D7", "dataset": "Cervical MR", "model": "MedSAM", "unit": "fraction"}
      ]
    }
  }
};
