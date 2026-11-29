"""Score product ideas and do the profit math before you build anything.

Input is a CSV you fill in from supplier listings and your own research.
Nothing here calls the internet: the numbers are only as good as what you type.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

# Card fees for a typical US store (Shopify Payments Basic, Stripe standard).
# Change them if your processor charges something else.
PAYMENT_PCT = 0.029
PAYMENT_FIXED = 0.30

REQUIRED_COLUMNS = {
    "name",
    "cost",  # landed cost per unit: product + shipping to the customer
    "price",  # what you will charge
    "shipping_days",  # worst-case days to the customer's door
    "wow",  # 1-5: does it stop the scroll in the first second?
    "problem",  # 1-5: does it fix a real, annoying problem?
    "demo",  # 1-5: can you show it working in a 10-second clip?
    "competition",  # 1-5: how saturated is it (5 = everyone sells it)
}

TRENDS = {"rising": 1.0, "flat": 0.0, "falling": -1.0}


@dataclass
class Product:
    name: str
    cost: float
    price: float
    shipping_days: int
    wow: int
    problem: int
    demo: int
    competition: int
    trend: str = "flat"
    fragile: bool = False
    notes: str = ""

    # Unit economics -------------------------------------------------------
    @property
    def fees(self) -> float:
        return self.price * PAYMENT_PCT + PAYMENT_FIXED

    @property
    def profit_before_ads(self) -> float:
        """What one sale leaves you after product, shipping and card fees."""
        return self.price - self.cost - self.fees

    @property
    def margin(self) -> float:
        return self.profit_before_ads / self.price if self.price else 0.0

    @property
    def markup(self) -> float:
        return self.price / self.cost if self.cost else 0.0

    @property
    def breakeven_cpa(self) -> float:
        """Most you can spend to win one customer and still not lose money."""
        return max(self.profit_before_ads, 0.0)

    @property
    def breakeven_roas(self) -> float | None:
        """Ad return you need just to break even (revenue / ad spend)."""
        if self.breakeven_cpa <= 0:
            return None
        return self.price / self.breakeven_cpa


@dataclass
class Result:
    product: Product
    score: float
    disqualified: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        if self.disqualified:
            return "SKIP"
        if self.score >= 70:
            return "TEST"
        if self.score >= 55:
            return "MAYBE"
        return "SKIP"


def _rating(value: str, column: str, row: int) -> int:
    n = int(float(value))
    if not 1 <= n <= 5:
        raise ValueError(f"row {row}: {column} must be 1-5, got {value!r}")
    return n


def load_products(path: str | Path) -> list[Product]:
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path}: missing columns: {', '.join(sorted(missing))}")
        products = []
        for i, raw in enumerate(reader, start=2):
            row = {k.strip(): (v or "").strip() for k, v in raw.items() if k}
            if not row.get("name"):
                continue
            trend = (row.get("trend") or "flat").lower()
            if trend not in TRENDS:
                raise ValueError(f"row {i}: trend must be rising, flat or falling")
            products.append(
                Product(
                    name=row["name"],
                    cost=float(row["cost"]),
                    price=float(row["price"]),
                    shipping_days=int(float(row["shipping_days"])),
                    wow=_rating(row["wow"], "wow", i),
                    problem=_rating(row["problem"], "problem", i),
                    demo=_rating(row["demo"], "demo", i),
                    competition=_rating(row["competition"], "competition", i),
                    trend=trend,
                    fragile=row.get("fragile", "").lower() in {"1", "yes", "true", "y"},
                    notes=row.get("notes", ""),
                )
            )
    return products


def score(p: Product) -> Result:
    disq: list[str] = []
    warn: list[str] = []

    if p.price < 20:
        disq.append("price under $20 leaves too little room for ads")
    if p.margin < 0.40:
        disq.append(f"margin {p.margin:.0%} is under 40%")
    if p.shipping_days > 15:
        disq.append(f"{p.shipping_days}-day shipping drives refunds and chargebacks")
    if p.fragile:
        warn.append("fragile: expect breakage claims, budget for replacements")
    if p.markup < 3:
        warn.append(f"markup {p.markup:.1f}x; 3x or more is safer")
    if p.competition >= 4:
        warn.append("crowded: you need a fresh angle, not the same video everyone posts")
    if p.trend == "falling":
        warn.append("interest is falling")

    # Weighted 0-100. Content-ability matters most for organic traffic.
    margin_pts = min(p.margin / 0.70, 1.0) * 25  # 70%+ margin earns full points
    content_pts = (p.wow + p.demo) / 10 * 30
    problem_pts = p.problem / 5 * 20
    competition_pts = (5 - p.competition) / 4 * 15
    trend_pts = (TRENDS[p.trend] + 1) / 2 * 10
    total = margin_pts + content_pts + problem_pts + competition_pts + trend_pts
    if p.shipping_days > 10:
        total -= 5
        warn.append("10+ day shipping: say it clearly on the product page")

    return Result(product=p, score=round(total, 1), disqualified=disq, warnings=warn)


def rank(products: list[Product]) -> list[Result]:
    results = [score(p) for p in products]
    return sorted(results, key=lambda r: (not r.disqualified, r.score), reverse=True)


def report(results: list[Result]) -> str:
    lines = [
        "| # | Product | Verdict | Score | Price | Profit/sale before ads | Margin | Max ad cost per sale | Break-even ROAS |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(results, 1):
        p = r.product
        roas = f"{p.breakeven_roas:.2f}" if p.breakeven_roas else "n/a"
        lines.append(
            f"| {i} | {p.name} | **{r.verdict}** | {r.score} | ${p.price:.2f} | "
            f"${p.profit_before_ads:.2f} | {p.margin:.0%} | ${p.breakeven_cpa:.2f} | {roas} |"
        )
    notes = []
    for r in results:
        items = [f"skip: {d}" for d in r.disqualified] + r.warnings
        if items:
            notes.append(f"- **{r.product.name}**: " + "; ".join(items))
    if notes:
        lines += ["", "Notes:", *notes]
    lines += [
        "",
        "TEST = worth a small test. MAYBE = only with a strong angle. SKIP = the math or logistics fail.",
        "Max ad cost per sale is your break-even. Aim to win customers for half of it.",
    ]
    return "\n".join(lines)
