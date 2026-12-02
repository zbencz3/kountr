// Draws the pipeline canvas and fills in live state from the public GitHub API.
// Everything from the network is written with textContent, never as HTML.

import { BUILD_LABEL, BUILD_SHORT, CANVAS, EDGES, NODE, NODES } from "./pipeline.js";
import { AGENT_WORKFLOW, RELEASE_WORKFLOW, deriveCanvas, isRunOf, latestRun, stateOf } from "./state.js";

const API = "https://api.github.com/repos/zbencz3/kountr";
const REFRESH_MS = 5 * 60 * 1000; // at most four requests per refresh; the API allows 60 an hour without a login
const SVG = "http://www.w3.org/2000/svg";

const byId = Object.fromEntries(NODES.map((node) => [node.id, node]));
let live = {};
let focus = null; // the issue in flight and the step it is at, when there is one
let selected = "release";

const svg = (name, attributes = {}, text) => {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
};
const html = (name, className, text) => {
  const element = document.createElement(name);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
};

// ---------------------------------------------------------------------------------- canvas

function edgePath([fromId, toId, style]) {
  const a = byId[fromId];
  const b = byId[toId];
  const midY = (node) => node.y + NODE.height / 2;
  const midX = (node) => node.x + NODE.width / 2;
  if (style === "retry") {
    const from = midX(a) - 28;
    const to = midX(b) + 28;
    return `M ${from} ${a.y} C ${from} ${a.y - 62}, ${to} ${b.y - 62}, ${to} ${b.y - 7}`;
  }
  if (style === "loop") {
    return `M ${a.x} ${midY(a)} C ${a.x - 150} ${midY(a)}, ${midX(b)} ${midY(a) - 20}, ${midX(b)} ${b.y + NODE.height + 8}`;
  }
  if (a.x === b.x) return `M ${midX(a)} ${a.y + NODE.height} L ${midX(b)} ${b.y - 8}`;
  return a.x < b.x
    ? `M ${a.x + NODE.width} ${midY(a)} L ${b.x - 8} ${midY(b)}`
    : `M ${a.x} ${midY(a)} L ${b.x + NODE.width + 8} ${midY(b)}`;
}

function nodeShape(node) {
  const { width: w, height: h } = NODE;
  if (node.kind !== "gate") return svg("rect", { class: "shape", width: w, height: h, rx: 9 });
  const cut = 16; // gates are drawn with cut corners
  const points = [[cut, 0], [w - cut, 0], [w, h / 2], [w - cut, h], [cut, h], [0, h / 2]];
  return svg("polygon", { class: "shape", points: points.map((p) => p.join(",")).join(" ") });
}

/** An arrow the issue in flight has already gone along: from a finished step to a finished or current one. */
const travelled = ([fromId, toId, style]) => !style && Boolean(live[fromId]?.behind && (live[toId]?.behind || live[toId]?.current));

