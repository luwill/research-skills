# Reading two segmentation examples from MedSAM

## Abstract

On the external Cervical MR example, MedSAM reached a Dice of 0.9363.

## Introduction

The MedSAM external examples include a lymph node and a cervical cancer image [@ma2024].

## Methods

We transcribed the displayed mask scores from the two upper panels, preserving the original precision. Each label describes one depicted mask.

## Results

On the external Cervical MR example, U-Net reached a Dice of 0.8488 and MedSAM reached a Dice of 0.9363 [@ma2024].

| Model | Dataset | Split | Dice |
| --- | --- | --- | --- |
| SAM | Lymph node CT | External | 0.3420 |
| U-Net | Lymph node CT | External | 0.7874 |
| DeepLabV3+ | Lymph node CT | External | 0.7904 |
| MedSAM | Lymph node CT | External | 0.8208 |
| SAM | Cervical MR | External | 0.7855 |
| U-Net | Cervical MR | External | 0.8488 |
| DeepLabV3+ | Cervical MR | External | 0.8311 |
| MedSAM | Cervical MR | External | 0.9363 |

Figure 1. MedSAM on the external Cervical MR example achieved a Dice of 0.9363.

## Discussion

The U-Net Dice of 0.8488 on the external Cervical MR example describes one image. The pair cannot establish performance across the full population.
