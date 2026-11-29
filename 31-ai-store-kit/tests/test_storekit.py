import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from storekit import llm
from storekit.__main__ import main
from storekit.build import render
from storekit.check import check, contrast_with_white
from storekit.models import Brief, CopyDraft, ScriptSet, Store
from storekit.score import Product, load_products, rank, score
from storekit.writer import assemble, bundles_from_brief, scripts_markdown, write_copy, write_scripts

EXAMPLE = Path(__file__).resolve().parent.parent / "example"


def brief() -> Brief:
    return Brief.model_validate_json((EXAMPLE / "brief.json").read_text())


def store() -> Store:
    return Store.model_validate_json((EXAMPLE / "store.json").read_text())


# ---------------------------------------------------------------- scoring


def make(**kw):
    base = dict(name="x", cost=8, price=35, shipping_days=8, wow=4, problem=4, demo=4, competition=2)
    base.update(kw)
    return Product(**base)


def test_unit_economics():
    p = make(cost=10, price=40)
    fees = 40 * 0.029 + 0.30
    assert p.profit_before_ads == pytest.approx(40 - 10 - fees)
    assert p.breakeven_roas == pytest.approx(40 / p.profit_before_ads)


def test_disqualifiers():
    assert score(make(price=19)).verdict == "SKIP"
    assert score(make(cost=25, price=35)).verdict == "SKIP"  # margin under 40%
    assert score(make(shipping_days=20)).verdict == "SKIP"
    assert score(make()).verdict == "TEST"


def test_no_margin_has_no_roas():
    assert make(cost=40, price=35).breakeven_roas is None


def test_rank_puts_disqualified_last():
    results = rank([make(name="slow", shipping_days=30, wow=5, demo=5), make(name="ok")])
    assert [r.product.name for r in results] == ["ok", "slow"]


def test_load_example_csv():
    products = load_products(EXAMPLE / "products.csv")
    assert len(products) == 7
    assert any(p.fragile for p in products)


