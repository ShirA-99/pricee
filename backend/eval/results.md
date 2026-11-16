# Matching evaluation

173 labelled pairs (77 same, 96 different; 'unsure' excluded).

## Current configuration

| Configuration | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|
| Doc weights 40/30/20/10, threshold 0.5 | 0.698 | 0.779 | 0.736 | 0.751 | 60 | 26 | 17 | 70 |

## Threshold sweep (current calibration)

| Configuration | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|
| threshold 0.30 | 0.579 | 0.857 | 0.691 | 0.659 | 66 | 48 | 11 | 48 |
| threshold 0.35 | 0.625 | 0.844 | 0.718 | 0.705 | 65 | 39 | 12 | 57 |
| threshold 0.40 | 0.630 | 0.818 | 0.712 | 0.705 | 63 | 37 | 14 | 59 |
| threshold 0.45 | 0.649 | 0.792 | 0.713 | 0.717 | 61 | 33 | 16 | 63 |
| threshold 0.50 | 0.698 | 0.779 | 0.736 | 0.751 | 60 | 26 | 17 | 70 |
| threshold 0.55 | 0.730 | 0.701 | 0.715 | 0.751 | 54 | 20 | 23 | 76 |
| threshold 0.60 | 0.762 | 0.623 | 0.686 | 0.746 | 48 | 15 | 29 | 81 |
| threshold 0.65 | 0.796 | 0.558 | 0.656 | 0.740 | 43 | 11 | 34 | 85 |
| threshold 0.70 | 0.787 | 0.481 | 0.597 | 0.711 | 37 | 10 | 40 | 86 |
| threshold 0.75 | 0.771 | 0.351 | 0.482 | 0.665 | 27 | 8 | 50 | 88 |
| threshold 0.80 | 0.778 | 0.273 | 0.404 | 0.642 | 21 | 6 | 56 | 90 |
| threshold 0.85 | 0.800 | 0.260 | 0.392 | 0.642 | 20 | 5 | 57 | 91 |
| threshold 0.90 | 0.864 | 0.247 | 0.384 | 0.647 | 19 | 3 | 58 | 93 |
| threshold 0.95 | 0.857 | 0.234 | 0.367 | 0.642 | 18 | 3 | 59 | 93 |

Rule coverage: model codes agree in 13 pairs, conflict in 15; stated sizes conflict in 25.

## Ablation (each at its best threshold)

| Configuration | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|
| Image only @ 0.40 | 0.626 | 0.740 | 0.679 | 0.688 | 57 | 34 | 20 | 62 |
| Title only @ 0.45 | 0.625 | 0.844 | 0.718 | 0.705 | 65 | 39 | 12 | 57 |
| Title + image (50/50) @ 0.40 | 0.631 | 0.844 | 0.722 | 0.711 | 65 | 38 | 12 | 58 |
| Doc formula 40/30/20/10, no rules @ 0.50 | 0.606 | 0.818 | 0.696 | 0.682 | 63 | 41 | 14 | 55 |
| + model-code conflict rule @ 0.50 | 0.641 | 0.766 | 0.698 | 0.705 | 59 | 33 | 18 | 63 |
| + model-code agreement rule @ 0.50 | 0.607 | 0.844 | 0.707 | 0.688 | 65 | 42 | 12 | 54 |
| + size conflict rule @ 0.50 | 0.670 | 0.792 | 0.726 | 0.734 | 61 | 30 | 16 | 66 |
| Doc formula + all three rules @ 0.50 | 0.698 | 0.779 | 0.736 | 0.751 | 60 | 26 | 17 | 70 |

## Tuned calibration

Grid search over image/title similarity bounds and the threshold. 'Fitted on all pairs' is optimistic; cross-validated rows tune on 4/5 of the pairs and test on the held-out 1/5, so they are the figures to report.

| Configuration | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|
| With rules, fitted on all pairs @ 0.45 | 0.732 | 0.779 | 0.755 | 0.775 | 60 | 22 | 17 | 74 |
| No rules, 5-fold cross-validated | 0.573 | 0.766 | 0.656 | 0.642 | 59 | 44 | 18 | 52 |
| With rules, 5-fold cross-validated | 0.725 | 0.753 | 0.739 | 0.763 | 58 | 22 | 19 | 74 |

Tuned values: `image_similarity_floor=0.6`, `image_similarity_ceiling=0.9`, `title_similarity_floor=0.2`, `title_similarity_ceiling=0.9`, `match_threshold=0.45`

## By category (current configuration)

| Configuration | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|
| beauty (42) | 0.783 | 0.857 | 0.818 | 0.810 | 18 | 5 | 3 | 16 |
| electronics (62) | 0.750 | 0.771 | 0.761 | 0.726 | 27 | 9 | 8 | 18 |
| fashion (30) | 0.500 | 0.889 | 0.640 | 0.700 | 8 | 8 | 1 | 13 |
| household (39) | 0.636 | 0.583 | 0.609 | 0.769 | 7 | 4 | 5 | 23 |

## By platform (current configuration)

| Configuration | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|
| aliexpress (107) | 0.542 | 0.788 | 0.642 | 0.729 | 26 | 22 | 7 | 52 |
| lazada (42) | 0.889 | 0.828 | 0.857 | 0.810 | 24 | 3 | 5 | 10 |
| taobao (24) | 0.909 | 0.667 | 0.769 | 0.750 | 10 | 1 | 5 | 8 |

