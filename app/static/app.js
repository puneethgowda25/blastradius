"use strict";
const $ = id => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const RADIUS = { HIGH: 90, MEDIUM: 145, LOW: 198 };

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
  $("go").disabled = $("account").disabled || !($("account").value || $("question").value.trim());
}

async function loadAccounts() {
  const project = $("project").value.trim();
  if (!project) return;
  $("account").disabled = true;
  options($("account"), [], "Loading accounts");
  $("result").hidden = true;
  ready();
  say(`Reading ${project}`, "busy");
  try {
    const { accounts } = await call(`/api/accounts?project=${encodeURIComponent(project)}`);
    if (project !== $("project").value.trim()) return;
    options($("account"), accounts, accounts.length ? "Choose an account" : "No service accounts");
    $("account").disabled = !accounts.length;
    say(accounts.length ? "Pick a service account or type a question, then trace its impact."
                        : `${project} has no service accounts to check.`);
  } catch (error) {
    if (project !== $("project").value.trim()) return;
    options($("account"), [], "Not loaded");
    say(error.message, "error", error.setup);
  }
  ready();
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
    const label = svg("text", { x: Math.max(-160, Math.min(160, x)), y: y + 23 }, group);
    label.textContent = use.name.length > 22 ? use.name.slice(0, 21) + "…" : use.name;
    svg("title", {}, group).textContent = use.name;
    return group;
  });
  svg("circle", { r: 16, class: "core" }, map);
  return nodes;
}

function show(data) {
  const count = data.uses.length;
  $("headline").textContent = count
    ? `${count} ${count === 1 ? "thing depends" : "things depend"} on this account`
    : "No current use found";
  $("target").textContent = data.account;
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

  const list = (id, items, empty) => $(id).replaceChildren(...(items.length ? items : [empty]).map(t => el("li", t)));
  list("roles", data.roles.map(r => `${r.role} on ${r.resource}`), "No direct roles found");
  list("actors", data.actors.map(a => `${a.member} (${a.role})`), "Nobody found in this project");
  list("blind", data.blind_spots, "");
  $("past").textContent = `Also seen in ${data.past} past records (builds, old revisions, backups).`;
  $("result").hidden = false;
}

$("form").addEventListener("submit", async event => {
  event.preventDefault();
  const question = $("question").value.trim();
  const body = { project: $("project").value.trim(), question, account: question ? "" : $("account").value };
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
$("project").addEventListener("change", loadAccounts);
$("account").addEventListener("change", () => { $("question").value = ""; ready(); });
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
    await loadAccounts();
  } catch (error) {
    say(error.message, "error");
  }
})();
