"""Rule-based buying advice and review insights: always available, instant and free.

These rules decide the facts (which listing to buy, the trade-offs, what reviews praise or criticise). The AI
writers (Claude, or the local model) only reword them, so the numbers shown are never invented.
"""

from decimal import Decimal

from app.schemas import Advice, ComparisonJob, Platform, RankedResult, ReviewInsight, ReviewSet

NAMES = {Platform.SHOPEE: "Shopee", Platform.LAZADA: "Lazada", Platform.TAOBAO: "Taobao",
         Platform.ALIEXPRESS: "AliExpress", Platform.TIKTOK: "TikTok Shop"}

# What shoppers comment on, with words in English, Malay and Chinese (reviews come in all three).
ASPECTS: dict[str, tuple[str, ...]] = {
    "quality": ("quality", "kualiti", "berkualiti", "质量", "品质", "solid", "sturdy", "kukuh"),
    "fast delivery": ("fast delivery", "fast shipping", "arrived quickly", "cepat sampai", "penghantaran cepat",
                      "laju", "发货快", "物流快"),
    "slow delivery": ("slow delivery", "late", "lambat", "took long", "lama sampai", "发货慢"),
    "packaging": ("packaging", "packed", "bungkus", "pembungkusan", "包装"),
    "value for money": ("value", "worth", "berbaloi", "murah", "cheap", "affordable", "划算", "性价比"),
    "works as described": ("as described", "original", "genuine", "ori", "asli", "正品", "same as picture",
                           "sama macam gambar"),
    "battery and charging": ("battery", "charging", "charge", "bateri", "cas", "mah", "充电", "电池"),
    "size": ("compact", "small", "light", "kecil", "ringan", "小巧", "轻"),
    "defects": ("broken", "rosak", "defect", "damaged", "not working", "tak berfungsi", "坏", "fake", "palsu",
                "tiruan", "假"),
}
NEGATIVE_ONLY = {"slow delivery", "defects"}

TEXT = {
    "en": {
        "buy": "Buy from {platform}: RM{total} is the lowest true total among strong matches.",
        "none": "No listing is a strong match, so Pricee doesn't recommend one. Check the possible matches first.",
        "save": "That is RM{saving} less than your link on {platform}.",
        "faster": "Need it sooner? {platform} delivers in {days} days for RM{extra} more.",
        "rated": "Best rated strong match: {platform}, {rating} stars from {count} reviews.",
        "estimated": "Shipping for {platform} is an estimate; check it on the seller's page.",
        "too_cheap": "{n} listing(s) look too cheap compared with the rest and were left out of the recommendation.",
        "reviews": "{rating} stars from {count} reviews; {positive}% of recent reviews are positive.",
        "reviews_rating_only": "{rating} stars from {count} reviews ({platform} shows ratings only, not review texts).",
        "reviews_not_read": "{rating} stars from {count} reviews (the review texts couldn't be read this time; "
                            "Refresh prices tries again).",
        "no_reviews": "No reviews yet.",
        "praise": "Shoppers praise: {list}.",
        "complain": "Complaints mention: {list}.",
    },
    "ms": {
        "buy": "Beli dari {platform}: RM{total} ialah jumlah sebenar terendah antara padanan kukuh.",
        "none": "Tiada penyenaraian yang padan dengan kukuh, jadi Pricee tidak mengesyorkan mana-mana. "
                "Semak padanan mungkin dahulu.",
        "save": "Itu RM{saving} lebih murah daripada pautan anda di {platform}.",
        "faster": "Perlu cepat? {platform} menghantar dalam {days} hari dengan RM{extra} lebih.",
        "rated": "Padanan kukuh dengan penilaian terbaik: {platform}, {rating} bintang daripada {count} ulasan.",
        "estimated": "Kos penghantaran untuk {platform} ialah anggaran; semak di halaman penjual.",
        "too_cheap": "{n} penyenaraian kelihatan terlalu murah berbanding yang lain dan tidak disyorkan.",
        "reviews": "{rating} bintang daripada {count} ulasan; {positive}% ulasan terkini positif.",
        "reviews_rating_only": "{rating} bintang daripada {count} ulasan ({platform} hanya menunjukkan penilaian, "
                               "bukan teks ulasan).",
        "reviews_not_read": "{rating} bintang daripada {count} ulasan (teks ulasan tidak dapat dibaca kali ini; "
                            "Muat semula harga akan mencuba lagi).",
        "no_reviews": "Belum ada ulasan.",
        "praise": "Pembeli memuji: {list}.",
        "complain": "Aduan menyebut: {list}.",
    },
    "zh": {
        "buy": "建议在 {platform} 购买：RM{total} 是高度匹配中最低的真实总价。",
        "none": "没有高度匹配的商品，因此 Pricee 不作推荐。请先查看可能匹配的商品。",
        "save": "比您在 {platform} 的链接便宜 RM{saving}。",
        "faster": "需要更快收到？{platform} 只需 {days} 天送达，多付 RM{extra}。",
        "rated": "评价最好的高度匹配：{platform}，{count} 条评价，{rating} 星。",
        "estimated": "{platform} 的运费为估算值，请在卖家页面确认。",
        "too_cheap": "有 {n} 个商品价格明显低于其他商品，未被推荐。",
        "reviews": "{count} 条评价，{rating} 星；近期评价中 {positive}% 为好评。",
        "reviews_rating_only": "{count} 条评价，{rating} 星（{platform} 只显示评分，不显示评价内容）。",
        "reviews_not_read": "{count} 条评价，{rating} 星（这次未能读取评价内容；点击“刷新价格”可重试）。",
        "no_reviews": "暂无评价。",
        "praise": "买家称赞：{list}。",
        "complain": "差评提到：{list}。",
    },
}
ASPECT_NAMES = {
    "ms": {"quality": "kualiti", "fast delivery": "penghantaran cepat", "slow delivery": "penghantaran lambat",
           "packaging": "pembungkusan", "value for money": "berbaloi", "works as described": "sama seperti diterangkan",
           "battery and charging": "bateri dan pengecasan", "size": "saiz", "defects": "kerosakan"},
    "zh": {"quality": "质量", "fast delivery": "发货快", "slow delivery": "发货慢", "packaging": "包装",
           "value for money": "性价比", "works as described": "与描述一致", "battery and charging": "电池与充电",
           "size": "尺寸", "defects": "质量问题"},
}


