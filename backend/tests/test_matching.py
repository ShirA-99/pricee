from app.config import MatchWeights
from app.extraction.normalizer import build_search_terms, clean_title
from app.matching.scorer import BasicMatcher, combine, spec_similarity, title_overlap
from app.schemas import InputType, Platform, SourceProduct
from tests.conftest import listing


def test_clean_title_strips_promo_noise_and_normalises_units() -> None:
    title = "【READY STOCK】🔥 100% Original Anker PowerCore 10000 mAh Power Bank 2024 FREE GIFT"
    assert clean_title(title) == "anker powercore 10000mah power bank"


def test_thousands_separator_is_kept_in_numbers() -> None:
    assert clean_title("Anker Nano 10,000mAh Power Bank") == "anker nano 10000mah power bank"


def test_search_terms_are_short_and_split_slashes() -> None:
    title = "Anker Zolo Power Bank 10,000mAh/20,000mAh 30W Portable Charger with Built-in USB-C Cable"
    assert build_search_terms(title, "Anker") == "anker zolo power bank 10000mah 20000mah"


def test_search_terms_put_brand_first_without_duplicates() -> None:
    assert build_search_terms("Apple AirPods Pro 2nd Gen USB-C Ready Stock", "Apple AirPods Pro") == \
        "apple airpods pro 2nd gen usb-c"


def test_combine_reweights_missing_components() -> None:
    weights = MatchWeights()
    full = combine(weights, 0.7, title=1.0, image=0.5, specification=1.0, brand_model=1.0)
    assert full.confidence == 0.8  # 0.4×0.5 + 0.3 + 0.2 + 0.1
    no_image = combine(weights, 0.7, title=0.9, image=None, specification=None, brand_model=None)
    assert no_image.confidence == 0.9 and not no_image.low_confidence


def test_low_confidence_below_threshold() -> None:
    score = combine(MatchWeights(), 0.7, title=0.2, image=None, specification=None, brand_model=None)
    assert score.low_confidence


def test_title_overlap_and_specs() -> None:
    assert title_overlap("Anker 10000mAh power bank", "Power Bank Anker 10000 mAh black") == 1.0
    assert spec_similarity({"Capacity": "10000 mAh"}, {"capacity": "10000mah", "colour": "black"}) == 1.0
    assert spec_similarity({"capacity": "10000"}, {"colour": "black"}) is None


async def test_basic_matcher_prefers_same_product() -> None:
    source = SourceProduct(input_type=InputType.LINK, title="Anker PowerCore 10000mAh Power Bank",
                           brand_model="Anker PowerCore")
    same = listing(Platform.LAZADA, "1", "Anker PowerCore 10000 mAh Portable Power Bank", "79")
    other = listing(Platform.LAZADA, "2", "Baseus 20000mAh Magnetic Power Bank", "89")
    same_score, other_score = await BasicMatcher(MatchWeights(), 0.7).score_many(source, [same, other])
    assert same_score.confidence > other_score.confidence
    assert not same_score.low_confidence and other_score.low_confidence
