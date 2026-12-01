"use strict";
/* Archive of the Walls: vanilla-JS GUI over the FastAPI endpoints (no build step). */

const $ = (sel, el = document) => el.querySelector(sel);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---------------------------------------------------------------- helpers
function toast(msg, type = "ok", title) {
  const t = document.createElement("div");
  t.className = "toast " + (type === "error" ? "error" : "");
  t.innerHTML = `<b>${esc(title || (type === "error" ? "Error" : "Done"))}</b>${esc(msg)}`;
  $("#toasts").append(t);
  setTimeout(() => t.remove(), type === "error" ? 9000 : 3500);
}

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: opts.body ? { "Content-Type": "application/json" } : {},
    ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  if (res.status === 204) return null;
  let data = null;
  try { data = await res.json(); } catch { /* non-JSON */ }
  if (!res.ok) {
    let d = data?.detail;
    if (Array.isArray(d)) d = d.map((e) => `${(e.loc || []).slice(1).join(".")}: ${e.msg}`).join("; ");
    if (d && typeof d === "object") d = d.message || JSON.stringify(d);
    const err = new Error(d || `Request failed (${res.status})`);
    err.sql = data?.detail?.sql;
    throw err;
  }
  return data;
}

const qs = (o) => new URLSearchParams(Object.entries(o).filter(([, v]) => v !== "" && v != null)).toString();
const lookups = {};
async function lookup(name, path, label = "name") {
  if (!lookups[name]) {
    const d = await api(`${path}?limit=500`);
    lookups[name] = d.items.map((r) => ({ value: r.id ?? r.number, label: r[label] ?? `#${r.number}` }));
  }
  return lookups[name];
}
const lookupFns = {
  species: () => lookup("species", "/api/species"),
  ranks: () => lookup("ranks", "/api/ranks"),
  seasons: () => lookup("seasons", "/api/seasons", "title"),
  characters: () => lookup("characters", "/api/characters").catch(() => []),
  organizations: () => lookup("organizations", "/api/organizations"),
};
// characters/organizations lists are paginated (max 200): load all pages once
async function loadAll(path) {
  const out = [];
  for (let off = 0; ; off += 200) {
    const d = await api(`${path}?${qs({ limit: 200, offset: off })}`);
    out.push(...d.items);
    if (out.length >= d.total) return out;
  }
}
lookupFns.characters = async () => (lookups.characters ||= (await loadAll("/api/characters")).map((r) => ({ value: r.id, label: r.name })));
lookupFns.organizations = async () => (lookups.organizations ||= (await loadAll("/api/organizations")).map((r) => ({ value: r.id, label: r.name })));

