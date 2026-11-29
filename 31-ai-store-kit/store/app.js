// Renders the store from the JSON embedded in index.html.
// Everything goes through textContent, so copy can never inject markup.
(function () {
  "use strict";

  const S = JSON.parse(document.getElementById("store-data").textContent);
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  };
  const money = (v) =>
    new Intl.NumberFormat(undefined, { style: "currency", currency: S.currency || "USD" }).format(v);
  const set = (id, text) => { const n = $(id); if (n) n.textContent = text; };

  // ---- Text ---------------------------------------------------------------
  const p = S.policies;
  const shipping = p.shipping_days_min === p.shipping_days_max
    ? `${p.shipping_days_max} days`
    : `${p.shipping_days_min}–${p.shipping_days_max} days`;

  set("announce", `Free shipping · arrives in ${shipping} · ${p.returns_days}-day returns`);
  set("logo", S.brand);
  set("footer-logo", S.brand);
  set("tagline", S.tagline);
  set("footer-tagline", S.tagline);
  set("headline", S.headline);
  set("subheadline", S.subheadline);
  set("sticky-name", S.product_name);
  set("copyright", `© ${new Date().getFullYear()} ${S.brand}`);

  // ---- Gallery ------------------------------------------------------------
  function placeholder(i) {
    // Simple generated art so the page looks finished before real photos exist.
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 400 400");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `${S.product_name} placeholder image`);
    const hue = [0, 30, -30, 60][i % 4];
    svg.innerHTML = `
      <defs>
        <radialGradient id="g${i}" cx="50%" cy="${40 + i * 6}%" r="70%">
          <stop offset="0" stop-color="${S.accent_color}" stop-opacity="0.95"/>
          <stop offset="0.55" stop-color="${S.accent_color}" stop-opacity="0.35"/>
          <stop offset="1" stop-color="${S.accent_color}" stop-opacity="0.05"/>
        </radialGradient>
      </defs>
      <rect width="400" height="400" fill="url(#g${i})" style="filter:hue-rotate(${hue}deg)"/>
      <circle cx="200" cy="${190 - i * 8}" r="${70 + i * 10}" fill="#fff" fill-opacity="0.18"/>
      <rect x="160" y="250" width="80" height="90" rx="14" fill="#fff" fill-opacity="0.28"/>`;
    return svg;
  }

  const images = S.images && S.images.length ? S.images : [null, null, null];
  const main = $("main-image");
  const thumbs = $("thumbs");
  function media(img, i) {
    if (!img) return placeholder(i);
    const n = el("img");
    n.src = img.src;
    n.alt = img.alt;
    n.loading = i === 0 ? "eager" : "lazy";
    return n;
  }
  function show(i) {
    main.replaceChildren(media(images[i], i));
    [...thumbs.children].forEach((b, j) => b.setAttribute("aria-current", String(i === j)));
  }
  images.forEach((img, i) => {
    const b = el("button");
    b.type = "button";
    b.setAttribute("role", "listitem");
    b.setAttribute("aria-label", `Show image ${i + 1}`);
    b.appendChild(media(img, i));
    b.addEventListener("click", () => show(i));
    thumbs.appendChild(b);
  });
  if (images.length < 2) thumbs.hidden = true;
  show(0);

  // ---- Bundles and price ----------------------------------------------------
  const box = $("bundles");
  let selected = S.bundles.find((b) => b.badge && b.badge.startsWith("Best")) || S.bundles[0];

  function renderPrice() {
    set("price", money(selected.price));
    const compare = S.compare_at_price ? S.compare_at_price * selected.quantity : null;
    set("compare", compare && compare > selected.price ? money(compare) : "");
    set("per-unit", selected.quantity > 1 ? `${money(selected.price / selected.quantity)} each` : "");
    set("sticky-price", `${selected.label} · ${money(selected.price)}`);
    $("checkout-note").hidden = true;
  }

  S.bundles.forEach((b) => {
    const label = el("label", "bundle");
    const input = el("input");
    input.type = "radio";
    input.name = "bundle";
    input.value = b.id;
    input.checked = b.id === selected.id;
    input.addEventListener("change", () => { selected = b; renderPrice(); });
    const name = el("span", "b-label", b.label);
    if (b.badge) name.appendChild(el("span", "badge", b.badge));
    const price = el("span", "b-price", money(b.price));
    if (b.quantity > 1) price.appendChild(el("span", "b-each", `${money(b.price / b.quantity)} each`));
    label.append(input, name, price);
    box.appendChild(label);
  });
  renderPrice();

  function checkout() {
    const url = selected.checkout_url;
    if (url && /^https:\/\//.test(url)) {
      window.location.href = url;
      return;
    }
    const note = $("checkout-note");
    note.textContent = "Checkout isn't connected yet. Add a Shopify cart link or Stripe Payment Link to this bundle's checkout_url.";
    note.hidden = false;
  }
  $("cta").addEventListener("click", checkout);
  $("sticky-cta").addEventListener("click", checkout);

  // ---- Trust row --------------------------------------------------------------
  const icon = (d) =>
    `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const trust = [
    [icon('<path d="M3 7h11v9H3zM14 10h4l3 3v3h-7"/><circle cx="7" cy="18" r="2"/><circle cx="17" cy="18" r="2"/>'),
      `Free shipping, arrives in ${shipping}`],
    [icon('<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>'),
      `${p.returns_days}-day returns`],
    [icon('<rect x="4" y="10" width="16" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>'),
      "Secure checkout"],
  ];
  trust.forEach(([svg, text]) => {
    const li = el("li");
    li.innerHTML = svg; // static, trusted markup
    li.appendChild(el("span", null, text));
    $("trust").appendChild(li);
  });

  // ---- Sections ---------------------------------------------------------------
  S.benefits.forEach((b, i) => {
    const card = el("article", "benefit");
    card.append(el("span", "num", String(i + 1)), el("h3", null, b.title), el("p", null, b.body));
    $("benefit-list").appendChild(card);
  });

  S.how_it_works.forEach((s) => $("steps").appendChild(el("li", null, s)));

  if (S.specs.length) {
    S.specs.forEach((s) => $("specs").append(el("dt", null, s.label), el("dd", null, s.value)));
  } else {
    $("specs-block").hidden = true;
  }
  if (S.in_the_box.length) {
    S.in_the_box.forEach((t) => $("box").appendChild(el("li", null, t)));
  } else {
    $("box-block").hidden = true;
  }

  if (S.reviews.length) {
    $("reviews").hidden = false;
    S.reviews.forEach((r) => {
      const card = el("article", "review");
      const stars = el("div", "stars", "★".repeat(r.rating) + "☆".repeat(5 - r.rating));
      stars.setAttribute("aria-label", `${r.rating} out of 5 stars`);
      card.append(stars, el("p", null, r.body),
        el("div", "who", r.verified ? `${r.name} · Verified buyer` : r.name));
      $("review-list").appendChild(card);
    });
  }

  S.faq.forEach((f) => {
    const d = el("details");
    d.append(el("summary", null, f.q), el("p", null, f.a));
    $("faq-list").appendChild(d);
  });

  [`Shipping: ${shipping}`, `Returns: ${p.returns_days} days`].forEach((t) =>
    $("policies").appendChild(el("li", null, t)));
  const mail = $("support-link");
  mail.textContent = p.support_email;
  mail.href = `mailto:${p.support_email}`;

  // ---- Sticky bar on mobile once the buy button scrolls away ------------------
  const bar = $("sticky-buy");
  const stickyCta = $("sticky-cta");
  new IntersectionObserver(([entry]) => {
    const visible = !entry.isIntersecting && entry.boundingClientRect.top < 0;
    bar.classList.toggle("show", visible);
    bar.setAttribute("aria-hidden", String(!visible));
    stickyCta.tabIndex = visible ? 0 : -1;
  }).observe($("cta"));
})();
