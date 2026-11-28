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
