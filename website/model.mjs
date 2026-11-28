export const methods = {
  l_ce: "Evidence calibrator",
  l_cs: "Internal calibrator",
  l_cn: "Neutral calibrator",
  C: "Answer likelihood",
  S: "Internal certainty",
  N: "Neutral certainty",
  CS: "Likelihood + internal",
  CN: "Likelihood + neutral",
  copy: "Source word overlap",
  short: "Shorter answer",
  minicheck: "MiniCheck support",
  E: "Evidence certainty",
  CE: "Likelihood + evidence",
};
export const channels = [
  ["C", "Answer likelihood"],
  ["S", "Internal certainty"],
  ["E", "Evidence certainty"],
  ["N", "Neutral certainty"],
  ["M", "MiniCheck support"],
];
export function outcome(pair, method, view) {
  const right = pair.candidates.find((c) => c.gold === 1)[view].scores[method];
  const other = pair.candidates.find((c) => c.gold === 0)[view].scores[method];
  return right > other ? 1 : right === other ? 0.5 : 0;
}
export function candidates(pairs, view) {
  return pairs.flatMap((pair) =>
    pair.candidates.map((c) => ({ ...c, scores: c[view].scores })),
  );
}
export function acceptance(rows, method, threshold) {
  const chosen =
    threshold === null
      ? []
      : rows.filter((row) => row.scores[method] >= threshold);
  const wrong = chosen.filter((row) => row.gold === 0).length;
  return {
    accepted: chosen.length,
    total: rows.length,
    wrong,
    error: chosen.length ? wrong / chosen.length : null,
    falseRefusals:
      rows.filter((row) => row.gold === 1).length -
      chosen.filter((row) => row.gold === 1).length,
  };
}
export function riskCurve(rows, method) {
  return [...new Set(rows.map((row) => row.scores[method]))]
    .sort((a, b) => b - a)
    .map((threshold) => ({
      threshold,
      ...acceptance(rows, method, threshold),
    }));
}
export function filterPairs(pairs, query, status, method, view) {
  return pairs.filter(
    (pair) =>
      (!query ||
        pair.id.includes(query.toLowerCase()) ||
        String(pair.number) === query) &&
      (status === "all" ||
        (status === "wins" && outcome(pair, method, view) === 1) ||
        (status === "misses" && outcome(pair, method, view) === 0) ||
        (status === "ties" && outcome(pair, method, view) === 0.5)),
  );
}
export function exercise({ source, answer, pointer }) {
  const supported = answer === "copper";
  const canRelease = source && pointer && supported;
  return {
    canRelease,
    reason: !source
      ? "The source is missing. Request evidence before release."
      : !pointer
        ? "The answer has no evidence pointer. Add one before release."
        : !supported
          ? "The selected source says copper, while this answer says silver. Hold the answer."
          : "The answer and its evidence pointer agree with this authored source.",
  };
}
