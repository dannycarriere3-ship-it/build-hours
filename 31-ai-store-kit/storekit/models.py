"""Data shapes for the store config, the product brief, and Claude's drafts."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# What Claude writes. No defaults and no numeric constraints, so the JSON
# schema works with strict structured outputs. Counts are checked afterwards.
# ---------------------------------------------------------------------------


class Benefit(_Strict):
    title: str
    body: str


class FAQ(_Strict):
    q: str
    a: str


class CopyDraft(_Strict):
    tagline: str
    headline: str
    subheadline: str
    benefits: list[Benefit]
    how_it_works: list[str]
    faq: list[FAQ]
    seo_title: str
    seo_description: str


class Shot(_Strict):
    seconds: str  # e.g. "0-2"
    visual: str
    on_screen_text: str
    voiceover: str


class VideoScript(_Strict):
    angle: str
    hook: str
    shots: list[Shot]
    call_to_action: str
    caption: str
    hashtags: list[str]


class ScriptSet(_Strict):
    scripts: list[VideoScript]


# ---------------------------------------------------------------------------
# What you write: the facts. Prices and claims come from you, never the model.
# ---------------------------------------------------------------------------


class BundleIn(_Strict):
    quantity: int = Field(ge=1)
    price: float = Field(gt=0)
    checkout_url: str = ""


class Policies(_Strict):
    shipping_days_min: int = Field(ge=1)
    shipping_days_max: int = Field(ge=1)
    returns_days: int = Field(ge=0)
    support_email: str


class Spec(_Strict):
    label: str
    value: str


class Brief(_Strict):
    brand: str
    accent_color: str = "#c2482a"
    product_name: str
    what_it_does: str
    audience: str
    facts: list[str]  # true, checkable statements only
    specs: list[Spec] = []
    in_the_box: list[str] = []
    price: float = Field(gt=0)
    compare_at_price: float | None = None
    currency: str = "USD"
    bundles: list[BundleIn]
    policies: Policies
    images: list[str] = []


# ---------------------------------------------------------------------------
# The finished store config the page renders.
# ---------------------------------------------------------------------------


class Image(_Strict):
    src: str
    alt: str


class Bundle(_Strict):
    id: str
    label: str
    quantity: int
    price: float
    badge: str | None = None
    checkout_url: str = ""


class Review(_Strict):
    name: str
    rating: int = Field(ge=1, le=5)
    body: str
    verified: bool = False


class Store(_Strict):
    brand: str
    tagline: str
    accent_color: str
    currency: str = "USD"
    product_name: str
    headline: str
    subheadline: str
    price: float
    compare_at_price: float | None = None
    images: list[Image] = []
    benefits: list[Benefit]
    how_it_works: list[str]
    specs: list[Spec] = []
    in_the_box: list[str] = []
    bundles: list[Bundle]
    faq: list[FAQ]
    reviews: list[Review] = []  # real customer reviews only; empty hides the section
    policies: Policies
    seo_title: str
    seo_description: str
