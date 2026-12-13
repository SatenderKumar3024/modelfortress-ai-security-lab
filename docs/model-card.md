# Model card

Two binary logistic regressions with training-only standardization. Baseline trains on 1,800 clean synthetic windows; candidate trains on 5,400 clean and controlled stress windows. Each scenario has 1,200 independent validation rows and 1,800 final test rows. Seeds are separate, labels generated before feature values, and no label or seed enters model features. Synthetic population has about 17% positive examples; not representative of real surveillance prevalence.

Validation gates: minimum clean AP .70, maximum clean AP reduction .03, minimum stress AP .55. Threshold .5 for precision/recall/FPR. Test AP is average precision, not trapezoidal PR-AUC; outputs are not calibrated real-market misconduct probabilities. Brier score is reported against synthetic labels only. Controlled input corruption and regime shift are ordinary stress tests, not formal adversarial poisoning or evasion attacks.

Known limitations: only one model family, simplified independent windows, no actual exchange/event model, no label delay, no production drift calibration. Augmentation reduces false positives but can reduce recall. Neither model is proven superior overall. See generated `build/report.json` for metrics, lineage and observed latency. Do not use as a trading signal or a basis for action against real people.
