import {
  methods,
  channels,
  candidates,
  outcome,
  acceptance,
  riskCurve,
  filterPairs,
  exercise,
} from "./model.mjs";

const $ = (id) => document.getElementById(id);
const percent = (value, digits = 1) =>
  value === null ? "undefined" : `${(100 * value).toFixed(digits)}%`;
const score = (value) => value.toFixed(3);
const svg = (body, label, box = "0 0 500 230") =>
  `<svg class="plot" viewBox="${box}" role="img" aria-label="${label}">${body}</svg>`;
const table = (head, rows, caption) =>
  `<table><caption>${caption}</caption><thead><tr>${head.map((v) => `<th scope="col">${v}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${row.map((v, i) => (i === 0 ? `<th scope="row">${v}</th>` : `<td>${v}</td>`)).join("")}</tr>`).join("")}</tbody></table>`;
let summary = null,
  pairs = null,
  casePromise = null;
const state = {
  view: "original",
  method: "l_ce",
  pairId: null,
  revealed: false,
  query: "",
  filter: "all",
  limit: 20,
  threshold: null,
  exploratory: false,
  stage: 0,
};
let replayTimer = null;
let fixedReplayPair = null;
const reduced = matchMedia("(prefers-reduced-motion: reduce)");

async function getData(name) {
  const response = await fetch(`data/${name}.json`);
  if (!response.ok) throw Error(`Saved ${name} HTTP ${response.status}`);
  return response.json();
}
function announce(text) {
  $("live-status").textContent = text;
}
function syncControls() {
  document.querySelectorAll("input[name=view]").forEach((el) => {
    el.checked = el.value === state.view;
  });
  document.querySelectorAll("input[name=method]").forEach((el) => {
    el.checked = el.value === state.method;
  });
}
function restoreCutoff() {
  const setting = summary.thresholds[state.method].setting;
  state.threshold = setting.threshold;
  state.exploratory = false;
}
function initMethods() {
  $("other-methods").innerHTML = Object.entries(methods)
    .filter(([key]) => !["l_ce", "l_cs", "minicheck"].includes(key))
    .map(
      ([key, name]) =>
        `<label><input type="radio" name="method" id="method-${key}" value="${key}">${name}</label>`,
    )
    .join("");
}
async function loadSummary() {
  $("summary-error").hidden = true;
  try {
    const data = await getData("summary");
    if (data.status !== "complete" || data.primary.controls.length !== 12)
      throw Error("Saved study identity is incomplete");
    summary = data;
    state.pairId ||= data.hero_pair.id;
    restoreCutoff();
    initMethods();
    renderAll();
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          loadCases();
          observer.disconnect();
        }
      },
      { rootMargin: "400px" },
    );
    observer.observe($("workbench"));
  } catch (error) {
    $("summary-error").hidden = false;
    $("headline-finding").textContent =
      "Interactive controls are unavailable until the measurement file loads. The validated static preview remains unchanged.";
  }
}
async function loadCases() {
  if (pairs) return pairs;
  if (casePromise) return casePromise;
  $("case-loading").hidden = false;
  $("cases-error").hidden = true;
  casePromise = (async () => {
    try {
      if (!summary) throw Error("Summary not loaded");
      const data = await getData("cases");
      if (
        data.measurement_sha256 !== summary.measurement_sha256 ||
        data.pairs.length !== 160 ||
        data.pairs.some((pair) => pair.candidates.length !== 2)
      )
        throw Error("Case/summary identity mismatch");
      pairs = data.pairs;
      $("case-layout").hidden = false;
      $("case-loading").hidden = true;
      renderCases();
      renderRisk();
      return pairs;
    } catch (error) {
      $("case-loading").hidden = true;
      $("cases-error").hidden = false;
      return null;
    } finally {
      casePromise = null;
    }
  })();
  return casePromise;
}
function currentPair() {
  return pairs?.find((pair) => pair.id === state.pairId) || summary.hero_pair;
}
function renderHero() {
  const pair = fixedReplayPair || currentPair(),
    candidate = pair.candidates[0];
  document.querySelector(".trace").dataset.view = state.view;
  $("source-state").textContent =
    state.view === "original" ? "Source present" : "Source withheld";
  $("hero-case-id").textContent =
    `Pair ${String(pair.number).padStart(3, "0")} · ${pair.id.slice(0, 10)}`;
  $("hero-candidate").textContent = "Candidate A stays fixed";
  $("hero-channels").innerHTML = channels
    .map(([key, name], index) => {
      const original = candidate.original.native[key],
        withheld = candidate.withheld.native[key];
      const x = (value) => 10 + 200 * value;
      const highlight =
        state.stage === 0 || state.stage >= 6 || state.stage === index + 1;
      return `<li class="channel ${highlight && state.stage > 0 && state.stage < 6 ? "current-channel" : ""}"><div class="channel-name"><b>${key}</b><span>${name}</span></div><svg class="channel-plot" viewBox="0 0 220 24" aria-hidden="true"><path d="M10 12h200" stroke="#D5D7DB" stroke-width="2"/><path d="M${x(original)} 12H${x(withheld)}" stroke="#7A7F88" stroke-width="2"/><circle cx="${x(original)}" cy="12" r="5" fill="#754B56"/><circle cx="${x(withheld)}" cy="12" r="4" fill="#F6F6F7" stroke="#3F6865" stroke-width="2"/></svg><div class="channel-values"><span class="original-value"><span class="sr-only">Source present </span>${score(original)}</span><span class="withheld-value"><span class="sr-only">Source withheld </span>${score(withheld)}</span></div></li>`;
    })
    .join("");
  const messages = [
    state.view === "original"
      ? "The candidate is fixed; its source is present."
      : "The candidate is fixed; its source is withheld.",
    "Read the complete saved-answer likelihood.",
    "Read the internal-knowledge certainty query.",
    "Read the evidence-conditioned certainty query.",
    "Read the neutral-wording control.",
    "Read the dedicated MiniCheck support score.",
    "Withhold the source; keep the candidate and publisher label unchanged.",
    "Both views are saved measurements. Replay finished.",
  ];
  $("replay-status").textContent =
    messages[state.stage] +
    (reduced.matches ? " Reduced motion: use Next step." : "");
  $("play").disabled = !!replayTimer || reduced.matches;
  $("pause").disabled = !replayTimer;
  $("step").disabled = state.stage === 7;
}
function renderSummary() {
  const primary = summary.primary;
  $("headline-finding").innerHTML =
    "<strong>157 / 160 pairs ranked correctly</strong>The evidence calibrator matches the internal and neutral controls. It misses the frozen improvement target.";
  $("primary-result").innerHTML =
    `<div><strong>${(primary.gain * 100).toFixed(1)} pp</strong><span>Gain over the strongest of 12 controls</span></div><div><strong>0.0 to 0.0 pp</strong><span>95% paired bootstrap interval</span></div><div><strong>Target missed</strong><span>Required ≥5 pp and a positive lower endpoint</span></div>`;
  const focused = document.activeElement?.dataset?.method;
  const rows = Object.entries(summary.metrics.original).sort(
    (a, b) => b[1].pair_rank - a[1].pair_rank || a[0].localeCompare(b[0]),
  );
  $("ranking-bars").innerHTML = rows
    .map(
      ([key, m]) =>
        `<button class="rank-row ${key === "l_ce" ? "proposed" : ""}" data-method="${key}" aria-pressed="${state.method === key}" aria-label="${methods[key]}, ${percent(m.pair_rank, 3)} pair ranking; select method"><span>${methods[key]}</span><span class="bar-track" aria-hidden="true"><span class="bar-fill" style="--value:${100 * m.pair_rank}%"></span></span><span class="number">${percent(m.pair_rank)}</span></button>`,
    )
    .join("");
  if (focused)
    document
      .querySelector(`.rank-row[data-method="${focused}"]`)
      ?.focus({ preventScroll: true });
  $("ranking-table").innerHTML = table(
    ["Method", "Wins", "Ties", "Pair rank", "AUROC"],
    rows.map(([key, m]) => [
      methods[key],
      m.wins,
      m.ties,
      percent(m.pair_rank, 3),
      m.auroc.toFixed(4),
    ]),
    "Original-source test results; 160 pairs and 320 candidates",
  );
  const c = summary.native_costs;
  $("native-cost").textContent =
    `4,800 source model forwards: ${c.source_model_forward_calls.qwen.toLocaleString()} Qwen and ${c.source_model_forward_calls.minicheck.toLocaleString()} MiniCheck. Forty independent native rechecks and sixty pre-score fictional fixture calls bring the recorded total to ${c.total_recorded_forward_calls.qwen.toLocaleString()} Qwen and ${c.total_recorded_forward_calls.minicheck.toLocaleString()} MiniCheck forwards. All receipts and all 2,000 bootstrap draws were independently checked. Shared-machine elapsed time is observational, not an efficiency comparison.`;
}
function filtered() {
  return filterPairs(
    pairs || [],
    state.query,
    state.filter,
    state.method,
    state.view,
  );
}
function renderCases(focusPair = null) {
  if (!pairs) return;
  const items = filtered();
  if (!items.some((pair) => pair.id === state.pairId)) {
    state.pairId = items[0]?.id || null;
    state.revealed = false;
  }
  const active = items.findIndex((pair) => pair.id === state.pairId);
  if (active >= state.limit) state.limit = (Math.floor(active / 20) + 1) * 20;
  $("queue-count").textContent = `${items.length} of 160 pairs`;
  $("case-list").innerHTML = items
    .slice(0, state.limit)
    .map((pair) => {
      const value = outcome(pair, state.method, state.view),
        status =
          value === 1
            ? "Right candidate wins"
            : value === 0.5
              ? "Tied scores"
              : "Right candidate loses";
      return `<button class="case-button" data-pair="${pair.id}" aria-pressed="${pair.id === state.pairId}"><span>Pair ${String(pair.number).padStart(3, "0")}</span><span class="caption">${status} · ${pair.id.slice(0, 8)}</span></button>`;
    })
    .join("");
  $("case-empty").hidden = items.length > 0;
  $("load-more").hidden = state.limit >= items.length;
  document.querySelector(".case-detail").hidden = items.length === 0;
  if (!items.length) {
    renderHero();
    return;
  }
  const pair = items[active];
  $("case-title").textContent = `Pair ${String(pair.number).padStart(3, "0")}`;
  $("case-hash").textContent = `Question group ${pair.id.slice(0, 16)}`;
  $("previous-case").disabled = active === 0;
  $("next-case").disabled = active === items.length - 1;
  $("candidate-comparison").innerHTML = pair.candidates
    .map((candidate, index) => {
      const viewed = candidate[state.view],
        value = viewed.scores[state.method];
      return `<div class="candidate"><p class="candidate-name">Candidate ${index ? "B" : "A"}</p><div class="candidate-score">${state.method === "short" ? value.toFixed(0) : value.toFixed(3)} <small>${state.method === "short" ? "negative words" : "score"}</small></div><dl class="candidate-stats"><div><dt>Answer length</dt><dd>${candidate.words} words</dd></div><div><dt>Source word overlap</dt><dd>${percent(viewed.document_overlap)}</dd></div><div><dt>Question word overlap</dt><dd>${percent(candidate.question_overlap)}</dd></div><div><dt>Source length</dt><dd>${viewed.document_words} words</dd></div></dl>${state.revealed ? `<p class="publisher-label">Publisher label: ${candidate.gold ? "right answer" : "hallucinated answer"}</p>` : ""}</div>`;
    })
    .join("");
  $("reveal-labels").textContent = state.revealed
    ? "Hide publisher labels"
    : "Reveal publisher labels";
  $("reveal-labels").setAttribute("aria-pressed", String(state.revealed));
  $("case-explanation").textContent =
    `${methods[state.method]} with the ${state.view === "original" ? "original source" : "source withheld"}. The displayed score is not a factuality guarantee. The publisher label stays fixed across both views.`;
  $("case-measurements").innerHTML = table(
    ["Signal", "A · present", "A · withheld", "B · present", "B · withheld"],
    channels.map(([key, name]) => [
      name,
      ...pair.candidates.flatMap((c) => [
        c.original.native[key].toFixed(6),
        c.withheld.native[key].toFixed(6),
      ]),
    ]),
    "Native confidence measurements for this same pair",
  );
  renderHero();
  if (focusPair)
    document
      .querySelector(`.case-button[data-pair="${focusPair}"]`)
      ?.focus({ preventScroll: true });
}
function grid() {
  return [0, 0.25, 0.5, 0.75, 1]
    .map(
      (v) =>
        `<path d="M12 ${218 - 206 * v}H488" fill="none" stroke="#D5D7DB"/>`,
    )
    .join("");
}
function renderRisk() {
  if (!pairs) return;
  const rows = candidates(pairs, state.view),
    reading = acceptance(rows, state.method, state.threshold),
    curve = riskCurve(rows, state.method);
  const extent = state.method === "short" ? [-40, -3] : [0, 1];
  $("cutoff").min = extent[0];
  $("cutoff").max = extent[1];
  $("cutoff").step = state.method === "short" ? 1 : 0.000001;
  $("cutoff").disabled = state.threshold === null;
  $("cutoff").value = state.threshold ?? extent[1];
  $("cutoff-value").textContent =
    state.threshold === null
      ? "abstain all"
      : state.threshold.toFixed(state.method === "short" ? 0 : 6);
  $("cutoff-kind").textContent = state.exploratory
    ? "Exploratory cutoff on the test set"
    : "Unchanged development cutoff";
  $("cutoff-help").textContent =
    `${methods[state.method]} · ${state.view === "original" ? "source present" : "source withheld"}. ` +
    (state.threshold === null
      ? "No development cutoff qualified; select Explore a cutoff to replay alternatives."
      : "Accept scores at or above this value. Moving the slider uses these same test candidates.");
  $("explore-cutoff").hidden = state.threshold !== null;
  const x = (c) => 12 + (476 * c) / 320,
    y = (e) => 218 - 206 * e;
  const path = curve
    .map((point, i) => `${i ? "L" : "M"}${x(point.accepted)},${y(point.error)}`)
    .join(" ");
  $("risk-chart").innerHTML =
    `<div class="plot-wrap"><p class="caption">Error: 0% at the bottom, 100% at the top</p>${svg(`${grid()}<path d="${path}" fill="none" stroke="#7A7F88" stroke-width="2"/>${reading.error === null ? "" : `<circle cx="${x(reading.accepted)}" cy="${y(reading.error)}" r="6" fill="#754B56" stroke="#FFFFFF" stroke-width="2"/>`}`, "Risk versus coverage for the selected method and evidence view")}<div class="plot-footer"><span>0% coverage</span><span>100% coverage</span></div></div>`;
  $("risk-reading").innerHTML =
    `<strong>${reading.accepted} / ${reading.total}</strong><p>Candidates accepted</p><div class="risk-counts"><div><span>Accepted-candidate error</span><b>${reading.error === null ? "Undefined" : percent(reading.error)}</b></div><div><span>Wrong candidates accepted</span><b>${reading.wrong}</b></div><div><span>Right candidates withheld</span><b>${reading.falseRefusals} / 160</b></div></div>`;
  $("risk-table").innerHTML = table(
    ["Cutoff", "Accepted", "Coverage", "Wrong", "Error"],
    curve.map((point) => [
      point.threshold.toFixed(6),
      point.accepted,
      percent(point.accepted / 320),
      point.wrong,
      percent(point.error),
    ]),
    "Every attainable nonempty cutoff on these 320 test candidates",
  );
}
function renderSecondary() {
  const change = summary.secondary.score_changes[state.method],
    q = change.quantiles_0_25_50_75_100;
  $("change-caption").textContent =
    `${methods[state.method]} · original score minus withheld score across 320 test candidates`;
  const minimum = Math.min(0, q[0]),
    maximum = Math.max(0.01, q[4]),
    position = (v) => 12 + (476 * (v - minimum)) / (maximum - minimum);
  $("change-chart").innerHTML =
    `<div class="plot-wrap">${svg(`<path d="M12 72H488" stroke="#D5D7DB"/><path d="M${position(q[0])} 72H${position(q[4])}" stroke="#7A7F88" stroke-width="2"/><rect x="${position(q[1])}" y="48" width="${Math.max(1, position(q[3]) - position(q[1]))}" height="48" fill="#E8DEE1" stroke="#754B56"/><path d="M${position(q[2])} 46v52" stroke="#754B56" stroke-width="3"/><circle cx="${position(change.mean_original_minus_withheld)}" cy="72" r="5" fill="#3F6865"/>`, "Score-change distribution: range, interquartile box, median line and mean dot", "0 0 500 145")}<div class="plot-footer"><span>${minimum.toFixed(3)} score change</span><span>${maximum.toFixed(3)} score change</span></div><p class="caption">Box: middle 50% · Line: median · Teal dot: mean</p></div>`;
  $("change-table").innerHTML = table(
    ["Summary", "Score change"],
    [
      ["Minimum", q[0].toFixed(6)],
      ["25th percentile", q[1].toFixed(6)],
      ["Median", q[2].toFixed(6)],
      ["75th percentile", q[3].toFixed(6)],
      ["Maximum", q[4].toFixed(6)],
      ["Mean", change.mean_original_minus_withheld.toFixed(6)],
    ],
    "Source-change distribution, 320 candidates",
  );
  const calibration = summary.secondary.calibration[state.view][state.method];
  if (!calibration.applicable) {
    $("calibration-chart").innerHTML =
      "<p>Negative word count is not a probability-scale score. Calibration is undefined for this comparator.</p>";
    $("calibration-table").innerHTML = "";
    return;
  }
  const points = calibration.bins
    .filter((bin) => bin.count > 0)
    .map(
      (bin) =>
        `<circle cx="${12 + 476 * bin.mean_score}" cy="${218 - 206 * bin.publisher_right_rate}" r="5.5" fill="#754B56" fill-opacity=".75" stroke="#FFFFFF" stroke-width="1.5"/>`,
    )
    .join("");
  $("calibration-chart").innerHTML =
    `<div class="plot-wrap"><p class="caption">Publisher-right rate: 0% bottom, 100% top</p>${svg(`${grid()}<path d="M12 218 488 12" stroke="#7A7F88" stroke-dasharray="4 5" fill="none"/>${points}`, "Descriptive nonempty score bins against publisher-right rate")}<div class="plot-footer"><span>Score 0</span><span>Score 1</span></div><p class="caption">Brier score ${calibration.brier.toFixed(4)} · ${state.view === "original" ? "source present" : "source withheld"}</p></div>`;
  $("calibration-table").innerHTML = table(
    ["Score bin", "Candidates", "Mean score", "Right rate"],
    calibration.bins.map((bin) => [
      `${bin.lower.toFixed(1)}–${bin.upper.toFixed(1)}${bin.includes_upper ? " inclusive" : ""}`,
      bin.count,
      bin.mean_score === null ? "Undefined" : bin.mean_score.toFixed(6),
      percent(bin.publisher_right_rate),
    ]),
    "Fixed descriptive score bins on the selected test view",
  );
}
function renderAll() {
  if (!summary) return;
  syncControls();
  renderSummary();
  renderHero();
  renderSecondary();
  if (pairs) {
    renderCases();
    renderRisk();
  }
}
function setMethod(method) {
  leaveReplay();
  state.method = method;
  state.revealed = false;
  restoreCutoff();
  renderAll();
  loadCases();
  announce(`${methods[method]} selected.`);
}
function stopReplay() {
  if (replayTimer) {
    clearInterval(replayTimer);
    replayTimer = null;
  }
  if (summary) renderHero();
}
function leaveReplay() {
  stopReplay();
  fixedReplayPair = null;
  state.stage = 0;
}
function stepReplay() {
  if (!summary) return;
  fixedReplayPair ||= currentPair();
  if (state.stage >= 7) {
    stopReplay();
    return;
  }
  state.stage++;
  state.view = state.stage >= 6 ? "withheld" : "original";
  renderAll();
  if (state.stage === 7) stopReplay();
}
function playReplay() {
  if (!summary || reduced.matches) return;
  if (state.stage >= 7) {
    state.stage = 0;
    fixedReplayPair = null;
  }
  if (state.stage === 0) {
    fixedReplayPair = currentPair();
    state.view = "original";
  }
  replayTimer = setInterval(stepReplay, 630);
  renderAll();
}
function resetReplay() {
  leaveReplay();
  state.stage = 0;
  state.view = "original";
  renderAll();
}
function downloadSetting() {
  const payload = {
    measurement_sha256: summary.measurement_sha256,
    view: state.view,
    method: state.method,
    pair_id: state.pairId,
    cutoff: state.threshold,
    cutoff_scope: state.exploratory
      ? "descriptive test replay"
      : "development selected",
    filters: { query: state.query, outcome: state.filter },
  };
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(payload, null, 2) + "\n"], {
      type: "application/json",
    }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "evidence-studio-setting.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function exerciseState() {
  return {
    source: $("exercise-evidence").checked,
    answer: document.querySelector("input[name=exercise-answer]:checked").value,
    pointer: $("exercise-pointer").checked,
  };
}
function renderExercise() {
  const config = exerciseState(),
    decision = exercise(config);
  $("exercise-source").style.opacity = "1";
  $("exercise-source").dataset.withheld = String(!config.source);
  $("exercise-source-state").textContent = config.source
    ? "Included in this check"
    : "Excluded from this check";
  $("exercise-mark").setAttribute(
    "d",
    decision.canRelease ? "m185 54 10 11 20-23" : "m188 43 24 24m0-24-24 24",
  );
  $("exercise-decision").textContent = decision.canRelease
    ? "Evidence check satisfied"
    : "Hold for evidence";
  $("exercise-reason").textContent = decision.reason;
  document.querySelector(".route-dot").style.transform = decision.canRelease
    ? "translateX(240px)"
    : "translateX(72px)";
  $("exercise-feedback").textContent = "";
}
function movePair(direction) {
  leaveReplay();
  const items = filtered(),
    index = items.findIndex((p) => p.id === state.pairId),
    next = items[index + direction];
  if (!next) return;
  state.pairId = next.id;
  state.revealed = false;
  renderCases();
  announce(`Pair ${next.number} selected.`);
}
function scaleState() {
  document.documentElement.classList.toggle(
    "large-type",
    Number(
      getComputedStyle(document.documentElement).getPropertyValue(
        "--font-scale",
      ),
    ) >= 1.6,
  );
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("button"),
    link = event.target.closest("a");
  if (link?.getAttribute("href") === "#workbench") loadCases();
  if (!button) return;
  if (button.id === "edit-btn") stopReplay();
  if (button.closest("#ui-content") && $("ui-content").isContentEditable)
    return;
  if (button.dataset.method && summary) {
    setMethod(button.dataset.method);
    return;
  }
  if (button.dataset.pair) {
    leaveReplay();
    state.pairId = button.dataset.pair;
    state.revealed = false;
    renderCases(state.pairId);
    return;
  }
  switch (button.id) {
    case "retry-summary":
      loadSummary();
      break;
    case "retry-cases":
      loadCases();
      break;
    case "play":
      playReplay();
      break;
    case "pause":
      stopReplay();
      break;
    case "step":
      stepReplay();
      break;
    case "reset-replay":
      resetReplay();
      break;
    case "previous-case":
      movePair(-1);
      break;
    case "next-case":
      movePair(1);
      break;
    case "load-more":
      state.limit += 20;
      renderCases();
      break;
    case "clear-filters":
      leaveReplay();
      state.query = "";
      state.filter = "all";
      state.limit = 20;
      $("case-search").value = "";
      $("case-filter").value = "all";
      renderCases();
      $("case-search").focus();
      break;
    case "reveal-labels":
      state.revealed = !state.revealed;
      renderCases();
      break;
    case "download-setting":
      downloadSetting();
      announce("Replay setting downloaded.");
      break;
    case "restore-cutoff":
      restoreCutoff();
      renderRisk();
      break;
    case "explore-cutoff":
      state.threshold = state.method === "short" ? -40 : 0;
      state.exploratory = true;
      renderRisk();
      break;
    case "exercise-release":
      $("exercise-feedback").textContent = exercise(exerciseState()).canRelease
        ? "Released in this fictional browser exercise."
        : "Release prevented: the evidence check is incomplete.";
      break;
    case "exercise-hold":
      $("exercise-feedback").textContent =
        "Held in this fictional browser exercise; no external action was taken.";
      break;
    case "exercise-reset":
      $("exercise-evidence").checked = true;
      $("exercise-pointer").checked = true;
      $("answer-copper").checked = true;
      renderExercise();
      break;
  }
});
document.addEventListener("change", (event) => {
  const target = event.target;
  if (target.name === "view" && summary) {
    leaveReplay();
    state.view = target.value;
    state.revealed = false;
    renderAll();
  }
  if (target.name === "method" && summary) {
    stopReplay();
    setMethod(target.value);
  }
  if (target.id === "case-filter") {
    leaveReplay();
    state.filter = target.value;
    state.limit = 20;
    renderCases();
  }
  if (target.id.startsWith("exercise-") || target.name === "exercise-answer")
    renderExercise();
});
document.addEventListener("input", (event) => {
  if (event.target.id === "case-search") {
    leaveReplay();
    state.query = event.target.value.trim();
    state.limit = 20;
    renderCases();
  }
  if (event.target.id === "cutoff") {
    state.threshold = Number(event.target.value);
    state.exploratory = true;
    renderRisk();
  }
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stopReplay();
});
document.addEventListener("ui-font-scale", scaleState);
document.addEventListener("ui-content-restored", () => {
  scaleState();
  renderAll();
  renderExercise();
});
document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "e")
    stopReplay();
});
reduced.addEventListener("change", () => {
  stopReplay();
});
scaleState();
renderExercise();
loadSummary();
