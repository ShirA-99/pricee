"""'Popular to compare': well-known products remember their latest name search and lead the home page grid."""

from decimal import Decimal

import httpx

from app.main import create_app
from app.schemas import InputType, Platform
from app.services.container import build_services
from tests.conftest import FakeAdapter, listing


def services_with(settings, fx, image: str | None = "https://img.test/a1638.jpg"):
    found = [listing(Platform.LAZADA, "7", "Anker A1638 Nano Power Bank 10000mAh 30W", "120.00",
                     shipping_fee=Decimal("4.90"), image_url=image)]
    return build_services(settings, fx=fx, adapters={Platform.LAZADA: FakeAdapter(Platform.LAZADA, found)})


async def search(services, name: str):
    job = services.jobs.create(InputType.TEXT)
    await services.comparison.compare_text(job, name)
    return job


async def test_listed_product_is_remembered_with_its_best_deal(settings, fx) -> None:
    services = services_with(settings, fx)
    job = await search(services, "  anker a1638   POWER bank ")  # spacing and case don't matter
    best = next(r for r in job.results if r.is_best_deal)
    [entry] = services.popular.entries()
    assert entry.query == "Anker A1638 power bank" and entry.category == "electronics"
    assert entry.platform == Platform.LAZADA and entry.best_total_myr == best.landed_cost.total_myr
    assert services.popular.entries("beauty") == []


async def test_other_names_and_listings_without_photos_are_not_remembered(settings, fx) -> None:
    services = services_with(settings, fx)
    await search(services, "Anker power bank 20000mAh")  # not on the list
    assert services.popular.entries() == []
    services = services_with(settings, fx, image=None)
    await search(services, "Anker A1638 power bank")  # a card needs a photo
    assert services.popular.entries() == []


async def test_featured_puts_popular_products_first_with_their_search_name(settings, fx) -> None:
    services = services_with(settings, fx)
    await search(services, "Anker A1638 power bank")
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(services)), base_url="http://test")
    [card] = (await client.get("/api/featured")).json()
    assert card["query"] == "Anker A1638 power bank" and card["currency"] == "MYR"
    assert card["platform"] == "lazada" and card["image_url"] == "https://img.test/a1638.jpg"
    assert (await client.get("/api/featured?category=fashion")).json() == []
