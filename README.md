
# Mubsir – Attack Simulation

## Overview

Mubsir: AI-Based Detection of Channel-Rotating Low-and-Slow Insider Data Exfiltration.

This branch contains the data engineering outputs and attack simulation implementations developed to support the detection of channel-rotating low-and-slow data exfiltration across three channels:

- Email
- USB
- HTTP

The simulation uses the CERT r6.2 dataset and user-specific historical behavioral baselines to generate controlled synthetic attack patterns and labeled behavioral data for machine learning.

## Why Attack Simulation?

Although CERT r6.2 contains labeled insider threat scenarios, its original attacks do not directly represent the channel-rotating low-and-slow data exfiltration behavior targeted by Mubsir.

Therefore, a controlled attack simulation was developed to generate diverse attack patterns involving gradual exfiltration and channel rotation across Email, USB, and HTTP.

The simulation introduces synthetic activity into existing user behavior while preserving historical behavioral baselines and generating verified ground-truth labels for machine learning.

This enables the development and evaluation of detection models specifically designed to identify Mubsir's targeted attack behavior.


## Repository Structure

```text
Mubsir/
├── Data_engineering/
├── Clear_Attack_Simulation/
├── New_Attack_Simulation/
│   ├── notebooks/
│   ├── reports/
│   ├── MUBSIR_NB02_Data_Dictionary_Builder.py
│   ├── MUBSIR_NB02_PreExport_Consistency_Audit_v2.py
│   └── README_Model_Handoff.md
└── README.md
```

### Data Engineering

[Data Engineering](./Data_engineering)

Contains the processed CERT r6.2 datasets, historical behavioral baselines, daily behavioral features, and supporting documentation required for attack simulation.

## Attack Simulation Versions

Two versions of the attack simulation were developed.

### Version 1 – Scenario-First Approach

[Clear Attack Simulation](./Clear_Attack_Simulation)

The initial implementation designed attack scenarios before evaluating their compatibility with individual users.

Although 995 users received scenario assignments, only 670 attacks could be successfully scheduled and executed due to channel availability, temporal constraints, and mandatory multichannel requirements.

This version is retained for development history and methodological comparison.

### Version 2 – User-First Approach (Final Version)

[New Attack Simulation](./New_Attack_Simulation)

The redesigned implementation evaluates actual user behavior, available channels, and feasible attack windows before constructing and assigning scenarios.

Key improvements include:

- User-driven scenario construction.
- Feasibility assessment before scenario assignment.
- Forced-Only Off-Days.
- Optional same-day multichannel activity.
- Revised stealth multipliers and injection formula.
- Attacker selection designed to reduce shortcut learning risks.
- Pre-injection scheduling and validation.
- Extended behavioral and channel rotation features.
- Independent end-to-end validation.

All 400 selected attack scenarios were successfully scheduled and executed.

Version 2 is the final adopted implementation.

## Version Comparison

| Dimension | Version 1 | Version 2 |
|---|---|---|
| Approach | Scenario-First | User-First |
| Off-Days | Predefined configurations | Forced-Only |
| Multichannel Activity | Mandatory for specified durations | Optional |
| Injection Formula | Natural activity-based | Historical P95-based |
| High Stealth Multiplier | 0.50 | 0.25 |
| Medium Stealth Multiplier | 1.00 | 0.50 |
| Low Stealth Multiplier | 1.50 | 0.75 |
| Simulated Attackers | 670 | 400 |
| Injected User-Days | 12,636 | 9,080 |
| Injected Events | 42,095 | 29,007 |
| Additional Features | 30 | 57 |
| Final Dataset Columns | 116 | 143 |

## Final Implementation Workflow

```mermaid
flowchart TD
    A[Data Engineering Outputs] --> B[Data Integrity and User Analysis]
    B --> C[Temporal and Channel Behavior Analysis]
    C --> D[Simulation Rules and Feasibility]
    D --> E[Stealth and Injection Formula Evaluation]
    E --> F[Feasible Scenario Catalog]
    F --> G[Attacker Selection and Scenario Assignment]
    G --> H[Pre-Injection Dry Run]
    H --> I[Attack Injection]
    I --> J[Ground Truth Generation]
    J --> K[Behavioral Feature Engineering]
    K --> L[Final Validation and Export]
    L --> M[Machine Learning Dataset]
```

## Implementation Notebooks

The final implementation consists of 13 sequential notebooks.

| Notebook | Purpose |
|---|---|
| 00 | Data Inventory and Integrity |
| 01 | User Population Audit |
| 02 | Temporal Window Audit |
| 03 | Channel Behavior Audit |
| 04 | Version 1 Failure Analysis |
| 05 | Simulation Rules Feasibility |
| 06 | Stealth and Injection Count Feasibility |
| 07 | Scenario Design and Feasible Catalog |
| 08 | Attacker Selection and Scenario Assignment |
| 09 | Pre-Injection Dry Run |
| 10 | Attack Injection Pipeline |
| 11 | Ground Truth and Quality Validation |
| 12 | Injected Feature Engineering and Validation |

- [Implementation Notebooks](./New_Attack_Simulation/notebooks)
- [Reports and Outputs](./New_Attack_Simulation/reports)

Each notebook's outputs and supporting reports are organized in a corresponding subfolder under the reports directory.

## Final Simulation Results

