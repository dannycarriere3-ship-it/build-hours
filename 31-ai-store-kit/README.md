# AI Store Kit

Tools for running a one-product store on organic short-form video, the way those
"AI dropshipping" videos describe it, without the parts that get stores banned.

| Step | Command | Uses Claude |
|---|---|---|
| 1. Rank product ideas and do the profit math | `python -m storekit score products.csv` | no |
| 2. Write the product page copy from your facts | `python -m storekit copy brief.json -o store.json` | yes |
| 3. Write short-video scripts | `python -m storekit scripts brief.json -n 10 -o scripts.md` | yes |
| 4. Catch launch-blocking mistakes | `python -m storekit check store.json` | no |
| 5. Build the storefront | `python -m storekit build store.json -o dist` | no |

Shortcuts:

- **`python -m storekit new mystore`** starts a project folder with a sample brief, a products sheet and an `images/` folder.
- **`python -m storekit launch mystore/brief.json`** runs steps 2–5 in one go and writes `store.json`, `scripts.md` and a single-file `dist/index.html`.
- **`python -m storekit build store.json --inline`** writes one self-contained `index.html` (CSS, JS and photos embedded) that you can upload anywhere.

The storefront is one fast product page with a photo gallery, pack picker
(1/2/3 pack with real savings math), benefits, steps, specs, FAQ, a sticky
mobile buy bar, and dark mode. Checkout goes to a Stripe Payment Link or a
Shopify cart link that you paste in.

## Setup

```bash
cd 31-ai-store-kit
pip install -e ".[ai,dev]"
export ANTHROPIC_API_KEY=sk-ant-...   # only steps 2 and 3 need it
pytest -q                             # 24 tests, no API calls
```

Try it on the example product first:

```bash
python -m storekit score example/products.csv
python -m storekit check example/store.json     # shows what's missing before launch
python -m storekit build example/store.json -o dist && open dist/index.html
```

Live demo of the example store: https://claude.ai/artifact/XgijxoSayFA7SUiVizrMFQ
(private until you share it from the page's Share menu).

## The workflow

### 1. Find and score products

Collect 10–20 ideas. Watch what's selling in short-form video (a separate
research account keeps your personal feed out of it), then get real quotes from
a supplier. Fill in `products.csv`:

| Column | Meaning |
|---|---|
| `cost` | Landed cost per unit: product plus shipping to the customer |
| `price` | What you'll charge |
| `shipping_days` | Worst-case days to the door |
| `wow`, `problem`, `demo` | 1–5: does it stop the scroll, fix a real problem, show well in 10 seconds |
| `competition` | 1–5, where 5 means everyone already sells it |
| `trend` | `rising`, `flat` or `falling` |
| `fragile` | `yes` or `no` |

The score automatically skips products priced under $20, with a margin under 40%,
or with shipping over 15 days. Each row shows **max ad cost per sale**, the most
you can pay to win a customer before you lose money.
Organic posts are free, but you'll want this number once anything works and you
start paying to boost it.

### 2. Write the brief, then the copy

Copy `example/brief.json` and fill it with **true facts only**. Claude writes
the headline, benefits, steps, FAQ and SEO text from those facts. Prices, bundle
savings, shipping times and policies come from your brief, never from the model.
The prompt forbids invented reviews, stats, medical claims and fake urgency.
Reviews always start empty, and you add only real customer reviews.

**Read every line before you publish.** Claude can still get a fact wrong.

### 3. Scripts for organic video

`scripts` writes 10 phone-filmable videos, each with a different angle and hook.
Every shot says what to film, the on-screen text (most people watch with the
sound off) and the voiceover. Film them yourself with the real product. Most
platforms now demonetize or suppress mass-produced, reused or fully
AI-generated clips.

### 4. Check before launch

`check` exits non-zero on blockers:

- missing or placeholder checkout links or support email
- a compare-at price that isn't higher than the real price
- wrong bundle math

It also warns about:

- risky wording: "cures", "#1", "guaranteed", "only 3 left", "as seen on"
- slow shipping, short return windows and missing photos
- unverified reviews
- an accent color too light for white button text

### 5. Connect checkout and go live

Put a link in each bundle's `checkout_url`:

- **Stripe:** in the Stripe Dashboard, create a Payment Link per pack and paste the URL.
- **Shopify:** use a cart link like `https://YOURSTORE.myshopify.com/cart/VARIANT_ID:2`
  (the number after the colon is the quantity).

Then add photos (put image files next to `store.json` and list them in
`images`). Run `build` again and upload the `dist` folder to any static host,
such as Netlify, Vercel, Cloudflare Pages or GitHub Pages.

## What it costs

- **Claude:** one `copy` run plus one 10-script run is roughly one model reply
  each. At Claude Opus 5.5 rates ($4 per million input tokens, $20 per million
  output) that should be well under $1 per product. It's an estimate, so check
  your usage page after the first run.
- **Store:** hosting the page is free on the hosts above. Stripe and Shopify
  Payments take about 2.9% + $0.30 per sale (the score math uses this; edit
  `PAYMENT_PCT` and `PAYMENT_FIXED` in `storekit/score.py` if yours differ).
- **Real costs people skip:** samples (order one and film it), refunds,
  chargebacks, and the weeks it takes for organic posts to find an audience.
  None of this is guaranteed income.

## Rules that keep the store alive

- Never copy another store's photos, text, logo or brand. Takedowns freeze
  payouts. Study what converts, then make your own.
- Say the real shipping time on the page. Slow, hidden shipping is the top
  cause of chargebacks.
- Only use a compare-at price you have actually charged.
- Show only real reviews.

## Files

```
storekit/score.py    product scoring and unit economics
storekit/models.py   brief, store config and Claude output shapes
storekit/llm.py      Claude API call: structured JSON output, refusal fallback
storekit/writer.py   copy and script prompts, bundle math, assembly
storekit/check.py    pre-launch lint
storekit/build.py    renders store/ into dist/
store/               the page template (HTML, CSS, JS)
example/             sample products, brief and finished store config
```
