"use strict";
const $ = id => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const RADIUS = { HIGH: 90, MEDIUM: 145, LOW: 198 };
const KINDS = { account: "Service account", table: "Table (dataset.table)", region: "Region" };
let targets = null;

// Text only, never innerHTML: resource names come from the project and are not trusted.
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function svg(tag, attributes, parent) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  parent.append(node);
  return node;
}
function say(message, kind = "", setup = "") {
  $("status").className = kind;
  $("status").replaceChildren(...(message ? [el("p", message)] : []), ...(setup ? [el("pre", setup)] : []));
}
async function call(url, options) {
  const response = await fetch(url, options).catch(() => null);
  if (!response) throw { message: "The BlastRadius server is not answering. Is it still running?" };
  if (response.status === 401) location.reload();  // the sign-in expired
  const data = await response.json().catch(() => ({ message: "The server failed. Check its terminal for the error." }));
  if (!response.ok) throw data.message ? data : { message: "That request was not valid." };
  return data;
}
function options(select, values, first) {
  select.replaceChildren(...(first ? [new Option(first, "")] : []), ...values.map(v => new Option(v, v)));
}
function ready() {
  $("go").disabled = !targets || !($("target").value || $("question").value.trim());
}

function fillTargets() {
  const kind = $("kind").value;
  $("target-label").textContent = KINDS[kind];
  const values = targets?.[kind] ?? [];
  options($("target"), values, values.length ? "Choose one" : "None found");
  $("target").disabled = !values.length;
  ready();
}

async function loadTargets() {
  const project = $("project").value.trim();
  if (!project) return;
  targets = null;
  $("target").disabled = true;
  options($("target"), [], "Loading");
  $("result").hidden = true;
  ready();
  say(`Reading ${project}`, "busy");
  try {
    const found = await call(`/api/targets?project=${encodeURIComponent(project)}`);
    if (project !== $("project").value.trim()) return;
    targets = found;
    say("Pick what you are changing, or type a question, then trace its impact.");
    fillTargets();
  } catch (error) {
    if (project !== $("project").value.trim()) return;
    options($("target"), [], "Not loaded");
    say(error.message, "error", error.setup);
  }
}

function drawMap(data) {
  const map = $("map");
  map.replaceChildren();
  Object.values(RADIUS).forEach(r => svg("circle", { r, class: "ring" }, map));
  const nodes = data.uses.map((use, i) => {
    const angle = (i / data.uses.length) * 2 * Math.PI - Math.PI / 2 + 0.4;
    const x = RADIUS[use.level] * Math.cos(angle), y = RADIUS[use.level] * Math.sin(angle);
    svg("line", { x1: 0, y1: 0, x2: x, y2: y, class: "spoke" }, map);
    const group = svg("g", { class: `node ${use.level}` }, map);
    svg("circle", { cx: x, cy: y, r: 9 }, group);
    const label = data.uses.length <= 12 && svg("text", { x: Math.max(-160, Math.min(160, x)), y: y + 23 }, group);
    if (label) label.textContent = use.name.length > 22 ? use.name.slice(0, 21) + "…" : use.name;
    svg("title", {}, group).textContent = use.name;
    return group;
  });
  svg("circle", { r: 16, class: "core" }, map);
  return nodes;
}

function show(data) {
  const count = data.uses.length;
  const many = count === 1 ? "thing" : "things";
  $("headline").textContent = !count
    ? (data.unchecked.length ? `No direct use found, ${data.unchecked.length} to check by hand` : "No current use found")
    : data.kind === "region" ? `${count} ${many} in this region`
    : `${count} ${count === 1 ? "thing depends" : "things depend"} on this ${data.noun}`;
  $("target-name").textContent = data.target;
  document.querySelectorAll("figcaption .key").forEach((key, i) => key.textContent = data.legend[i]);
  const nodes = drawMap(data);
  $("explanation").textContent = data.explanation ?? "The written explanation is unavailable. The facts below are complete.";

  $("unchecked").hidden = !data.unchecked.length;
  $("unchecked").querySelector("ul").replaceChildren(...data.unchecked.map(t => el("li", t)));

  $("uses").replaceChildren(...data.uses.map((use, i) => {
    const summary = el("summary");
    summary.append(el("span", use.level, `level ${use.level}`), el("code", use.name),
      el("span", `${use.service} ${use.kind}, ${use.state}${use.public ? ", public" : ""}`, "meta"));
    const details = el("details");
    const evidence = el("p", "Found in its settings at ", "meta");
    evidence.append(el("code", use.evidence));
    details.append(summary, evidence);
    const light = on => () => nodes[i].classList.toggle("on", on);
    details.addEventListener("mouseenter", light(true));
    details.addEventListener("mouseleave", light(false));
    summary.addEventListener("focus", light(true));
    summary.addEventListener("blur", light(false));
    const item = el("li");
    item.append(details);
    return item;
  }));

  const list = items => {
    const ul = el("ul");
    ul.append(...items.map(t => el("li", t)));
    return ul;
  };
  $("facts").replaceChildren(...data.facts.map(f => {
    const block = el("div");
    block.append(el("h3", f.title), list(f.items.length ? f.items : [f.empty]));
    return block;
  }));
  $("blind").replaceChildren(...data.blind_spots.map(t => el("li", t)));
  $("note").textContent = data.note;
  $("result").hidden = false;
}

$("form").addEventListener("submit", async event => {
  event.preventDefault();
  const question = $("question").value.trim();
  const body = { project: $("project").value.trim(), question, kind: $("kind").value, target: question ? "" : $("target").value };
  $("go").disabled = true;
  $("result").hidden = true;
  say("Tracing dependencies. This can take up to a minute.", "busy");
  try {
    const data = await call("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    say("");
    show(data);
  } catch (error) {
    say(error.message, "error", error.setup);
  }
  ready();
});
$("project").addEventListener("change", loadTargets);
// A datalist only suggests what matches the text in the box, so empty it while choosing.
let chosenProject = "";
$("project").addEventListener("focus", () => { chosenProject = $("project").value; $("project").value = ""; });
$("project").addEventListener("blur", () => { $("project").value ||= chosenProject; });
$("kind").addEventListener("change", () => { $("question").value = ""; fillTargets(); });
$("target").addEventListener("change", () => { $("question").value = ""; ready(); });
$("question").addEventListener("input", ready);

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  $("theme").textContent = theme === "light" ? "Dark theme" : "Light theme";
}
setTheme(localStorage.getItem("theme") || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"));
$("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
  localStorage.setItem("theme", next);
  setTheme(next);
});

(async () => {
  try {
    const { email } = await call("/api/me");
    if (email !== "local") {
      $("logout").hidden = false;
      $("logout").textContent = `Sign out ${email}`;
    }
    const { projects, default: first } = await call("/api/projects");
    $("projects").replaceChildren(...projects.map(p => new Option(p)));
    $("project").value = first;
    $("project").disabled = false;
    await loadTargets();
  } catch (error) {
    say(error.message, "error");
  }
})();