// ---------------------------------------------------------------- generic table
function table(cols, rows, actions) {
  if (!rows.length) return `<p class="note">No rows.</p>`;
  const head = cols.map((c) => `<th>${esc(c.label)}</th>`).join("") + (actions ? "<th></th>" : "");
  const body = rows.map((r, i) => `<tr>${cols.map((c) => {
    const v = c.render ? c.render(r) : esc(r[c.key]);
    return `<td>${v}</td>`;
  }).join("")}${actions ? `<td class="actions">${actions(r, i)}</td>` : ""}</tr>`).join("");
  return `<div class="tablewrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}
const statusTag = (r) => (r.status ? `<span class="tag ${esc(r.status)}">${esc(r.status)}</span>` : "");

// ---------------------------------------------------------------- modal form
function openForm({ title, fields, values = {}, onSubmit }) {
  return new Promise(async (resolve) => {
    const form = $("#modal-form");
    $("#modal-title").textContent = title;
    const opts = {};
    for (const f of fields) if (f.options) opts[f.name] = await f.options();
    form.innerHTML = `<div class="form-error" id="form-error"></div>` +
      fields.map((f) => {
        const v = values[f.name] ?? "";
        let input;
        if (f.options) {
          input = `<select name="${f.name}"><option value="">—</option>${opts[f.name].map((o) =>
            `<option value="${esc(o.value)}" ${String(o.value) === String(v) ? "selected" : ""}>${esc(o.label)}</option>`).join("")}</select>`;
        } else if (f.choices) {
          input = `<select name="${f.name}">${f.choices.map((c) =>
            `<option ${c === v ? "selected" : ""} value="${esc(c)}">${esc(c || "—")}</option>`).join("")}</select>`;
        } else if (f.type === "checkbox") {
          input = `<input type="checkbox" name="${f.name}" ${v === "" || v ? "checked" : ""}>`;
        } else if (f.type === "textarea") {
          input = `<textarea name="${f.name}" rows="3">${esc(v)}</textarea>`;
        } else {
          input = `<input name="${f.name}" type="${f.type || "text"}" value="${esc(v)}" ${f.required ? "required" : ""}>`;
        }
        return `<div class="field"><label>${esc(f.label)}${f.required ? " *" : ""}</label>${input}</div>`;
      }).join("") +
      `<div class="form-actions"><button type="button" class="btn" id="cancel">Cancel</button><button class="btn primary">Save</button></div>`;
    $("#modal").classList.remove("hidden");
    const close = () => { $("#modal").classList.add("hidden"); resolve(); };
    $("#cancel").onclick = close;
    form.onsubmit = async (e) => {
      e.preventDefault();
      const body = {};
      for (const f of fields) {
        const el = form.elements[f.name];
        let v = f.type === "checkbox" ? el.checked : el.value;
        if (f.type === "checkbox") { body[f.name] = v; continue; }
        if (v === "") { body[f.name] = null; continue; }
        if (f.type === "number" || f.options) v = Number(v);
        body[f.name] = v;
      }
      try {
        await onSubmit(body);
        close();
      } catch (err) {
        $("#form-error").textContent = err.message;
        toast(err.message, "error", "Rejected by the database");
      }
    };
  });
}

// ---------------------------------------------------------------- CRUD tabs
const STATUS = ["Unknown", "Alive", "Deceased"];
const ENTITIES = {
  characters: {
    label: "Characters", path: "/api/characters", singular: "character",
    cols: [{ key: "name", label: "Name" }, { key: "species_name", label: "Species" }, { key: "gender", label: "Gender" },
      { label: "Status", render: statusTag }, { key: "height_cm", label: "Height (cm)" },
{ key: "weight_kg", label: "Weight (kg)" }, { key: "titan_kills", label: "Titan kills (min.)" },
{ key: "residence_names", label: "Residence" },
      { label: "Wiki", render: (r) => (r.wiki_url ? `<a href="${esc(r.wiki_url)}" target="_blank" rel="noopener">page</a>` : "") }],
    fields: [
      { name: "name", label: "Name", required: true },
      { name: "gender", label: "Gender", choices: ["", "Male", "Female"] },
      { name: "status", label: "Status", choices: STATUS },
      { name: "species_id", label: "Species", options: lookupFns.species },
      { name: "height_cm", label: "Height (cm) — DB CHECK: 50–10000", type: "number" },
      { name: "weight_kg", label: "Weight (kg) — DB CHECK: > 0", type: "number" },
      { name: "titan_kills", label: "Titan kills — DB CHECK: >= 0", type: "number" },
      { name: "birth_month", label: "Birth month (1-12)", type: "number" },
      { name: "birth_day", label: "Birth day (1-31)", type: "number" },
      { name: "short_description", label: "Short description", type: "textarea" },
    ],
    filters: [{ name: "status", choices: ["", ...STATUS], placeholder: "any status" }],
  },
  organizations: {
    label: "Organizations", path: "/api/organizations", singular: "organization",
    cols: [{ key: "name", label: "Name" }, { key: "short_description", label: "Description" },
      { label: "Wiki", render: (r) => (r.wiki_url ? `<a href="${esc(r.wiki_url)}" target="_blank" rel="noopener">page</a>` : "") }],
    fields: [
      { name: "name", label: "Name", required: true },
      { name: "parent_org_id", label: "Parent organization", options: lookupFns.organizations },
      { name: "short_description", label: "Short description", type: "textarea" },
    ],
  },
  episodes: {
    label: "Episodes", path: "/api/episodes", singular: "episode",
    cols: [{ key: "season_number", label: "Season" }, { key: "episode_number", label: "Ep #" },
      { key: "overall_number", label: "Overall" }, { key: "title", label: "Title" }, { key: "air_date", label: "Air date" }],
    fields: [
      { name: "season_id", label: "Season", options: lookupFns.seasons, required: true },
      { name: "episode_number", label: "Episode number — DB CHECK: > 0", type: "number", required: true },
      { name: "overall_number", label: "Overall number", type: "number" },
      { name: "title", label: "Title", required: true },
      { name: "air_date", label: "Air date", type: "date" },
    ],
    filters: [{ name: "season_id", options: lookupFns.seasons, placeholder: "any season" }],
  },
  memberships: {
    label: "Memberships", path: "/api/memberships", singular: "membership",
    cols: [{ key: "character_name", label: "Character" }, { key: "organization_name", label: "Organization" },
      { key: "rank_name", label: "Rank" }, { label: "Current", render: (r) => (r.is_current ? "yes" : "former") }],
    fields: [
      { name: "character_id", label: "Character", options: lookupFns.characters, required: true },
      { name: "organization_id", label: "Organization", options: lookupFns.organizations, required: true },
      { name: "rank_id", label: "Rank", options: lookupFns.ranks },
      { name: "is_current", label: "Current member", type: "checkbox" },
      { name: "notes", label: "Notes" },
    ],
  },
};

const PAGE = 15;
async function renderEntity(key) {
  const cfg = ENTITIES[key];
  const view = $("#view");
  const state = { q: "", offset: 0, filters: {} };
  view.innerHTML = `
    <div class="toolbar">
      <input id="q" type="search" placeholder="Search ${cfg.label.toLowerCase()}…" size="28">
      <span id="filters"></span><span class="spacer"></span>
      <button class="btn primary" id="add">+ New ${cfg.singular}</button>
    </div>
    <div id="grid"><p class="spinner">Loading…</p></div><div class="pager" id="pager"></div>`;
  const fwrap = $("#filters");
  for (const f of cfg.filters || []) {
    const sel = document.createElement("select");
    const options = f.choices ? f.choices.map((c) => ({ value: c, label: c || f.placeholder })) : [{ value: "", label: f.placeholder }, ...(await f.options())];
    sel.innerHTML = options.map((o) => `<option value="${esc(o.value)}">${esc(o.label)}</option>`).join("");
    sel.onchange = () => { state.filters[f.name] = sel.value; state.offset = 0; load(); };
    fwrap.append(sel);
  }
  let timer;
  $("#q").oninput = (e) => { clearTimeout(timer); timer = setTimeout(() => { state.q = e.target.value; state.offset = 0; load(); }, 250); };
  $("#add").onclick = () => openForm({
    title: `New ${cfg.singular}`, fields: cfg.fields,
    values: key === "memberships" ? { is_current: true } : {},
    onSubmit: async (b) => { await api(cfg.path, { method: "POST", body: b }); toast(`${cfg.singular} created`); invalidate(); load(); },
  });
  function invalidate() { delete lookups.characters; delete lookups.organizations; }

  async function load() {
    try {
      const d = await api(`${cfg.path}?${qs({ limit: PAGE, offset: state.offset, q: state.q, ...state.filters })}`);
      $("#grid").innerHTML = table(cfg.cols, d.items, (r, i) =>
        `<button class="btn small" data-edit="${i}">Edit</button> <button class="btn small danger" data-del="${i}">Delete</button>`);
      $("#grid").querySelectorAll("[data-edit]").forEach((b) => b.onclick = () => {
        const r = d.items[b.dataset.edit];
        openForm({
          title: `Edit ${cfg.singular}`, fields: cfg.fields, values: r,
          onSubmit: async (body) => { await api(`${cfg.path}/${r.id}`, { method: "PUT", body }); toast(`${cfg.singular} updated`); invalidate(); load(); },
        });
      });
      $("#grid").querySelectorAll("[data-del]").forEach((b) => b.onclick = async () => {
        const r = d.items[b.dataset.del];
        const label = r.name || r.title || `${r.character_name} / ${r.organization_name}`;
        if (!confirm(`Delete ${cfg.singular} "${label}"? This cannot be undone.`)) return;
        try { await api(`${cfg.path}/${r.id}`, { method: "DELETE" }); toast(`${cfg.singular} deleted`); invalidate(); load(); }
        catch (e) { toast(e.message, "error", "Delete failed"); }
      });
      const end = Math.min(state.offset + PAGE, d.total);
      $("#pager").innerHTML = `<button class="btn small" id="prev" ${state.offset ? "" : "disabled"}>← Prev</button>
        <span>${d.total ? state.offset + 1 : 0}–${end} of ${d.total}</span>
        <button class="btn small" id="next" ${end < d.total ? "" : "disabled"}>Next →</button>`;
      $("#prev").onclick = () => { state.offset = Math.max(0, state.offset - PAGE); load(); };
      $("#next").onclick = () => { state.offset += PAGE; load(); };
    } catch (e) { toast(e.message, "error"); }
  }
  load();
}

// ---------------------------------------------------------------- read-only tabs
async function renderRoster() {
  $("#view").innerHTML = `<p class="note">JOIN report: characters ⋈ character_organizations ⋈ organizations ⋈ ranks ⋈ species ⋈ titan_inheritances ⋈ nine_titans (7 tables, via the ORM).</p>
    <div class="toolbar"><input id="r-org" placeholder="Organization (e.g. Survey)"><input id="r-sp" placeholder="Species"><input id="r-ti" placeholder="Titan (e.g. Attack)"><input id="r-q" placeholder="Character name">
    <button class="btn primary" id="r-go">Run</button></div><div id="grid"></div>`;
  const go = async () => {
    try {
      const rows = await api(`/api/reports/character-roster?${qs({ org: $("#r-org").value, species: $("#r-sp").value, titan: $("#r-ti").value, q: $("#r-q").value, limit: 200 })}`);
      $("#grid").innerHTML = `<p class="note">${rows.length} rows${rows.length === 200 ? " (first 200)" : ""}</p>` + table(
        [{ key: "character", label: "Character" }, { key: "species", label: "Species" }, { key: "organization", label: "Organization" },
          { key: "rank", label: "Rank" }, { label: "Current", render: (r) => (r.is_current ? "yes" : "former") }, { key: "titan", label: "Titan held" }], rows);
    } catch (e) { toast(e.message, "error"); }
  };
  $("#r-go").onclick = go;
  document.querySelectorAll("#view input").forEach((i) => i.addEventListener("keydown", (e) => e.key === "Enter" && go()));
  go();
}

async function renderProfiles() {
  const st = { offset: 0 };
  $("#view").innerHTML = `<p class="note">Rows from the MySQL VIEW <code>vw_character_profile</code>, mapped as a read-only ORM model.</p>
    <div class="toolbar"><input id="p-q" type="search" placeholder="Search name…"><select id="p-s"><option value="">any status</option><option>Alive</option><option>Deceased</option><option>Unknown</option></select></div>
    <div id="grid"></div><div class="pager" id="pager"></div>`;
  const load = async () => {
    try {
      const rows = await api(`/api/views/character-profiles?${qs({ q: $("#p-q").value, status: $("#p-s").value, limit: PAGE, offset: st.offset })}`);
      $("#grid").innerHTML = table([
        { key: "name", label: "Name" }, { key: "species", label: "Species" }, { label: "Status", render: statusTag },
        { key: "birthplace", label: "Birthplace" }, { key: "primary_organization", label: "Primary org" }, { key: "primary_rank", label: "Rank" },
        { key: "titans_held", label: "Titans held" }, { key: "episode_appearances", label: "Episodes" }, { key: "chapter_appearances", label: "Chapters" }], rows);
      $("#pager").innerHTML = `<button class="btn small" id="prev" ${st.offset ? "" : "disabled"}>← Prev</button><span>rows ${st.offset + 1}–${st.offset + rows.length}</span>
        <button class="btn small" id="next" ${rows.length === PAGE ? "" : "disabled"}>Next →</button>`;
      $("#prev").onclick = () => { st.offset = Math.max(0, st.offset - PAGE); load(); };
      $("#next").onclick = () => { st.offset += PAGE; load(); };
    } catch (e) { toast(e.message, "error"); }
  };
  let t; $("#p-q").oninput = () => { clearTimeout(t); t = setTimeout(() => { st.offset = 0; load(); }, 250); };
  $("#p-s").onchange = () => { st.offset = 0; load(); };
  load();
}

async function renderLineage() {
  const titans = (await api("/api/titans")).items;
  $("#view").innerHTML = `<p class="note">Calls the stored procedure <code>sp_titan_lineage(titan_name)</code>: inheritors in order with their organization.</p>
    <div class="toolbar"><select id="t-sel">${titans.map((t) => `<option>${esc(t.name)}</option>`).join("")}</select></div><div id="grid"></div>`;
  const go = async () => {
    try {
      const rows = await api(`/api/procs/titan-lineage/${encodeURIComponent($("#t-sel").value)}`);
      $("#grid").innerHTML = table([{ key: "inheritance_order", label: "#" }, { key: "character_name", label: "Inheritor" },
        { label: "Status", render: (r) => statusTag({ status: r.character_status }) },
        { label: "Holds now", render: (r) => (r.is_current ? "yes" : "") }, { key: "organization", label: "Organization" }, { key: "rank_name", label: "Rank" }], rows);
    } catch (e) { $("#grid").innerHTML = `<p class="note">${esc(e.message)}</p>`; }
  };
  $("#t-sel").onchange = go;
  go();
}

// ---------------------------------------------------------------- Ask the Wiki
const DEMO_QUESTIONS = [
  "Who has inherited the Attack Titan, in order?",
  "Which organization has the most members in the database?",
  "List characters who appear in more than 20 episodes.",
  "Who voiced Levi Ackerman in Japanese and English?",
  "Which characters hold more than one of the Nine Titans?",
];
function renderAsk() {
  $("#view").innerHTML = `<p class="note">Questions are turned into a single read-only SQL query against <em>this database</em>; the answer is written only from the returned rows.</p>
    <form class="ask-box" id="ask-form"><input id="ask-q" placeholder="Ask the wiki database a question…" maxlength="500" required><button class="btn primary" id="ask-go">Ask</button></form>
    <div class="chips">${DEMO_QUESTIONS.map((q) => `<button type="button" class="chip">${esc(q)}</button>`).join("")}</div><div id="ask-out"></div>`;
  document.querySelectorAll(".chip").forEach((c) => c.onclick = () => { $("#ask-q").value = c.textContent; $("#ask-form").requestSubmit(); });
  $("#ask-form").onsubmit = async (e) => {
    e.preventDefault();
    const q = $("#ask-q").value.trim();
    $("#ask-go").disabled = true;
    $("#ask-out").innerHTML = `<p class="spinner">Writing SQL, querying the database…</p>`;
    try {
      const r = await api("/api/ask", { method: "POST", body: { question: q } });
      const rows = r.rows.map((row) => Object.fromEntries(r.columns.map((c, i) => [c, row[i]])));
      $("#ask-out").innerHTML = `<div class="answer"><small>Answer · grounded in ${r.rows.length} returned row${r.rows.length === 1 ? "" : "s"}</small>${esc(r.answer)}</div>
        <details open><summary>Generated SQL</summary><pre>${esc(r.sql)}</pre></details>` +
        (rows.length ? table(r.columns.map((c) => ({ key: c, label: c })), rows) : "");
    } catch (err) {
      $("#ask-out").innerHTML = `<div class="answer"><small>Could not answer</small>${esc(err.message)}</div>` +
        (err.sql ? `<details open><summary>Generated SQL</summary><pre>${esc(err.sql)}</pre></details>` : "");
      toast(err.message, "error", "Ask the Wiki");
    } finally { $("#ask-go").disabled = false; }
  };
}

// ---------------------------------------------------------------- tabs / routing
const TABS = [
  ["characters", "Characters", () => renderEntity("characters")],
  ["organizations", "Organizations", () => renderEntity("organizations")],
  ["episodes", "Episodes", () => renderEntity("episodes")],
  ["memberships", "Memberships", () => renderEntity("memberships")],
  ["|"],
  ["roster", "Roster (join)", renderRoster],
  ["profiles", "Profiles (view)", renderProfiles],
  ["lineage", "Titan Lineage (proc)", renderLineage],
  ["|"],
  ["ask", "Ask the Wiki", renderAsk],
];

function show(id) {
  const tab = TABS.find((t) => t[0] === id) || TABS[0];
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("active", b.dataset.id === tab[0]));
  history.replaceState(null, "", "#" + tab[0]);
  tab[2]();
}

$("#tabs").innerHTML = TABS.map((t) => t[0] === "|" ? `<span class="sep"></span>` :
  `<button role="tab" data-id="${t[0]}">${t[1]}</button>`).join("");
$("#tabs").onclick = (e) => e.target.dataset.id && show(e.target.dataset.id);
window.addEventListener("keydown", (e) => e.key === "Escape" && $("#modal").classList.add("hidden"));
api("/api/stats").then((s) => ($("#stats-pill").textContent = `${Object.keys(s.tables).length} tables · ${s.total_rows.toLocaleString()} rows`)).catch(() => {});
show(location.hash.slice(1) || "characters");
