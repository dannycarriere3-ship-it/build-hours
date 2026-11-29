"""Turn your product brief into store copy and short-video scripts with Claude."""

from __future__ import annotations

import json

from . import llm
from .models import Brief, Bundle, CopyDraft, ScriptSet, Store

RULES = """Hard rules:
- Use only the facts given. Never invent numbers, studies, awards, ratings, customer counts or reviews.
- No medical, health, safety, income or "guaranteed" claims unless a fact states it word for word.
- No fake urgency: no countdowns, "only 3 left", or "sale ends tonight".
- Do not mention or imitate any other brand, store or creator.
- Plain, specific words. Short sentences. Write like a person, not an ad.
- State the real shipping time honestly when it comes up."""

COPY_SYSTEM = f"""You write product page copy for a small online store that sells one product.
Your job is copy that converts because it is clear and believable.

{RULES}

Shape:
- tagline: under 8 words.
- headline: under 10 words, the main outcome for the buyer.
- subheadline: one or two sentences on who it is for and why it is different.
- benefits: exactly 4. Title under 6 words, body one or two sentences, each tied to a given fact.
- how_it_works: 3 short steps.
- faq: 6 questions real buyers ask before paying: shipping time, returns, what is in the box, \
sizing or compatibility, care, and one product-specific worry. Answer from the facts and policies; \
if a fact is missing, say to contact support instead of guessing.
- seo_title under 60 characters, seo_description under 155 characters."""

SCRIPTS_SYSTEM = f"""You plan short vertical videos (TikTok, Reels, Shorts) that sell one product \
through organic posts, filmed by one person with a phone.

{RULES}

For each script:
- angle: the idea in a few words (problem/solution, before/after, unboxing, "things I didn't know I needed", \
gift idea, myth vs fact, day-in-the-life, reply to a common question).
- hook: what is seen and said in the first 2 seconds. It must make sense with the sound off.
- shots: 4 to 7 shots totalling 15-30 seconds. Say exactly what to film.
- call_to_action: soft, e.g. "link in bio". No pressure tactics.
- caption: one or two lines. hashtags: 3 to 5, specific to the niche, no generic #fyp spam.
Every script must use a different angle and a different hook."""


def _brief_text(brief: Brief) -> str:
    return json.dumps(brief.model_dump(exclude={"images"}), indent=2)


def write_copy(brief: Brief, *, client=None) -> CopyDraft:
    draft = llm.ask(
        COPY_SYSTEM,
        "Write the product page copy for this brief.\n\n" + _brief_text(brief),
        CopyDraft,
        client=client,
    )
    if len(draft.benefits) < 3 or len(draft.faq) < 4 or not draft.how_it_works:
        raise llm.ClaudeError("Draft came back too thin; run it again.")
    return draft


def write_scripts(brief: Brief, count: int = 10, *, client=None) -> ScriptSet:
    result = llm.ask(
        SCRIPTS_SYSTEM,
        f"Write {count} scripts for this product.\n\n" + _brief_text(brief),
        ScriptSet,
        client=client,
        max_tokens=32000,
    )
    if not result.scripts:
        raise llm.ClaudeError("No scripts came back; run it again.")
    return result


def bundles_from_brief(brief: Brief) -> list[Bundle]:
    """Labels and badges come from the math, not from the model."""
    single = brief.price
    out = []
    best_saving, best_id = 0.0, None
    for b in sorted(brief.bundles, key=lambda x: x.quantity):
        bid = f"x{b.quantity}"
        label = "1 pack" if b.quantity == 1 else f"{b.quantity} pack"
        saving = 1 - (b.price / b.quantity) / single
        badge = None
        if saving >= 0.05:
            badge = f"Save {saving:.0%}"
            if saving > best_saving:
                best_saving, best_id = saving, bid
        out.append(Bundle(id=bid, label=label, quantity=b.quantity, price=b.price,
                          badge=badge, checkout_url=b.checkout_url))
    if best_id and len(out) > 2:
        for b in out:
            if b.id == best_id:
                b.badge = f"Best value · {b.badge}"
    return out


def assemble(brief: Brief, draft: CopyDraft) -> Store:
    from .models import Image

    return Store(
        brand=brief.brand,
        tagline=draft.tagline,
        accent_color=brief.accent_color,
        currency=brief.currency,
        product_name=brief.product_name,
        headline=draft.headline,
        subheadline=draft.subheadline,
        price=brief.price,
        compare_at_price=brief.compare_at_price,
        images=[Image(src=s, alt=f"{brief.product_name} photo {i}")
                for i, s in enumerate(brief.images, 1)],
        benefits=draft.benefits,
        how_it_works=draft.how_it_works,
        specs=brief.specs,
        in_the_box=brief.in_the_box,
        bundles=bundles_from_brief(brief),
        faq=draft.faq,
        reviews=[],
        policies=brief.policies,
        seo_title=draft.seo_title,
        seo_description=draft.seo_description,
    )


def scripts_markdown(product: str, scripts: ScriptSet) -> str:
    out = [f"# Video scripts: {product}", ""]
    for i, s in enumerate(scripts.scripts, 1):
        out += [f"## {i}. {s.angle}", "", f"**Hook:** {s.hook}", "",
                "| Time | Film this | On-screen text | Voiceover |", "|---|---|---|---|"]
        for sh in s.shots:
            cells = [sh.seconds, sh.visual, sh.on_screen_text, sh.voiceover]
            out.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
        out += ["", f"**Call to action:** {s.call_to_action}", "",
                f"**Caption:** {s.caption} {' '.join(s.hashtags)}", ""]
    return "\n".join(out)
