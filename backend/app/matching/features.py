"""Raw (uncalibrated) match features and how they're scored. No ML dependencies, so the evaluation can re-score
stored features anywhere, including CI."""

from dataclasses import dataclass

from app.config import Settings
from app.matching.scorer import calibrate, combine, rule_settings
from app.schemas import MatchScore


@dataclass
class RawFeatures:
    """Uncalibrated components for one candidate; kept so the evaluation can re-score without the models."""

    title_cosine: float
    image_cosine: float | None
    specification: float | None
    brand_model: float | None
    model_conflict: bool
    title_english: str
    model_agree: bool = False
    attribute_conflict: bool = False


def score_features(features: RawFeatures, settings: Settings) -> MatchScore:
    image = None
    if features.image_cosine is not None:
        image = calibrate(features.image_cosine, settings.image_similarity_floor, settings.image_similarity_ceiling)
    return combine(
        settings.match_weights,
        settings.match_threshold,
        title=calibrate(features.title_cosine, settings.title_similarity_floor, settings.title_similarity_ceiling),
        image=image,
        specification=features.specification,
        brand_model=features.brand_model,
        model_conflict=features.model_conflict,
        model_agree=features.model_agree,
        attribute_conflict=features.attribute_conflict,
        **rule_settings(settings),
    )
