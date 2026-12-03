// Draws the pipeline canvas and fills in live state from status.json, which a workflow publishes with the page.
// Everything from the network is written with textContent, never as HTML.

import { drawMetrics } from "./metrics.js";
import { BUILD_LABEL, BUILD_SHORT, CANVAS, EDGES, NODE, NODES } from "./pipeline.js";
import { AGENT_WORKFLOW, canvasFor, deriveCanvas, inFlight, isRunOf, lastAgentRun, nextStep, OWNER_STEPS, RELEASE_START, releaseOffer, releaseRow, stateOf, withReleaseOffer } from "./state.js";

const STATUS_FILE = "status.json";
const REFRESH_MS = 60 * 1000; // the file is rewritten about once a minute while a run is moving
const STALE_MS = 3 * 60 * 60 * 1000; // it is rewritten at least hourly, so three hours means something broke
const SVG = "http://www.w3.org/2000/svg";

const byId = Object.fromEntries(NODES.map((node) => [node.id, node]));
let live = {};
let offer = null; // a release worth starting, when main is ahead of the newest build
let last = null; // the newest finished agent run, shown when nothing is in flight
let shownAt = null; // when the status on screen was written; null until one has loaded
let focus = null; // the issue in flight and the step it is at, when there is one
let release = null; // a release under way, if any
let rows = []; // every issue in the pipeline, when there are several
let followed = null; // the issue the reader picked from that list; null follows the pipeline's own choice
let status = null; // the last status file that loaded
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

/** The small label above a step's title: its number, or for a gate, who acts there. */
const stepLabel = (node) => (node.kind === "gate" ? "YOU DECIDE" : node.number.padStart(2, "0"));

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
      svg("text", { class: "number", x: inset, y: 23 }, stepLabel(node)),
      svg("text", { class: "title", x: inset, y: 43 }, node.title),
      svg("circle", { class: "dot", cx: inset + 4, cy: 59, r: 4 }),
      svg("text", { class: "status", x: inset + 14, y: 62.5 }, live[node.id]?.short ?? BUILD_SHORT[node.build]),
    );
    if (live[node.id]?.behind && state === "passed") {
      // A finished step gets a tick in its corner, so "done" does not depend on telling greens apart.
      const x = NODE.width - (node.kind === "gate" ? 30 : 20);
      group.append(svg("circle", { class: "tick-disc", cx: x, cy: 19, r: 8.5 }), svg("path", { class: "tick", d: `M ${x - 4} 19 l 3 3.2 l 5.2 -6.4` }));
    }
    const choose = () => {
      // A step that waits for the owner takes the owner to where the decision is made.
      const waiting = live[node.id];
      if (OWNER_STEPS.includes(node.id) && waiting?.state === "waiting" && waiting.url) window.open(waiting.url, "_blank", "noopener");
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
    if (release) {
      const node = byId[release.node];
      const link = html("a", "now-issue", release.title);
      link.href = release.url;
      now.replaceChildren(html("span", `now-tag state-${release.state}`, "now"), link,
        html("span", "now-step", node.kind === "gate" ? node.title : `step ${node.number} · ${node.title}`), html("span", "now-detail", release.detail));
      return;
    }
    const parts = [html("span", "now-tag idle", "now"), html("span", "now-text", "Nothing in flight. Open an issue to start the flow.")];
    if (last) {
      const link = html("a", "now-issue", last.issue ? `issue #${last.issue}` : "an issue");
      link.href = last.url;
      parts.push(html("span", "now-detail", "Last agent run:"), link, html("span", "now-detail", `${last.state === "passed" ? "finished" : last.state}, ${ago(last.at)}`));
    }
    if (offer) {
      const start = html("a", "now-issue", "Start a release");
      start.href = RELEASE_START;
      parts.push(html("span", "now-step", "Ready to release"), html("span", "now-detail", `main has changes testers do not have yet (last build ${offer.build}).`), start);
    }
    now.replaceChildren(...parts);
    return;
  }
  const node = byId[focus.node];
  const link = html("a", "now-issue", focus.issue ? `Issue #${focus.issue}` : "An issue");
  link.href = focus.url;
  now.replaceChildren(
    html("span", `now-tag state-${focus.state}`, "now"),
    link,
    html("span", "now-text", focus.title),
    html("span", "now-step", node.kind === "gate" ? node.title : `step ${node.number} · ${node.title}`),
    html("span", "now-detail", focus.detail),
  );
}

