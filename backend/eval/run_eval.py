"""Evaluate the matcher on the labelled pairs (Doc I objective 5): precision, recall, F1.

Re-scores the stored raw features, so it needs no models or scraping:
- the current configuration (app/config.py) at its threshold, plus a threshold sweep
- ablations: each component alone, title + image, and without the model-code rule
- calibration/threshold tuning with 5-fold cross-validation, so the tuned F1 isn't measured on its own data
- per-category and per-platform scores
Writes eval/results.md.

    python -m eval.run_eval
"""

import itertools
import json
import random
from dataclasses import dataclass
from pathlib import Path

from app.config import MatchWeights, Settings
from app.matching.ml_matcher import RawFeatures, score_features
from app.matching.scorer import rule_flags

HERE = Path(__file__).parent
THRESHOLDS = [round(0.30 + 0.05 * k, 2) for k in range(14)]  # 0.30 … 0.95


@dataclass
class Metrics:
    tp: int
    fp: int
    fn: int
    tn: int

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    @property
    def accuracy(self) -> float:
        total = self.tp + self.fp + self.fn + self.tn
        return (self.tp + self.tn) / total if total else 0.0

    def row(self, name: str) -> str:
        return (f"| {name} | {self.precision:.3f} | {self.recall:.3f} | {self.f1:.3f} | {self.accuracy:.3f} "
                f"| {self.tp} | {self.fp} | {self.fn} | {self.tn} |")


HEADER = ("| Configuration | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN |\n"
          "|---|---|---|---|---|---|---|---|---|")


def load_labelled() -> list[dict]:
    data = json.loads((HERE / "pairs.json").read_text(encoding="utf-8"))
    pairs = [p for p in data["pairs"] if p.get("label") in ("same", "different")]
    for pair in pairs:
        # Rule flags come from the titles, so they're recomputed with the current rules (same as the matcher).
        source, candidate, features = pair["source"], pair["candidate"], pair["features"]
        flags = rule_flags(f"{source.get('brand_model') or ''} {source['title']}",
                           f"{candidate.get('brand_model') or ''} {features['title_english'] or candidate['title']}")
        features.update(model_conflict=flags.model_conflict, model_agree=flags.model_agree,
                        attribute_conflict=flags.attribute_conflict)
    return pairs


def confidences(pairs: list[dict], settings: Settings) -> list[float]:
    return [score_features(RawFeatures(**p["features"]), settings).confidence for p in pairs]


def evaluate(pairs: list[dict], settings: Settings, threshold: float | None = None) -> Metrics:
    if threshold is None:
        threshold = settings.match_threshold
    else:  # the rules sit relative to the threshold, so they move with it
        settings = settings.model_copy(update={"match_threshold": threshold})
    m = Metrics(0, 0, 0, 0)
    for pair, confidence in zip(pairs, confidences(pairs, settings), strict=True):
        predicted, actual = confidence >= threshold, pair["label"] == "same"
        if predicted and actual:
            m.tp += 1
        elif predicted:
            m.fp += 1
        elif actual:
            m.fn += 1
        else:
            m.tn += 1
    return m


def best_threshold(pairs: list[dict], settings: Settings) -> tuple[float, Metrics]:
    return max(((t, evaluate(pairs, settings, t)) for t in THRESHOLDS), key=lambda tm: (tm[1].f1, -abs(tm[0] - 0.7)))


GRID = {
    "image_similarity_floor": [0.4, 0.5, 0.6, 0.7],
    "image_similarity_ceiling": [0.85, 0.9, 0.95],
    "title_similarity_floor": [0.2, 0.3, 0.4, 0.5],
    "title_similarity_ceiling": [0.85, 0.9, 0.95],
}


def tune(pairs: list[dict], base: Settings) -> tuple[Settings, float, Metrics]:
    best = None
    for values in itertools.product(*GRID.values()):
        candidate = base.model_copy(update=dict(zip(GRID, values, strict=True)))
        threshold, metrics = best_threshold(pairs, candidate)
        if best is None or metrics.f1 > best[2].f1:
            best = (candidate, threshold, metrics)
    return best


