// PantryChef frontend. Plain JavaScript, no build step.
const $ = (sel) => document.querySelector(sel);
const STORAGE_KEY = "pantrychef.inventory.v1";

const state = {
  inventory: [],          // [{name, confidence?, soon: bool}]
  mode: "balanced",
  previews: [],
};

// ---------- helpers ----------
function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of [].concat(children)) if (c) node.append(c);
  return node;
}

const titleCase = (s) => s.replace(/\b\w/g, (c) => c.toUpperCase());

function save() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state.inventory));
}

function load() {
  try {
    state.inventory = JSON.parse(localStorage.getItem(STORAGE_KEY)) || [];
  } catch {
    state.inventory = [];
  }
}

function addIngredient(name, extra = {}) {
  const clean = name.trim().toLowerCase();
  if (!clean) return false;
  if (state.inventory.some((i) => i.name === clean)) return false;
  state.inventory.push({ name: clean, soon: false, ...extra });
  state.inventory.sort((a, b) => a.name.localeCompare(b.name));
  return true;
}

// ---------- step 1: scan ----------
function renderPreviews() {
  const box = $("#previews");
  box.replaceChildren(...state.previews.map((p) => el("img", { src: p.url, alt: p.file.name })));
  $("#scan-btn").disabled = state.previews.length === 0;
  $("#drop-text").textContent = state.previews.length
    ? `${state.previews.length} photo(s) ready`
    : "Drop up to 8 photos here, or click to choose";
}

function setFiles(fileList) {
  const files = [...fileList].filter((f) => f.type.startsWith("image/")).slice(0, 8);
  state.previews.forEach((p) => URL.revokeObjectURL(p.url));
  state.previews = files.map((file) => ({ file, url: URL.createObjectURL(file) }));
  renderPreviews();
}