/** With several issues in the pipeline: one row each. Picking a row makes the canvas follow that issue. */
function drawFlights() {
  const list = document.getElementById("flights");
  list.hidden = rows.length < 2;
  list.replaceChildren(...(list.hidden ? [] : rows.map((row) => {
    const node = byId[row.node];
    const button = html("button", `flight state-${row.state}`);
    button.type = "button";
    button.setAttribute("aria-pressed", String(row.issue !== null && focus?.issue === row.issue));
    button.append(
      html("span", "dot"),
      html("span", "flight-issue", row.issue ? `#${row.issue}` : row === release ? "build" : "#?"),
      html("span", "flight-title", row.title),
      html("span", "flight-step", node.kind === "gate" ? node.title : `${node.number} · ${node.title}`),
      html("span", "flight-detail", row.short ?? row.detail),
    );
    const isRelease = row === release; // decided now: show() below builds a new row object
    button.addEventListener("click", () => {
      followed = row.issue;
      show();
      if (isRelease) { selected = row.node; drawCanvas(); drawDetails(); } // the release is not an issue: show its step
    });
    const item = html("li");
    item.append(button);
    return item;
  })));
}

/** Work the canvas out again from the status on hand, for the followed issue, and draw everything. */
function show() {
  if (status) {
    ({ live, focus } = deriveCanvas(status));
    release = releaseRow(status);
    rows = [...inFlight(status), ...(release ? [release] : [])];
    const picked = followed === null ? null : canvasFor(status, followed);
    if (picked) ({ live, focus } = picked);
    else followed = null; // nothing picked, or it left the pipeline: the pipeline's own choice
    if (focus) selected = focus.node;
    last = focus ? null : lastAgentRun(status.runs);
    offer = releaseOffer(status);
    live = withReleaseOffer(live, offer);
  }
  drawNow();
  drawFlights();
  drawCanvas();
  drawDetails();
}

// ---------------------------------------------------------------------------------- details

function drawDetails() {
  const node = byId[selected];
  const panel = document.getElementById("details");
  const current = live[node.id];
  const heading = html("h2", "", node.title);
  heading.prepend(html("span", "tag", node.kind === "gate" ? "you decide" : `step ${node.number}`));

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
  // What to do next: first thing under the heading, because that is what the reader came for.
  const step = nextStep(node, current);
  const next = html("div", `next ${step.yours ? "yours" : "pipeline"} ${step.here ? "here" : ""}`);
  next.append(html("p", "next-title", step.title), html("p", "next-text", step.text));
  if (step.url) {
    const open = html("a", "next-link", step.linkLabel);
    open.href = step.url;
    next.append(open);
  }
  panel.replaceChildren(heading, status, next, html("p", "summary", node.summary), facts, links);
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

const clock = (time) => new Date(time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

/** The status file a workflow publishes next to this page (see .github/workflows/pages.yml). */
async function readStatus() {
  const response = await fetch(STATUS_FILE, { cache: "no-store" });
  if (!response.ok) throw new Error(`GET ${STATUS_FILE} → HTTP ${response.status} ${response.statusText}`.trim());
  return response.json();
}

async function refresh() {
  const stamp = document.getElementById("stamp");
  const problem = document.getElementById("problem");
  const explain = (text, detail) => {
    document.getElementById("problem-text").textContent = text;
    document.getElementById("problem-detail").textContent = detail;
    problem.hidden = false;
  };
  try {
    status = await readStatus();
    drawRuns(status.runs);
    drawMetrics(status.metrics);
    stamp.textContent = `status from GitHub · ${clock(status.at)}`;
    shownAt = status.at;
    const age = Date.now() - new Date(status.at).getTime();
    if (age > STALE_MS) explain("This status is old: the workflow that refreshes it has not run for a while.", `status.json was written at ${status.at}`);
    else problem.hidden = true;
  } catch (error) {
    // A refresh that fails keeps what is on screen: the last status is better than none.
    if (shownAt) {
      explain(`Showing the status from ${clock(shownAt)}. The latest update did not load; the page retries every minute.`, String(error.message ?? error));
      stamp.textContent = `status from GitHub · ${clock(shownAt)} (not refreshed)`;
    } else {
      explain("Live status did not load. You can still explore the steps below; the page retries every minute.", String(error.message ?? error));
      stamp.textContent = "live status not available";
    }
  }
  show();
}

drawCanvas();
drawDetails();
refresh();
document.getElementById("refresh").addEventListener("click", refresh);
setInterval(() => { if (!document.hidden) refresh(); }, REFRESH_MS);
