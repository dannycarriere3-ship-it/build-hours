"""Catch the mistakes that get stores banned, refunded or ignored before you launch."""

from __future__ import annotations

import re

from .models import Store

# Phrases that trigger ad rejections, payment holds or consumer-protection trouble.
RISKY = {
    r"\bcures?\b": "medical claim",
    r"\bheals?\b": "medical claim",
    r"\btreats?\b": "medical claim",
    r"\bfda\b": "regulatory claim",
    r"\bclinically\b": "needs a real study behind it",
    r"\bguarantee[ds]?\b": "only if you really offer it in your policy",
    r"\b(100%|risk[- ]free)\b": "absolute claim",
    r"#1\b|\bnumber one\b|\bbest[- ]selling\b": "ranking claim you can't prove",
    r"\bonly \d+ left\b|\bselling fast\b|\bends (tonight|today|soon)\b": "fake urgency",
    r"\bget rich\b|\bpassive income\b": "income claim",
    r"\bas seen on\b": "implies an endorsement",
}

PLACEHOLDER_URL = re.compile(r"^$|example\.com|your-|TODO|xxx", re.I)
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def contrast_with_white(hex_color: str) -> float:
    """WCAG contrast ratio of white text on this color."""
    def channel(v: int) -> float:
        x = v / 255
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    lum = 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
    return 1.05 / (lum + 0.05)


def _texts(store: Store) -> list[tuple[str, str]]:
    items = [
        ("tagline", store.tagline),
        ("headline", store.headline),
        ("subheadline", store.subheadline),
        ("seo_title", store.seo_title),
        ("seo_description", store.seo_description),
    ]
    items += [(f"benefit '{b.title}'", f"{b.title} {b.body}") for b in store.benefits]
    items += [(f"step {i}", s) for i, s in enumerate(store.how_it_works, 1)]
    items += [(f"faq '{f.q}'", f"{f.q} {f.a}") for f in store.faq]
    return items


def check(store: Store) -> tuple[list[str], list[str]]:
    """Return (errors, warnings). Errors should block launch."""
    errors: list[str] = []
    warnings: list[str] = []

    for where, text in _texts(store):
        for pattern, why in RISKY.items():
            m = re.search(pattern, text, re.I)
            if m:
                warnings.append(f"{where}: '{m.group(0)}' is a {why}")

    if store.compare_at_price is not None and store.compare_at_price <= store.price:
        errors.append("compare_at_price must be higher than price, or remove it")
    if store.compare_at_price and store.compare_at_price > store.price * 3:
        warnings.append("compare_at_price is over 3x price; only show a price you really charged")

    if not store.bundles:
        errors.append("add at least one bundle")
    for b in store.bundles:
        if PLACEHOLDER_URL.search(b.checkout_url):
            errors.append(f"bundle {b.label}: set a real checkout_url (Shopify cart link or Stripe Payment Link)")
        if b.quantity == 1 and abs(b.price - store.price) > 0.005:
            errors.append(f"bundle {b.label}: single-pack price {b.price} differs from price {store.price}")
        if b.quantity > 1 and b.price >= store.price * b.quantity:
            warnings.append(f"bundle {b.label}: costs the same or more than buying singles")

    p = store.policies
    if p.shipping_days_max < p.shipping_days_min:
        errors.append("shipping_days_max is lower than shipping_days_min")
    if p.shipping_days_max > 15:
        warnings.append("shipping over 15 days causes chargebacks; find a faster supplier or warehouse")
    if "@" not in p.support_email or "example" in p.support_email:
        errors.append("set a real support_email; card processors and Shopify require contact info")
    if p.returns_days < 14:
        warnings.append("returns under 14 days lowers trust; 30 days is the norm")

    if not store.images:
        warnings.append("no product photos: the page shows placeholder art; add your own photos or video stills")
    for img in store.images:
        if not img.alt.strip():
            warnings.append(f"image {img.src}: add alt text")

    if not HEX.match(store.accent_color):
        errors.append("accent_color must be a hex color like #c2482a")
    elif contrast_with_white(store.accent_color) < 4.5:
        warnings.append(
            f"accent_color {store.accent_color}: white button text is hard to read "
            f"(contrast {contrast_with_white(store.accent_color):.1f}, needs 4.5); pick a darker shade"
        )

    for r in store.reviews:
        if not r.verified:
            warnings.append(f"review from {r.name} is not marked verified; publish only real customer reviews")

    if len(store.seo_title) > 60:
        warnings.append(f"seo_title is {len(store.seo_title)} chars; keep it under 60")
    if len(store.seo_description) > 160:
        warnings.append(f"seo_description is {len(store.seo_description)} chars; keep it under 160")

    return errors, warnings
