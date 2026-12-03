// The pipeline's numbers, from the "metrics" part of status.json (built by scripts/pipeline/metrics.py from
// the ledger of agent runs). Shares are shown with their 95% interval: with a handful of runs, one
// percentage on its own claims more than the data can support.

const pct = (value) => `${Math.round(value * 100)}%`;
const money = (value) => `$${Number(value ?? 0).toFixed(2)}`;
const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

/** "5 of 6 (83%, 95% interval 44%–97%)", or a plain sentence when there is nothing to divide yet. */
export function shareText(share, none = "nothing to count yet") {
  if (!share || !share.n) return none;
  return `${share.k} of ${share.n} (${pct(share.rate)}, 95% interval ${pct(share.low)}–${pct(share.high)})`;
}

/** The tiles at the top of the numbers section: { label, value, detail }. Pure, so it can be tested. */
export function tiles(metrics) {
  if (!metrics || !metrics.runs) return [];
  const pulls = metrics.pulls ?? {};
  const decided = (pulls.merged ?? 0) + (pulls.closed ?? 0);
  const hours = metrics.hours ?? {};
  const time = (value) => (value === null || value === undefined ? "–" : `${value} h`);
  const first = metrics.first_pass ?? {};
  const perMerged = metrics.spend?.per_merged;
  return [
    { label: "Merged changes", value: `${pulls.merged ?? 0} of ${pulls.opened ?? 0}`,
      detail: decided ? `accepted: ${shareText(metrics.acceptance)} of the pull requests decided so far` : "no pull request decided yet" },
    { label: "First attempt passed", value: first.n ? `${first.k} of ${first.n}` : "–",
      detail: first.n ? `${pct(first.rate)} built and passed the tests at once (95% interval ${pct(first.low)}–${pct(first.high)})`
        : "no run has reached the checks yet" },
    { label: "Model spend", value: money(metrics.spend?.total),
      detail: perMerged === null || perMerged === undefined ? "nothing merged yet" : `${money(perMerged)} per merged change, failed runs included` },
    { label: "Time to a pull request", value: time(hours.first_run_to_pull),
      detail: `median from the agent's first run; then ${time(hours.pull_to_merge)} to the owner's merge` },
    { label: "Agent runs", value: String(metrics.runs),
      detail: `since ${String(metrics.since ?? "").slice(0, 10)} · ${plural(metrics.revisions ?? 0, "revision")} after review` },
  ];
}

const html = (name, className, text) => {
  const element = document.createElement(name);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
};

/** Everything here comes from status.json and is written with textContent, never as HTML. */
export function drawMetrics(metrics) {
  const section = document.getElementById("numbers");
  if (!section) return;
  const shown = tiles(metrics);
  section.hidden = shown.length === 0;
  if (section.hidden) return;

  const grid = html("div", "tiles");
  for (const tile of shown) {
    const box = html("div", "tile");
    box.append(html("p", "tile-label", tile.label), html("p", "tile-value", tile.value), html("p", "tile-detail", tile.detail));
    grid.append(box);
  }

  const misses = html("div", "misses");
  misses.append(html("h3", "", "Runs without a pull request, by reason"));
  const list = html("ul", "");
  for (const miss of metrics.without_pull ?? []) {
    const item = html("li", "");
    item.append(html("span", "miss-count", String(miss.count)), html("span", "", miss.label));
    list.append(item);
  }
  if (!list.childElementCount) list.append(html("li", "empty", "none"));
  misses.append(list);

  const table = html("table", "run-table");
  table.append(html("caption", "", "The last agent runs"));
  const head = html("tr", "");
  for (const title of ["Issue", "Started (UTC)", "Outcome", "Attempts", "Cost"]) head.append(html("th", "", title));
  table.append(head);
  for (const run of metrics.recent ?? []) {
    const row = html("tr", run.outcome === "pull-request" ? "ok" : "miss");
    row.append(
      html("td", "", `#${run.issue}${run.revision ? " (revision)" : ""}`),
      html("td", "", String(run.started ?? "").slice(0, 16).replace("T", " ")),
      html("td", "", run.label),
      html("td", "num", String(run.attempts ?? "")),
      html("td", "num", money(run.cost_usd)),
    );
    table.append(row);
  }

  const note = html("p", "numbers-note",
    "From the pipeline's ledger: one line per agent run, written by the run itself. Shares carry a 95% Wilson interval; "
    + "with this few runs the intervals are wide, and that is the honest reading.");
  section.replaceChildren(html("h2", "", "What the agent has done"), grid, misses, table, note);
}
