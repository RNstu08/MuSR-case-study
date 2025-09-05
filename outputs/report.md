# MuSR Tax Law Evaluation Report

_Generated: 2025-09-04T23:40:59.984157+00:00_

## Summary

- Items: **4**
- Golden accuracy: **1.000**
- Soft score (avg): **0.709**
- Brier (avg): **0.288**

## Structure

- Plan missing: **0**
- Trace missing: **0**

## Samples (first 3)

### Freelancer with training expense
- Scenario: `freelancer_training`
- Golden → correct: **True**, expected: `93542.0`, predicted: `None`, abs_err: `0.0`
- Soft score: **0.889** (checked steps: 9.0)
- Calibration → Brier: **0.099**, avg_conf: 0.9, step_acc: 0.8888888888888888, n_scored: 9

### Employee commuting allowance (placeholder mapping)
- Scenario: `employee_commute`
- Golden → correct: **True**, expected: `77985.0`, predicted: `None`, abs_err: `0.0`
- Soft score: **1.000** (checked steps: 7.0)
- Calibration → Brier: **0.000**, avg_conf: 1.0, step_acc: 1, n_scored: 7

### Mixed income with side expense
- Scenario: `mixed_income`
- Golden → correct: **True**, expected: `36633.0`, predicted: `None`, abs_err: `0.0`
- Soft score: **0.375** (checked steps: 8.0)
- Calibration → Brier: **0.625**, avg_conf: 1.0, step_acc: 0.375, n_scored: 8