function drawCanvas() {
  const canvas = document.getElementById("canvas");
  canvas.setAttribute("viewBox", `0 0 ${CANVAS.width} ${CANVAS.height}`);
  canvas.classList.toggle("intro", canvas.childElementCount === 0); // nodes rise in once, not on every redraw
  canvas.replaceChildren();

  const defs = svg("defs");
  const marker = svg("marker", { id: "arrow", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto" });
  marker.append(svg("path", { d: "M 0 0 L 10 5 L 0 10 z", class: "arrowhead" }));
  defs.append(marker);
  canvas.append(defs);

  for (const edge of EDGES) {
    const exists = byId[edge[0]].build !== "planned" && byId[edge[1]].build !== "planned";
    canvas.append(svg("path", {
      d: edgePath(edge),
      class: `edge ${exists ? "edge-live" : "edge-planned"} ${edge[2] ? `edge-${edge[2]}` : ""} ${travelled(edge) ? "edge-done" : ""}`,
      "marker-end": "url(#arrow)",
    }));
  }
  const retry = byId.verify;
  canvas.append(svg("text", { class: "edge-note", x: retry.x - 62, y: retry.y - 58 }, "fails: try again"));
  canvas.append(svg("text", { class: "edge-note", x: 52, y: 300 }, "feedback becomes"));
  canvas.append(svg("text", { class: "edge-note", x: 52, y: 314 }, "new issues"));

  NODES.forEach((node, index) => {
    const state = live[node.id]?.state ?? "idle";
    const group = svg("g", {
      class: `node kind-${node.kind} build-${node.build} state-${state} ${node.id === selected ? "selected" : ""} ${["current", "behind", "ahead"].filter((mark) => live[node.id]?.[mark]).join(" ")}`,
      transform: `translate(${node.x} ${node.y})`,
      tabindex: 0,
      role: "button",
      "aria-pressed": node.id === selected,
      "aria-label": `${node.title}: ${BUILD_LABEL[node.build]}${live[node.id] ? `, ${live[node.id].label}` : ""}`,
    });
    group.style.setProperty("--order", index); // through the CSSOM: the page's CSP forbids style attributes
    const inset = node.kind === "gate" ? 22 : 14;
    group.append(
      nodeShape(node),
      svg("text", { class: "number", x: inset, y: 23 }, node.number.padStart(2, "0")),
      svg("text", { class: "title", x: inset, y: 43 }, node.title),
      svg("circle", { class: "dot", cx: inset + 4, cy: 59, r: 4 }),
      svg("text", { class: "status", x: inset + 14, y: 62.5 }, live[node.id]?.short ?? BUILD_SHORT[node.build]),
    );
    const choose = () => {
      selected = node.id;
      drawCanvas();
      drawDetails();
      document.querySelector(".node.selected")?.focus({ preventScroll: true });
    };
    group.addEventListener("click", choose);
    group.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); choose(); }
    });
    canvas.append(group);
  });
}

/** The line above the canvas: which issue is moving, and where it is. */
function drawNow() {
  const now = document.getElementById("now");
  if (!focus) {
    now.replaceChildren(html("span", "now-tag idle", "now"), html("span", "now-text", "Nothing in flight. Open an issue to start the flow."));
    return;
  }
  const node = byId[focus.node];
  const link = html("a", "now-issue", focus.issue ? `Issue #${focus.issue}` : "An issue");
  link.href = focus.url;
  now.replaceChildren(
    html("span", `now-tag state-${focus.state}`, "now"),
    link,
    html("span", "now-text", focus.title),
    html("span", "now-step", `step ${node.number} · ${node.title}`),
    html("span", "now-detail", focus.detail),
  );
}

// ---------------------------------------------------------------------------------- details

function drawDetails() {
  const node = byId[selected];
  const panel = document.getElementById("details");
  const current = live[node.id];
  const heading = html("h2", "", node.title);
  heading.prepend(html("span", "tag", node.kind === "gate" ? `gate ${node.number}` : `step ${node.number}`));

  const status = html("p", `chips`);
  status.append(html("span", `chip build-${node.build}`, BUILD_LABEL[node.build]));
  if (current) {
    const chip = html(current.url ? "a" : "span", `chip state-${current.state}`, current.label);
    if (current.url) chip.href = current.url;
    status.append(chip);
  }

  const facts = html("ul", "facts");
  for (const fact of node.facts) facts.append(html("li", "", fact));

  const links = html("p", "links");
  for (const link of node.links) {
    const anchor = html("a", "", link.label);
    anchor.href = link.href;
    links.append(anchor);
  }
  panel.replaceChildren(heading, status, html("p", "summary", node.summary), facts, links);
}

// ---------------------------------------------------------------------------------- runs

const ago = (iso) => {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 60 * 24) return `${Math.round(minutes / 60)} h ago`;
  return `${Math.round(minutes / 1440)} d ago`;
};

