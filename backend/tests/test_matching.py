from app.config import MatchWeights, Settings
from app.extraction.normalizer import build_search_terms, clean_title
from app.matching.scorer import (
    BasicMatcher,
    RuleFlags,
    brand_model_similarity,
    calibrate,
    combine,
    model_codes,
    quantities,
    rule_flags,
    spec_similarity,
    title_overlap,
)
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


def test_model_codes() -> None:
    assert model_codes("Anker Zolo 10,000mAh 30W Power Bank - A1688") == {"a1688"}
    assert model_codes("Sony WH-1000XM5 headphones, 30W, USB-C, 2024") == {"wh1000xm5"}
    assert model_codes("Power bank 10000mAh 22.5W") == set()


def test_conflicting_model_codes_cap_confidence() -> None:
    source = SourceProduct(input_type=InputType.LINK, title="Anker Zolo Power Bank 10000mAh A1688",
                           brand_model="Anker")
    same = listing(Platform.LAZADA, "1", "Anker A1688 Zolo Portable Charger 10000mAh", "99")
    other = listing(Platform.LAZADA, "2", "Anker Zolo A1685 Magnetic Power Bank 10000mAh", "99")
    unknown = listing(Platform.LAZADA, "3", "Anker Zolo Power Bank 10000mAh", "99")
    assert brand_model_similarity(source, same) == (1.0, False)
    assert brand_model_similarity(source, other) == (0.5, True)
    assert brand_model_similarity(source, unknown) == (1.0, False)  # no code to compare


def test_combine_applies_conflict_cap() -> None:
    capped = combine(MatchWeights(), 0.7, title=1.0, image=1.0, specification=None, brand_model=0.5,
                     model_conflict=True, conflict_cap=0.6)
    assert capped.confidence == 0.6 and capped.low_confidence


def test_quantities_and_size_conflicts() -> None:
    assert quantities("Thermal Pot 7.0L") == {"volume": {7000.0}}
    assert quantities("Tupperware Eco Bottle 500ml") == {"volume": {500.0}}
    assert quantities("Anker Zolo 10,000mAh/20,000mAh 30W") == {"capacity": {10000.0, 20000.0}, "power": {30.0}}
    assert rule_flags("JAPAN 7.0L Thermal Cooker Pot", "THL JAPAN 5.0L Thermal Cooker Pot").attribute_conflict
    assert rule_flags("Tupperware Eco Bottle 1 Liter", "Tupperware Eco Bottle 500ml").attribute_conflict
    # any value in common is not a conflict (listings often name several variants)
    assert not rule_flags("Baseus 65W GaN Charger", "Baseus GaN3 100/ 65W Charger").attribute_conflict
    assert not rule_flags("Anker power bank 10000mAh", "Anker power bank").attribute_conflict  # nothing to compare


def test_model_code_agreement_and_conflict() -> None:
    assert rule_flags("Logitech M330 Silent Mouse", "Logitech M330 Wireless Mouse") == RuleFlags(model_agree=True)
    assert rule_flags("Anker A1688", "Anker A1685").model_conflict


def test_combine_applies_floor_and_caps() -> None:
    floor = combine(MatchWeights(), 0.7, title=0.4, image=0.3, specification=None, brand_model=1.0,
                    model_agree=True, agree_floor=0.75)
    assert floor.confidence == 0.75 and not floor.low_confidence
    capped = combine(MatchWeights(), 0.7, title=1.0, image=1.0, specification=None, brand_model=1.0,
                     model_agree=True, agree_floor=0.75, attribute_conflict=True, attribute_cap=0.6)
    assert capped.confidence == 0.6  # caps win over the floor


def test_calibrate() -> None:
    assert calibrate(0.95, 0.6, 0.95) == 1.0
    assert calibrate(0.5, 0.6, 0.95) == 0.0
    assert calibrate(0.775, 0.6, 0.95) == 0.5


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
    same_score, other_score = await BasicMatcher(Settings(matcher="basic")).score_many(source, [same, other])
    assert same_score.confidence > other_score.confidence
    assert not same_score.low_confidence and other_score.low_confidence


def test_match_reasons_in_plain_language() -> None:
    from app.matching.scorer import match_reasons

    assert match_reasons("Anker A1638 10000mAh", "Anker Nano A1638 Power Bank 10000mAh 30W") == [
        "Same model code: A1638", "Same capacity: 10000 mAh"]
    assert match_reasons("Anker A1638 10000mAh", "Anker A1695 25000mAh") == [
        "Different model codes: A1638 vs A1695", "Different capacity: 10000 mAh vs 25000 mAh"]
    assert match_reasons("Sony headphones", "Sony WH-1000XM5 headphones") == []