def _t(language: str, key: str, **values: object) -> str:
    return TEXT.get(language, TEXT["en"])[key].format(**values)


def _aspect(language: str, name: str) -> str:
    return ASPECT_NAMES.get(language, {}).get(name, name)


def _rm(sen_or_decimal: Decimal) -> str:
    return f"{sen_or_decimal:.2f}"


def review_insight(reviews: ReviewSet, language: str = "en") -> ReviewInsight:
    texts = [(r.rating, r.text.lower()) for r in reviews.reviews]
    if reviews.distribution and sum(reviews.distribution.values()):
        total = sum(reviews.distribution.values())
        positive = round(100 * (reviews.distribution.get(5, 0) + reviews.distribution.get(4, 0)) / total)
    elif texts:
        positive = round(100 * sum(1 for rating, _ in texts if rating >= 4) / len(texts))
    else:
        positive = None

    pros, cons = [], []
    for name, words in ASPECTS.items():
        good = sum(1 for rating, text in texts if rating >= 4 and any(w in text for w in words))
        bad = sum(1 for rating, text in texts if rating <= 2 and any(w in text for w in words))
        if name in NEGATIVE_ONLY:
            good, bad = 0, good + bad
        if good >= 2 or (texts and good >= max(1, len(texts) // 4)):
            pros.append(_aspect(language, name))
        if bad >= 1:
            cons.append(_aspect(language, name))

    rating = f"{reviews.rating:.1f}" if reviews.rating else "–"
    if not reviews.count and not texts:
        summary = _t(language, "no_reviews")
    elif positive is None:
        key = "reviews_not_read" if reviews.missing_texts == "not_read" else "reviews_rating_only"
        summary = _t(language, key, rating=rating, count=reviews.count, platform=NAMES[reviews.platform])
    else:
        summary = _t(language, "reviews", rating=rating, count=reviews.count or len(texts), positive=positive)
    if pros:
        summary += " " + _t(language, "praise", list=", ".join(pros[:3]))
    if cons:
        summary += " " + _t(language, "complain", list=", ".join(cons[:3]))
    return ReviewInsight(source="rules", rating=reviews.rating, count=reviews.count, distribution=reviews.distribution,
                         summary=summary, pros=pros[:4], cons=cons[:4], sample_size=len(texts))


def _strong(job: ComparisonJob) -> list[RankedResult]:
    return [r for r in job.results if r.match.strong]


def advice(job: ComparisonJob, language: str = "en") -> Advice:
    best = next((r for r in job.results if r.is_best_deal), None)
    points: list[str] = []
    if best is None:
        return Advice(source="rules", headline=_t(language, "none"), points=points)

    name = NAMES[best.listing.platform]
    headline = _t(language, "buy", platform=name, total=_rm(best.landed_cost.total_myr))
    source = next((r for r in job.results if r.is_source), None)
    if source is not None and source is not best and source.landed_cost.total_myr > best.landed_cost.total_myr:
        points.append(_t(language, "save", saving=_rm(source.landed_cost.total_myr - best.landed_cost.total_myr),
                         platform=NAMES[source.listing.platform]))

    strong = _strong(job)
    quicker = [r for r in strong if r.listing.delivery_max_days and best.listing.delivery_max_days
               and r.listing.delivery_max_days < best.listing.delivery_max_days]
    if quicker:
        fast = min(quicker, key=lambda r: (r.listing.delivery_max_days, r.landed_cost.total_myr))
        days = f"{fast.listing.delivery_min_days or fast.listing.delivery_max_days}–{fast.listing.delivery_max_days}"
        points.append(_t(language, "faster", platform=NAMES[fast.listing.platform], days=days,
                         extra=_rm(fast.landed_cost.total_myr - best.landed_cost.total_myr)))

    rated = [r for r in strong if r.listing.rating and (r.listing.rating_count or 0) >= 20]
    if rated:
        top = max(rated, key=lambda r: (r.listing.rating, r.listing.rating_count or 0))
        if top is not best:
            points.append(_t(language, "rated", platform=NAMES[top.listing.platform],
                             rating=f"{top.listing.rating:.1f}", count=top.listing.rating_count))
    if best.landed_cost.shipping_estimated:
        points.append(_t(language, "estimated", platform=name))
    flagged = sum(1 for r in job.results if r.match.price_warning)
    if flagged:
        points.append(_t(language, "too_cheap", n=flagged))
    return Advice(source="rules", headline=headline, points=points[:4], pick_rank=best.rank)

