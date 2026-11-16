"""Parse publicly shown shop-voucher text such as 'RM5 off min. spend RM50' into ShopVoucher records.

Only fixed-amount vouchers are understood; percentage vouchers, coins and account-only offers are ignored
because their value can't be known without the shopper's account (Doc I §1.3.4: publicly visible only).
"""

import re
from decimal import Decimal

from app.schemas import ShopVoucher

_AMOUNT = r"RM\s?(\d[\d,]*(?:\.\d+)?)"
_OFF = re.compile(rf"{_AMOUNT}\s*off", re.IGNORECASE)
_MIN_SPEND = re.compile(rf"min(?:imum)?\.?\s*(?:spend|purchase|order)?\s*(?:of\s*)?{_AMOUNT}", re.IGNORECASE)
_LOOKAHEAD = 60  # characters after "RMx off" searched for its minimum spend


def _money(value: str) -> Decimal:
    return Decimal(value.replace(",", ""))


def parse_vouchers(text: str) -> list[ShopVoucher]:
    offers = list(_OFF.finditer(text))
    vouchers: list[ShopVoucher] = []
    for i, offer in enumerate(offers):
        # the minimum spend belongs to this voucher only if it appears before the next voucher starts
        end = offers[i + 1].start() if i + 1 < len(offers) else len(text)
        minimum = _MIN_SPEND.search(text[offer.end():min(end, offer.end() + _LOOKAHEAD)])
        voucher = ShopVoucher(
            amount=_money(offer.group(1)),
            min_spend=_money(minimum.group(1)) if minimum else Decimal(0),
            label=text[offer.start():offer.end() + (minimum.end() if minimum else 0)].strip()[:80],
        )
        if voucher not in vouchers:
            vouchers.append(voucher)
    return vouchers
