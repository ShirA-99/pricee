"""ML plumbing with fake encoders (no model downloads). Skipped when the [ml] extra isn't installed."""

import io
from decimal import Decimal

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("faiss")
pytest.importorskip("PIL")

from PIL import Image  # noqa: E402

from app.config import Settings  # noqa: E402
from app.schemas import InputType, Platform, SourceProduct  # noqa: E402
from app.visual.index import VisualIndex  # noqa: E402
from tests.conftest import listing  # noqa: E402

DIM = 512


def unit(seed: int) -> "np.ndarray":
    vector = np.random.default_rng(seed).normal(size=DIM).astype("float32")
    return vector / np.linalg.norm(vector)


def png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (32, 32), (200, 30, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


class FakeEncoders:
    """Titles map to fixed vectors; every image maps to the same vector."""

    def __init__(self, image_vector: "np.ndarray") -> None:
        self.image_vector = image_vector

    def text(self, texts):
        return np.stack([unit(0) if "anker" in t else unit(1) for t in texts])

    def images(self, images):
        return np.stack([self.image_vector for _ in images])

    def clip_text(self, texts):
        return np.stack([self.image_vector if "power bank" in t or "Anker" in t else unit(9 + i)
                         for i, t in enumerate(texts)])


class FakeImages:
    def __init__(self, vector) -> None:
        self.vector = vector

    async def for_urls(self, urls):
        return [self.vector if u else None for u in urls]

    async def for_bytes(self, data):
        return self.vector


def test_visual_index_add_search_and_reload(tmp_path) -> None:
    index = VisualIndex(tmp_path, save_every=1)
    items = [listing(Platform.LAZADA, str(i), f"item {i}", "10.00") for i in range(3)]
    assert index.add(items, [unit(i) for i in range(3)]) == 3
    assert index.add(items[:1], [unit(0)]) == 0  # already indexed
    score, meta = index.search(unit(2), k=1)[0]
    assert meta["product_id"] == "2" and score == pytest.approx(1.0, abs=1e-5)
    assert len(VisualIndex(tmp_path)) == 3  # persisted


async def test_ml_matcher_combines_title_and_image() -> None:
    from app.matching.ml_matcher import MlMatcher

    settings = Settings()
    matcher = MlMatcher(settings, FakeEncoders(unit(5)), FakeImages(unit(5)), translator=None)
    source = SourceProduct(input_type=InputType.LINK, title="Anker Zolo power bank", image_url="https://x/s.jpg")
    same = listing(Platform.LAZADA, "1", "Anker Zolo power bank", "99.00", image_url="https://x/1.jpg")
    other = listing(Platform.LAZADA, "2", "Kitchen dish rack", "9.00")  # no image → image component skipped
    first, second = await matcher.score_many(source, [same, other])
    assert first.image == 1.0 and first.title == 1.0 and not first.low_confidence
    assert second.image is None and second.low_confidence


async def test_visual_search_uses_close_index_hit(tmp_path) -> None:
    from app.visual.search import VisualSearch

    vector = unit(7)
    index = VisualIndex(tmp_path)
    index.add([listing(Platform.SHOPEE, "9", "Anker Zolo Power Bank 10000mAh", "99.00", brand_model="Anker",
                       category="electronics", shipping_fee=Decimal(0))], [vector])
    search = VisualSearch(Settings(), FakeEncoders(vector), FakeImages(vector), index)
    source = await search.describe(png())
    assert source.input_type == InputType.IMAGE
    assert source.title == "Anker Zolo Power Bank 10000mAh" and source.brand_model == "Anker"
    assert source.note and "shopee" in source.note


async def test_visual_search_falls_back_to_zero_shot(tmp_path) -> None:
    from app.visual.search import VisualSearch

    vector = unit(7)
    search = VisualSearch(Settings(), FakeEncoders(vector), FakeImages(vector), VisualIndex(tmp_path))
    source = await search.describe(png())
    assert source.title == "Anker power bank" and source.category == "electronics"
    assert source.search_terms == "anker power bank"
    assert len(source.alternatives) == 3 and all(a.startswith("Anker ") for a in source.alternatives)


class FakeIdentifier:
    def __init__(self, result) -> None:
        self.result = result

    async def identify(self, image):
        return self.result


async def test_google_identification_comes_first(tmp_path) -> None:
    from app.visual.google_vision import Identification
    from app.visual.search import VisualSearch

    vector = unit(7)
    found = Identification(name="Anker Zolo Power Bank A1688", alternatives=["Anker Zolo 20000mAh"], brand=None)
    search = VisualSearch(Settings(), FakeEncoders(vector), FakeImages(vector), VisualIndex(tmp_path),
                          identifier=FakeIdentifier(found))
    source = await search.describe(png())
    assert source.title == "Anker Zolo Power Bank A1688" and source.brand_model == "Anker"
    assert source.alternatives == ["Anker Zolo 20000mAh"] and "Google Cloud Vision" in source.note


async def test_google_failure_falls_back_and_name_override_skips_identification(tmp_path) -> None:
    from app.visual.search import VisualSearch

    vector = unit(7)
    search = VisualSearch(Settings(), FakeEncoders(vector), FakeImages(vector), VisualIndex(tmp_path),
                          identifier=FakeIdentifier(None))
    assert (await search.describe(png())).title == "Anker power bank"  # zero-shot fallback
    chosen = await search.describe(png(), name="Baseus 65W GaN charger")
    assert chosen.title == "Baseus 65W GaN charger" and chosen.brand_model == "Baseus"
    assert chosen.search_terms == "baseus 65w gan charger"
