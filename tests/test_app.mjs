import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import {
  acceptance,
  candidates,
  exercise,
  filterPairs,
  methods,
  outcome,
  riskCurve,
} from "../website/model.mjs";
const summary = JSON.parse(
  await readFile(new URL("../website/data/summary.json", import.meta.url)),
);
const { pairs, measurement_sha256 } = JSON.parse(
  await readFile(new URL("../website/data/cases.json", import.meta.url)),
);

test("all shipped method rankings match independently validated scientific results", () => {
  assert.equal(measurement_sha256, summary.measurement_sha256);
  assert.equal(pairs.length, 160);
  assert.deepEqual(
    Object.keys(methods).sort(),
    Object.keys(summary.metrics.original).sort(),
  );
  for (const view of ["original", "withheld"])
    for (const method of Object.keys(methods)) {
      const values = pairs.map((pair) => outcome(pair, method, view));
      const expected = summary.metrics[view][method];
      assert.equal(
        values.reduce((a, b) => a + b, 0) / 160,
        expected.pair_rank,
        `${view}/${method}`,
      );
      assert.equal(values.filter((v) => v === 1).length, expected.wins);
      assert.equal(values.filter((v) => v === 0.5).length, expected.ties);
    }
});
test("every development cutoff keeps the backend counts and undefined errors", () => {
  for (const view of ["original", "withheld"])
    for (const method of Object.keys(methods)) {
      const observed = acceptance(
        candidates(pairs, view),
        method,
        summary.thresholds[method].setting.threshold,
      );
      const expected = summary.thresholds[method][view];
      assert.equal(observed.accepted, expected.accepted);
      assert.equal(observed.wrong, expected.wrong_accepted);
      assert.equal(observed.error, expected.selective_error);
      assert.equal(
        observed.falseRefusals,
        expected.right_candidate_false_refusals,
      );
    }
  assert.equal(
    acceptance(
      candidates(pairs, "withheld"),
      "l_ce",
      summary.thresholds.l_ce.setting.threshold,
    ).error,
    null,
  );
});
test("curve contains attainable nonempty tied cutoffs without invented zero-error origin", () => {
  const rows = [
    { gold: 1, scores: { C: 0.5 } },
    { gold: 0, scores: { C: 0.5 } },
  ];
  assert.deepEqual(riskCurve(rows, "C"), [
    {
      threshold: 0.5,
      accepted: 2,
      total: 2,
      wrong: 1,
      error: 0.5,
      falseRefusals: 0,
    },
  ]);
  assert.equal(acceptance(rows, "C", 0.6).error, null);
});
test("queue filters handle exact pair numbers and an empty search", () => {
  assert.equal(
    filterPairs(pairs, "no-such-pair", "all", "l_ce", "original").length,
    0,
  );
  assert.equal(filterPairs(pairs, "1", "all", "l_ce", "original")[0].number, 1);
  assert.equal(filterPairs(pairs, "", "misses", "l_ce", "original").length, 3);
});
test("authored exercise releases only the supported answer with source and pointer", () => {
  for (const source of [false, true])
    for (const pointer of [false, true])
      for (const answer of ["copper", "silver"]) {
        assert.equal(
          exercise({ source, pointer, answer }).canRelease,
          source && pointer && answer === "copper",
        );
      }
});

test("initial HTML has the five actual first-pair traces before any async script", async () => {
  const html = await readFile(
    new URL("../website/index.html", import.meta.url),
    "utf8",
  );
  assert.ok(html.includes(`data-initial-pair="${summary.hero_pair.id}"`));
  const rows = [
    ...html.matchAll(
      /data-probe="([CSEMN])" data-present="([^"]+)" data-withheld="([^"]+)"/g,
    ),
  ];
  assert.equal(rows.length, 5);
  for (const [, key, present, withheld] of rows) {
    assert.equal(
      Number(present),
      summary.hero_pair.candidates[0].original.native[key],
    );
    assert.equal(
      Number(withheld),
      summary.hero_pair.candidates[0].withheld.native[key],
    );
  }
  assert.ok(
    html.includes(
      `${summary.metrics.original.l_ce.wins} / ${summary.metrics.original.l_ce.pairs} pairs ranked correctly`,
    ),
  );
  assert.doesNotMatch(
    html,
    /Loading case identity|Loading the validated finding/,
  );
});

test("a case request before summary load cannot poison the later retry promise", async () => {
  const { createContext, runInContext } = await import("node:vm");
  const code = await readFile(
    new URL("../website/app.mjs", import.meta.url),
    "utf8",
  );
  const start = code.indexOf("async function loadCases() {");
  const end = code.indexOf("\nfunction currentPair()", start);
  assert.ok(start >= 0 && end > start);
  const elements = new Map(
    ["case-loading", "cases-error", "case-layout"].map((id) => [
      id,
      { hidden: true },
    ]),
  );
  let rendered = 0;
  const context = createContext({
    summary: null,
    pairs: null,
    casePromise: null,
    $: (id) => elements.get(id),
    getData: async () => ({ measurement_sha256, pairs }),
    renderCases: () => {
      rendered++;
    },
    renderRisk: () => {},
  });
  runInContext(
    code.slice(start, end) + "\nglobalThis.loadCases = loadCases;",
    context,
  );
  assert.equal(await context.loadCases(), null);
  assert.equal(
    context.casePromise,
    null,
    "early unavailable summary must not leave a resolved promise cached",
  );
  context.summary = summary;
  assert.equal((await context.loadCases()).length, 160);
  assert.equal(rendered, 1);
  assert.equal(elements.get("case-layout").hidden, false);
});