def cross_validate(pairs: list[dict], base: Settings, folds: int = 5, seed: int = 7) -> Metrics:
    """Tune on k−1 folds, test on the held-out fold; confusion counts are summed over folds."""
    shuffled = pairs[:]
    random.Random(seed).shuffle(shuffled)
    total = Metrics(0, 0, 0, 0)
    for k in range(folds):
        test = shuffled[k::folds]
        train = [p for i, p in enumerate(shuffled) if i % folds != k]
        tuned, threshold, _ = tune(train, base)
        m = evaluate(test, tuned, threshold)
        total.tp, total.fp, total.fn, total.tn = total.tp + m.tp, total.fp + m.fp, total.fn + m.fn, total.tn + m.tn
    return total


def main() -> None:
    pairs = load_labelled()
    positives = sum(p["label"] == "same" for p in pairs)
    if len(pairs) < 20 or positives == 0 or positives == len(pairs):
        raise SystemExit(f"Need more labelled pairs with both labels (have {len(pairs)}, {positives} 'same').")
    base = Settings(matcher="ml")
    out = [f"# Matching evaluation\n\n{len(pairs)} labelled pairs ({positives} same, {len(pairs) - positives} "
           f"different; 'unsure' excluded).\n"]

    out += ["## Current configuration", "", HEADER, evaluate(pairs, base).row(
        f"Doc weights 40/30/20/10, threshold {base.match_threshold}"), ""]

    out += ["## Threshold sweep (current calibration)", "", HEADER]
    out += [evaluate(pairs, base, t).row(f"threshold {t:.2f}") for t in THRESHOLDS] + [""]

    def weights(image: float, title: float, spec: float, brand: float) -> Settings:
        return base.model_copy(update={"match_weights": MatchWeights(image=image, title=title, specification=spec,
                                                                     brand_model=brand)})

    no_rules = base.model_copy(update={"rule_model_conflict": False, "rule_model_agree": False,
                                       "rule_size_conflict": False})
    flags = [p["features"] for p in pairs]
    out += [f"Rule coverage: model codes agree in {sum(f['model_agree'] for f in flags)} pairs, conflict in "
            f"{sum(f['model_conflict'] for f in flags)}; stated sizes conflict in "
            f"{sum(f['attribute_conflict'] for f in flags)}.", ""]

    ablations = {
        "Image only": weights(1, 0, 0, 0),
        "Title only": weights(0, 1, 0, 0),
        "Title + image (50/50)": weights(0.5, 0.5, 0, 0),
        "Doc formula 40/30/20/10, no rules": no_rules,
        "+ model-code conflict rule": no_rules.model_copy(update={"rule_model_conflict": True}),
        "+ model-code agreement rule": no_rules.model_copy(update={"rule_model_agree": True}),
        "+ size conflict rule": no_rules.model_copy(update={"rule_size_conflict": True}),
        "Doc formula + all three rules": base,
    }
    out += ["## Ablation (each at its best threshold)", "", HEADER]
    for name, settings in ablations.items():
        threshold, metrics = best_threshold(pairs, settings)
        out.append(metrics.row(f"{name} @ {threshold:.2f}"))
    out.append("")

    tuned, threshold, metrics = tune(pairs, base)
    out += ["## Tuned calibration", "",
            "Grid search over image/title similarity bounds and the threshold. 'Fitted on all pairs' is optimistic; "
            "cross-validated rows tune on 4/5 of the pairs and test on the held-out 1/5, so they are the figures to "
            "report.", "", HEADER,
            metrics.row(f"With rules, fitted on all pairs @ {threshold:.2f}"),
            cross_validate(pairs, no_rules).row("No rules, 5-fold cross-validated"),
            cross_validate(pairs, base).row("With rules, 5-fold cross-validated"), "",
            "Tuned values: " + ", ".join(f"`{k}={getattr(tuned, k)}`" for k in GRID)
            + f", `match_threshold={threshold}`", ""]

    for field in ("category", "platform"):
        groups: dict[str, list[dict]] = {}
        for p in pairs:
            groups.setdefault(p[field] if field == "category" else p["candidate"]["platform"], []).append(p)
        out += [f"## By {field} (current configuration)", "", HEADER]
        out += [evaluate(g, base).row(f"{name} ({len(g)})") for name, g in sorted(groups.items())] + [""]

    report = "\n".join(out)
    (HERE / "results.md").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