def test_csv_rejects_bad_rating(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("name,cost,price,shipping_days,wow,problem,demo,competition\nx,1,30,5,9,3,3,3\n")
    with pytest.raises(ValueError, match="wow must be 1-5"):
        load_products(f)


def test_csv_missing_columns(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("name,cost\nx,1\n")
    with pytest.raises(ValueError, match="missing columns"):
        load_products(f)


# ---------------------------------------------------------------- bundles + check


def test_bundle_labels_come_from_math():
    bundles = bundles_from_brief(brief())
    assert [b.label for b in bundles] == ["1 pack", "2 pack", "3 pack"]
    assert bundles[0].badge is None
    assert bundles[1].badge == "Save 14%"
    assert bundles[2].badge == "Best value · Save 24%"


def test_example_store_is_flagged_until_checkout_is_real():
    errors, _ = check(store())
    assert any("checkout_url" in e for e in errors)
    assert any("support_email" in e for e in errors)


def test_ready_store_passes():
    s = store()
    for b in s.bundles:
        b.checkout_url = f"https://checkout.stripe.com/c/pay/{b.id}"
    s.policies.support_email = "help@duskwell.co"
    errors, warnings = check(s)
    assert errors == []
    assert warnings == ["no product photos: the page shows placeholder art; add your own photos or video stills"]


def test_risky_claims_are_flagged():
    s = store()
    s.headline = "The #1 lamp that cures insomnia, only 3 left!"
    _, warnings = check(s)
    text = " ".join(warnings)
    assert "ranking claim" in text and "medical claim" in text and "fake urgency" in text


def test_price_rules():
    s = store()
    s.compare_at_price = s.price - 1
    errors, _ = check(s)
    assert any("compare_at_price" in e for e in errors)


def test_accent_contrast():
    assert contrast_with_white("#c2482a") >= 4.5
    s = store()
    s.accent_color = "#ffcc00"
    _, warnings = check(s)
    assert any("hard to read" in w for w in warnings)


# ---------------------------------------------------------------- build


def test_render_embeds_json_safely():
    s = store()
    s.faq[0].a = "</script><script>alert(1)</script>"
    page = render(s)
    assert "</script><script>alert(1)" not in page
    embedded = page.split('type="application/json">', 1)[1].split("</script>", 1)[0]
    assert json.loads(embedded)["faq"][0]["a"].startswith("</script>")
    assert "__" not in page.split("<body>")[0]  # every placeholder in <head> was filled


def test_cli_build_and_check(tmp_path, capsys):
    assert main(["build", str(EXAMPLE / "store.json"), "-o", str(tmp_path)]) == 0
    assert {p.name for p in tmp_path.iterdir()} == {"index.html", "styles.css", "app.js"}
    assert main(["check", str(EXAMPLE / "store.json")]) == 1
    assert "ERROR" in capsys.readouterr().out


def test_cli_score(capsys):
    assert main(["score", str(EXAMPLE / "products.csv")]) == 0
    assert "| 1 |" in capsys.readouterr().out


# ---------------------------------------------------------------- Claude calls (faked)


class FakeClient:
    def __init__(self, payload, stop_reason="end_turn"):
        self.payload = payload
        self.stop_reason = stop_reason
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        text = json.dumps(self.payload)
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
        )


def copy_payload():
    s = store()
    return CopyDraft(
        tagline=s.tagline, headline=s.headline, subheadline=s.subheadline, benefits=s.benefits,
        how_it_works=s.how_it_works, faq=s.faq, seo_title=s.seo_title, seo_description=s.seo_description,
    ).model_dump()


def test_write_copy_request_shape():
    client = FakeClient(copy_payload())
    draft = write_copy(brief(), client=client)
    req = client.calls[0]
    assert req["model"] == "claude-opus-5-5"
    assert req["thinking"] == {"type": "adaptive"}
    assert req["fallbacks"] == "default"
    assert req["output_config"]["format"]["type"] == "json_schema"
    assert "Never invent" in req["system"]
    result = assemble(brief(), draft)
    assert result.price == 34.99 and result.reviews == []  # prices from the brief, no reviews


def test_strict_schema_is_closed():
    schema = llm.strict_schema(CopyDraft)
    assert schema["additionalProperties"] is False
    benefit = schema["$defs"]["Benefit"]
    assert benefit["additionalProperties"] is False and benefit["required"] == ["title", "body"]


def test_refusal_raises():
    with pytest.raises(llm.ClaudeError, match="declined"):
        write_copy(brief(), client=FakeClient(copy_payload(), stop_reason="refusal"))


def test_thin_copy_raises():
    payload = copy_payload()
    payload["faq"] = payload["faq"][:1]
    with pytest.raises(llm.ClaudeError, match="thin"):
        write_copy(brief(), client=FakeClient(payload))


def test_scripts_markdown():
    payload = {"scripts": [{
        "angle": "Before / after", "hook": "My bedroom at 9pm vs now",
        "shots": [{"seconds": "0-2", "visual": "Dark room | lamp off", "on_screen_text": "before",
                   "voiceover": ""}],
        "call_to_action": "Link in bio", "caption": "Evening glow", "hashtags": ["#roomdecor"],
    }]}
    result = write_scripts(brief(), 1, client=FakeClient(payload))
    assert isinstance(result, ScriptSet)
    md = scripts_markdown("Lamp", result)
    assert "Dark room / lamp off" in md and "#roomdecor" in md


# ---------------------------------------------------------------- inline build, new, launch


def test_inline_build_is_self_contained(tmp_path):
    from storekit.build import build

    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "a.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    s = store()
    from storekit.models import Image
    s.images = [Image(src="img/a.png", alt="lamp")]
    page = build(s, tmp_path / "out", images_from=tmp_path, inline=True).read_text()
    assert 'href="styles.css"' not in page and 'src="app.js"' not in page
    assert "data:image/png;base64," in page
    assert list((tmp_path / "out").iterdir()) == [tmp_path / "out" / "index.html"]


def test_new_scaffolds_and_refuses_overwrite(tmp_path, capsys):
    dest = tmp_path / "shop"
    assert main(["new", str(dest)]) == 0
    assert {p.name for p in dest.iterdir()} == {"brief.json", "products.csv", "images"}
    assert main(["new", str(dest)]) == 2


def test_launch_runs_whole_pipeline(tmp_path, monkeypatch, capsys):
    dest = tmp_path / "shop"
    main(["new", str(dest)])
    script = {"scripts": [{"angle": "a", "hook": "h", "shots": [], "call_to_action": "c",
                           "caption": "x", "hashtags": []}]}
    replies = iter([copy_payload(), script])
    monkeypatch.setattr(llm, "get_client", lambda: FakeClient(next(replies)))
    code = main(["launch", str(dest / "brief.json"), "-n", "1"])
    assert code == 1  # sample brief has no checkout links yet
    assert (dest / "store.json").is_file() and (dest / "scripts.md").is_file()
    assert (dest / "dist" / "index.html").is_file()
    assert "ERROR" in capsys.readouterr().out