| Metric | Result |
|---|---:|
| Preliminary Candidate Users | 995 |
| Users with Feasible Scenarios | 936 |
| Structurally Feasible Windows | 288,486 |
| Supported Scenario Types | 213 |
| Feasible Scenario Options | 2,360,793 |
| Selected Attackers | 400 |
| Active Attack Days | 9,080 |
| Forced Off-Days | 1,670 |
| Channel-Day Actions | 10,124 |
| Injected Events | 29,007 |

## Final Machine Learning Dataset

**File:** `behavior_features_r62_ml_final_new.parquet`

| Property | Result |
|---|---:|
| User-Day Records | 387,162 |
| Users | 3,737 |
| Original Columns | 85 |
| Additional Behavioral Features | 30 |
| Rotation and Deviation Features | 27 |
| Binary Target | 1 |
| Total Columns | 143 |
| Injected User-Days | 9,080 |
| Non-Injected User-Days | 378,082 |

### Target Definition

- `y = 1`: User-day containing verified synthetic injection.
- `y = 0`: User-day without synthetic injection.

The negative class indicates the absence of synthetic injection rather than independently verified benign behavior.

Identifiers and other non-predictive columns must be considered separately during feature selection.

## Ground Truth

Two Ground Truth datasets support the final implementation:

| Dataset | Records | Description |
|---|---:|---|
| `ground_truth_user_days_r62.parquet` | 9,080 | Verified injected user-days |
| `ground_truth_channel_days_r62.parquet` | 10,124 | Channel-specific injection details |

Ground Truth is maintained separately from behavioral feature calculations to reduce data leakage risks.



## Final Outputs and File Locations

The following files represent the final outputs of the adopted User-First Attack Simulation implementation.

| Artifact | File | Description |
|---|---|---|
| Injected User-Day | [user_day_injected_counts_r62.parquet](./New_Attack_Simulation/reports/10_Attack_Injection_Pipeline/user_day_injected_counts_r62.parquet) | Complete User-Day dataset after synthetic attack injection. |
| Final Behavioral Features + y | [behavior_features_r62_ml_final_new.parquet](./New_Attack_Simulation/reports/12_Feature_Engineering_and_Validation/behavior_features_r62_ml_final_new.parquet) | Final machine learning dataset containing 387,162 user-day records and 143 columns, including the binary target. |
| Behavioral Features Data Dictionary | [feature_dictionary_r62_final.csv](./New_Attack_Simulation/reports/12_Feature_Engineering_and_Validation/feature_dictionary_r62_final.csv) | Definitions and descriptions of the final dataset columns. |
| User-Day Ground Truth | [ground_truth_user_days_r62.parquet](./New_Attack_Simulation/reports/11_Ground_Truth_and_Quality_Validation/ground_truth_user_days_r62.parquet) | Verified attack records at the user-day level. |
| Channel-Day Ground Truth | [ground_truth_channel_days_r62.parquet](./New_Attack_Simulation/reports/11_Ground_Truth_and_Quality_Validation/ground_truth_channel_days_r62.parquet) | Channel-specific injection records. |
| Ground Truth Data Dictionary | [ground_truth_data_dictionary.csv](./New_Attack_Simulation/reports/11_Ground_Truth_and_Quality_Validation/ground_truth_data_dictionary.csv) | Definitions of Ground Truth fields. |

### Recommended Files for Machine Learning

For model development, use:

- [Final Behavioral Features + y](./New_Attack_Simulation/reports/12_Feature_Engineering_and_Validation/behavior_features_r62_ml_final_new.parquet)
- [Behavioral Features Data Dictionary](./New_Attack_Simulation/reports/12_Feature_Engineering_and_Validation/feature_dictionary_r62_final.csv)
- [Model Handoff Documentation](./New_Attack_Simulation/README_Model_Handoff.md)

The remaining outputs support traceability, independent validation, and further analysis of the simulated attacks.


## Quality Assurance and Validation

The simulation pipeline includes validation of:

- Dataset integrity and source alignment.
- Scenario feasibility and assignment consistency.
- Attack scheduling and channel availability.
- Injection accuracy and event counts.
- Ground Truth and label consistency.
- Behavioral feature reconstruction.
- Temporal integrity.
- Final export and SHA-256 file integrity.

Independent verification reported zero mismatches across the evaluated feature values.

## Simulation Scope and Limitations

- Synthetic activity is introduced through event-count increments rather than actual transferred files or network payloads.
- Historical behavioral baselines remain unchanged.
- Rolling features use current and preceding eligible workdays only.
- Simulation feasibility does not establish detection performance, which is evaluated separately during model development.

## Model Handoff

Detailed dataset specifications, feature documentation, validation evidence, and model preparation guidance are available in:

[README_Model_Handoff.md](./New_Attack_Simulation/README_Model_Handoff.md)

For machine learning development, use the final dataset generated by New Attack Simulation.

## Contribution

**Developer:** Remas Mushabbab Alshahrani

**Module:** Attack Simulation

**Project:** Mubsir

**Development Milestones:**

- October 28, 2026 – Initial validated attack simulation.
- November 19, 2026 – Redesigned User-First attack simulation and model handoff documentation.

[GitHub Commit History](https://github.com/Mubsir-Team/Mubsir/commits/remas-mushabbab-attacks-generator/)
