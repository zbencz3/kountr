import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { shareText, tiles } from "../metrics.js";

// The numbers metrics.py built from the seven agent runs of 2 December 2026.
const DAY_ONE = {
  runs: 7, since: "2026-12-02T08:44:18Z", revisions: 0,
  first_pass: { k: 5, n: 6, rate: 0.833, low: 0.436, high: 0.97 },
  pulls: { opened: 4, merged: 2, closed: 0, open: 2 },
  acceptance: { k: 2, n: 2, rate: 1.0, low: 0.342, high: 1.0 },
  spend: { total: 0.45, per_merged: 0.23 },
  hours: { first_run_to_pull: 0.6, pull_to_merge: 1.5 },
  without_pull: [], recent: [],
};

test("a share is never shown without its interval", () => {
  assert.equal(shareText({ k: 2, n: 2, rate: 1, low: 0.342, high: 1 }), "2 of 2 (100%, 95% interval 34%–100%)");
  assert.equal(shareText({ k: 0, n: 0, rate: null }), "nothing to count yet");
  assert.equal(shareText(undefined, "none"), "none");
});

test("the tiles say what the numbers are, with the failures counted in", () => {
  const shown = tiles(DAY_ONE);
  assert.deepEqual(shown.map((tile) => [tile.label, tile.value]), [
    ["Merged changes", "2 of 4"], ["First attempt passed", "5 of 6"], ["Model spend", "$0.45"],
    ["Time to a pull request", "0.6 h"], ["Agent runs", "7"]]);
  assert.match(shown[0].detail, /95% interval 34%–100%/);
  assert.match(shown[1].detail, /83% .*95% interval 44%–97%/);
  assert.equal(shown[2].detail, "$0.23 per merged change, failed runs included");
  assert.match(shown[3].detail, /1.5 h to the owner's merge/);
});

test("before anything is decided or merged, the tiles say so instead of showing zeros as rates", () => {
  const early = { ...DAY_ONE, pulls: { opened: 1, merged: 0, closed: 0, open: 1 }, acceptance: { k: 0, n: 0 },
    first_pass: { k: 0, n: 0 }, spend: { total: 0.04, per_merged: null }, hours: { first_run_to_pull: null, pull_to_merge: null } };
  const shown = tiles(early);
  assert.equal(shown[0].detail, "no pull request decided yet");
  assert.deepEqual([shown[1].value, shown[1].detail], ["–", "no run has reached the checks yet"]);
  assert.equal(shown[2].detail, "nothing merged yet");
  assert.equal(shown[3].value, "–");
  assert.deepEqual(tiles({ runs: 0 }), []);
  assert.deepEqual(tiles(undefined), []);
});

test("the page has a place for the numbers and the published site carries the file", () => {
  assert.match(readFileSync(new URL("../index.html", import.meta.url), "utf8"), /<section id="numbers"/);
  assert.match(readFileSync(new URL("../../.github/workflows/pages.yml", import.meta.url), "utf8"), /site\/metrics\.js/);
  assert.match(readFileSync(new URL("../app.js", import.meta.url), "utf8"), /drawMetrics\(status\.metrics\)/);
});
