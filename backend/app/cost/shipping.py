"""Rule-based shipping estimates (Doc I §1.3.4: published domestic rates and forwarder rate tables)."""

import math
from decimal import Decimal
from pathlib import Path

import yaml

from app.schemas import Platform

DEFAULT_RULES = Path(__file__).with_name("shipping_rules.yaml")


class ShippingRules:
    def __init__(self, rules: dict) -> None:
        self._rules = rules

    @classmethod
    def load(cls, path: Path = DEFAULT_RULES) -> "ShippingRules":
        with path.open(encoding="utf-8") as f:
            return cls(yaml.safe_load(f))

    def weight_kg(self, category: str | None) -> float:
        weights = self._rules["category_weight_kg"]
        return float(weights.get(category or "default", weights["default"]))

    def estimate_myr(self, platform: Platform, category: str | None, cny_to_myr: Decimal | None) -> Decimal:
        """Estimated delivery cost to Malaysia in MYR. `cny_to_myr` is required for Taobao."""
        weight = self.weight_kg(category)
        extra_kg = max(0, math.ceil(weight) - 1)

        if platform in (Platform.SHOPEE, Platform.LAZADA, Platform.TIKTOK):
            rule = self._rules["domestic"][platform.value]
            return _money(rule["first_kg"]) + extra_kg * _money(rule["additional_kg"])

        rule = self._rules["cross_border"][platform.value]
        total = _money(rule["first_kg"]) + extra_kg * _money(rule["additional_kg"])
        if "china_domestic_cny" in rule:
            if cny_to_myr is None:
                raise ValueError("A CNY→MYR rate is needed to estimate Taobao shipping.")
            total += _money(rule["china_domestic_cny"]) * cny_to_myr
        return total


def _money(value: float | str) -> Decimal:
    return Decimal(str(value))