function drawRuns(runs) {
  const list = document.getElementById("runs");
  const shown = runs.filter((run) => run.conclusion !== "skipped").slice(0, 6);
  if (shown.length === 0) {
    list.replaceChildren(html("li", "empty", "No workflow runs yet."));
    return;
  }
  list.replaceChildren(...shown.map((run) => {
    const state = stateOf(run);
    const item = html("li", `run state-${state}`);
    const link = html("a", "", isRunOf(run, AGENT_WORKFLOW) && run.name !== AGENT_WORKFLOW ? `${AGENT_WORKFLOW} · ${run.name}` : run.name);
    link.href = run.html_url;
    item.append(
      html("span", "dot"),
      link,
      html("span", "branch", run.head_branch ?? ""),
      html("span", "outcome", state),
      html("time", "", ago(run.run_started_at ?? run.created_at)),
    );
    return item;
  }));
}

// ---------------------------------------------------------------------------------- live data

async function get(path) {
  const response = await fetch(`${API}${path}`, { headers: { Accept: "application/vnd.github+json" } });
  if (!response.ok) {
    // Keep GitHub's own words: the status alone does not say whether this is a rate limit or an outage.
    let message = "";
    try { message = (await response.json()).message ?? ""; } catch { /* no JSON body */ }
    throw new Error(`GET ${path} → HTTP ${response.status} ${response.statusText} ${message}`.trim());
  }
  return response.json();
}

const KEPT = "kountr-pipeline-status"; // the last good answer, kept in this browser only
const clock = (time) => new Date(time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

function show(data) {
  ({ live, focus } = deriveCanvas(data));
  if (focus) selected = focus.node;
  drawRuns(data.runs);
}

async function refresh() {
  const stamp = document.getElementById("stamp");
  const problem = document.getElementById("problem");
  stamp.textContent = "checking GitHub…";
  try {
    const [{ workflow_runs: runs }, issues] = await Promise.all([
      get("/actions/runs?per_page=40"),
      get("/issues?state=open&per_page=100"),
    ]);
    const jobsOf = async (run) => (run ? (await get(`/actions/runs/${run.id}/jobs?per_page=30`)).jobs : []);
    const [releaseJobs, agentJobs] = await Promise.all([
      jobsOf(latestRun(runs, RELEASE_WORKFLOW)),
      jobsOf(latestRun(runs, AGENT_WORKFLOW)),
    ]);
    show({ runs, releaseJobs, agentJobs, issues });
    problem.hidden = true;
    stamp.textContent = `live from GitHub · ${clock(Date.now())}`;
    try { localStorage.setItem(KEPT, JSON.stringify({ at: Date.now(), runs, releaseJobs, agentJobs, issues })); } catch { /* storage is full or off */ }
  } catch (error) {
    // GitHub refused (usually the hourly limit for anonymous requests): show the last answer this browser got, and say how old it is.
    let kept = null;
    try { kept = JSON.parse(localStorage.getItem(KEPT)); } catch { /* nothing kept, or storage is off */ }
    if (kept) show(kept);
    document.getElementById("problem-text").textContent = kept
      ? `GitHub would not answer just now, so this is the status from ${clock(kept.at)}. It allows a limited number of anonymous requests per hour; the page tries again by itself.`
      : "Live status could not be loaded, so the canvas shows only which steps exist. GitHub allows a limited number of anonymous requests per hour; try again later.";
    document.getElementById("problem-detail").textContent = String(error.message ?? error);
    problem.hidden = false;
    stamp.textContent = kept ? `status from ${clock(kept.at)}` : "live status unavailable";
  }
  drawNow();
  drawCanvas();
  drawDetails();
}

drawCanvas();
drawDetails();
refresh();
document.getElementById("refresh").addEventListener("click", refresh);
setInterval(() => { if (!document.hidden) refresh(); }, REFRESH_MS);