async function scan() {
  const btn = $("#scan-btn");
  const status = $("#scan-status");
  btn.disabled = true;
  status.textContent = "Looking through your photos…";
  const form = new FormData();
  state.previews.forEach((p) => form.append("files", p.file));
  try {
    const res = await fetch("/api/scan", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Detection failed");
    let added = 0;
    for (const item of data.ingredients) if (addIngredient(item.name, { confidence: item.confidence })) added++;
    save();
    renderInventory();
    const notes = [`Found ${data.ingredients.length} ingredients, ${added} new.`];
    if (data.demo) notes.push("Demo mode: this is a sample list, not what is in your photos.");
    if (data.warnings.length) notes.push(`Some photos failed: ${data.warnings.join("; ")}`);
    status.textContent = notes.join(" ");
  } catch (err) {
    status.textContent = `Could not scan: ${err.message}`;
  } finally {
    btn.disabled = state.previews.length === 0;
  }
}

// ---------- step 2: inventory ----------
function renderInventory() {
  const box = $("#inventory");
  if (state.inventory.length === 0) {
    box.replaceChildren(el("p", { class: "empty", text: "Your inventory is empty. Scan a photo or add items below." }));
  } else {
    box.replaceChildren(...state.inventory.map((item, idx) => {
      const nameBtn = el("button", {
        class: "name", type: "button", title: "Mark as use soon",
        onclick: () => { item.soon = !item.soon; save(); renderInventory(); },
        text: titleCase(item.name),
      });
      const removeBtn = el("button", {
        class: "x", type: "button", title: "Remove", "aria-label": `Remove ${item.name}`,
        onclick: () => { state.inventory.splice(idx, 1); save(); renderInventory(); },
        text: "×",
      });
      const conf = item.confidence !== undefined
        ? el("span", { class: "conf", text: `${Math.round(item.confidence * 100)}%` }) : null;
      return el("span", { class: "chip" + (item.soon ? " soon" : "") }, [nameBtn, conf, removeBtn]);
    }));
  }
  const soon = state.inventory.filter((i) => i.soon).length;
  $("#inventory-count").textContent =
    `${state.inventory.length} items${soon ? `, ${soon} marked use soon` : ""}`;
}

// ---------- step 3: recipes ----------
async function loadCuisines() {
  const res = await fetch("/api/cuisines");
  const { cuisines } = await res.json();
  $("#cuisine").replaceChildren(...cuisines.map((c) =>
    el("option", { value: c, text: c === "any" ? "All cuisines" : titleCase(c) })));
}

function setMode(mode) {
  state.mode = mode;
  document.querySelectorAll(".segmented button").forEach((b) =>
    b.classList.toggle("active", b.dataset.mode === mode));
  $("#mode-help").textContent = mode === "zero_waste"
    ? "Zero-Waste: recipes that need nothing extra come first, then ones that use your 'use soon' items."
    : "Best match: recipes where you already have the largest share of ingredients.";
}

function ingredientPills(recipe) {
  return [
    ...recipe.matched.map((m) => {
      const sub = recipe.substitutions[m];
      return el("span", { class: sub ? "sub" : "", text: sub ? `${titleCase(m)} → ${titleCase(sub)}` : titleCase(m) });
    }),
    ...recipe.missing.map((m) => el("span", { class: "miss", text: titleCase(m) })),
  ];
}

function renderResults(data) {
  const box = $("#results");
  if (data.count === 0) {
    box.replaceChildren(el("p", { class: "empty", text: "No recipes match these filters. Try adding items or widening the cuisine or time." }));
    return;
  }
  box.replaceChildren(...data.results.map((r) => {
    const missingText = r.missing.length
      ? el("p", { class: "missing" }, [el("b", { text: "Need: " }), r.missing.map(titleCase).join(", ")])
      : el("p", { class: "missing", text: "Nothing extra to buy." });
    const subText = Object.keys(r.substitutions).length
      ? el("p", { class: "subs", text: `Substitutes: ${Object.entries(r.substitutions).map(([k, v]) => `${titleCase(v)} for ${titleCase(k)}`).join(", ")}` })
      : null;
    return el("article", { class: "recipe", role: "button", tabindex: "0", onclick: () => openRecipe(r.id), onkeydown: (e) => { if (e.key === "Enter") openRecipe(r.id); } }, [
      el("div", { class: "meta" }, [
        el("span", { class: "pill" + (r.ready ? " ready" : ""), text: r.ready ? "Cook now" : `${Math.round(r.coverage * 100)}% in stock` }),
        el("span", { text: `${r.time_min} min` }),
        r.cuisine !== "any" ? el("span", { class: "pill pak", text: titleCase(r.cuisine) }) : null,
        r.soon_hits ? el("span", { text: `Uses ${r.soon_hits} use-soon item(s)` }) : null,
      ]),
      el("h3", { text: r.title }),
      el("div", { class: "bar" }, [el("span", { style: `width:${Math.round(r.coverage * 100)}%` })]),
      el("div", { class: "ing-list" }, ingredientPills(r)),
      missingText,
      subText,
    ]);
  }));
}

async function findRecipes() {
  const btn = $("#find-btn");
  btn.disabled = true;
  const body = {
    ingredients: state.inventory.map((i) => i.name),
    use_soon: state.inventory.filter((i) => i.soon).map((i) => i.name),
    mode: state.mode,
    cuisine: $("#cuisine").value,
    max_time: $("#max-time").value ? Number($("#max-time").value) : null,
  };
  try {
    const res = await fetch("/api/recipes", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error((await res.json()).detail || "Request failed");
    renderResults(await res.json());
  } catch (err) {
    $("#results").replaceChildren(el("p", { class: "empty", text: `Could not load recipes: ${err.message}` }));
  } finally {
    btn.disabled = false;
  }
}

// ---------- recipe detail with timers ----------
function startTimer(button, minutes) {
  let remaining = minutes * 60;
  const label = () => {
    const m = String(Math.floor(remaining / 60)).padStart(2, "0");
    const s = String(remaining % 60).padStart(2, "0");
    return `${m}:${s}`;
  };
  button.disabled = true;
  const id = setInterval(() => {
    remaining -= 1;
    if (remaining <= 0) {
      clearInterval(id);
      button.textContent = "Done ✓";
      button.classList.add("done");
      if (navigator.vibrate) navigator.vibrate([200, 100, 200]);
      return;
    }
    button.textContent = label();
  }, 1000);
  button.textContent = label();
}

async function openRecipe(id) {
  const res = await fetch(`/api/recipes/${id}`);
  const r = await res.json();
  const have = new Set(state.inventory.map((i) => i.name));
  const steps = r.steps.map((s) => {
    const li = el("li", { text: s.text });
    if (s.timer_min) {
      const btn = el("button", { class: "btn timer", type: "button", text: `Start ${s.timer_min} min timer` });
      btn.addEventListener("click", () => startTimer(btn, s.timer_min));
      li.append(" ", btn);
    }
    return li;
  });
  $("#recipe-detail").replaceChildren(
    el("h2", { text: r.title }),
    el("p", { class: "muted", text: `${r.time_min} min · ${r.summary}` }),
    el("div", { class: "ing-list" }, r.ingredients.map((i) =>
      el("span", { class: have.has(i) ? "" : "miss", text: titleCase(i) }))),
    el("ol", {}, steps),
  );
  $("#recipe-dialog").showModal();
}

// ---------- wiring ----------
async function init() {
  load();
  renderInventory();
  setMode("balanced");
  loadCuisines();

  const health = await fetch("/api/health").then((r) => r.json()).catch(() => null);
  if (health && health.vision_mode === "demo") {
    const badge = $("#mode-badge");
    badge.textContent = "Demo detection";
    badge.classList.remove("hidden");
  }

  const dz = $("#dropzone");
  const input = $("#file-input");
  input.addEventListener("change", () => setFiles(input.files));
  dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("over"); });
  dz.addEventListener("dragleave", () => dz.classList.remove("over"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault(); dz.classList.remove("over");
    setFiles(e.dataTransfer.files);
  });

  $("#scan-btn").addEventListener("click", scan);
  $("#find-btn").addEventListener("click", findRecipes);
  document.querySelectorAll(".segmented button").forEach((b) =>
    b.addEventListener("click", () => setMode(b.dataset.mode)));

  $("#add-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const input = $("#add-input");
    if (addIngredient(input.value)) { save(); renderInventory(); }
    input.value = "";
    input.focus();
  });
}

init();
