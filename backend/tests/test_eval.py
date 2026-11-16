from app.config import Settings
from eval.run_eval import Metrics, evaluate


def pair(label: str, title_cosine: float, image_cosine: float | None = None, conflict: bool = False) -> dict:
    return {"label": label, "features": {"title_cosine": title_cosine, "image_cosine": image_cosine,
                                         "specification": None, "brand_model": None,
                                         "model_conflict": conflict, "title_english": ""}}


def test_metrics() -> None:
    m = Metrics(tp=8, fp=2, fn=2, tn=8)
    assert (m.precision, m.recall, round(m.f1, 3), m.accuracy) == (0.8, 0.8, 0.8, 0.8)
    assert Metrics(0, 0, 0, 5).f1 == 0.0


def test_evaluate_counts_confusion_matrix() -> None:
    settings = Settings(matcher="ml")
    pairs = [
        pair("same", 0.95, 0.9),                   # confident and right → TP
        pair("different", 0.95, 0.9, conflict=True),  # model codes differ → capped → TN
        pair("same", 0.2),                          # weak title → FN
        pair("different", 0.1),                     # → TN
    ]
    m = evaluate(pairs, settings)
    assert (m.tp, m.fp, m.fn, m.tn) == (1, 0, 1, 2)
