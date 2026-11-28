import math
import re
from decimal import Decimal, ROUND_HALF_EVEN
from itertools import groupby

import numpy as np

CONTROLS = (
    "l_cs",
    "l_cn",
    "C",
    "S",
    "N",
    "CS",
    "CN",
    "copy",
    "short",
    "minicheck",
    "E",
    "CE",
)
METHODS = (*CONTROLS, "l_ce")
QUANTUM = Decimal("0.000001")


def quantize(value):
    if not math.isfinite(value):
        raise ValueError("Nonfinite method score")
    return float(Decimal(str(float(value))).quantize(QUANTUM, rounding=ROUND_HALF_EVEN))


def sigmoid(values):
    values = np.asarray(values, dtype=np.float64)
    out = np.empty_like(values)
    positive = values >= 0
    out[positive] = 1 / (1 + np.exp(-values[positive]))
    exponential = np.exp(values[~positive])
    out[~positive] = exponential / (1 + exponential)
    return out


def words(text):
    return set(re.findall(r"\w+", text.casefold()))


def overlap(answer, document):
    tokens = words(answer)
    return len(tokens & words(document)) / len(tokens) if tokens else 0.0


def logit(value):
    value = min(1 - 1e-6, max(1e-6, value))
    return math.log(value) - math.log1p(-value)


def features(row, signal):
    return [
        logit(row["C"]),
        logit(row[signal]),
        math.log1p(row["answer_words"]),
        row["document_overlap"],
        row["question_overlap"],
        math.log1p(row["document_words"]),
    ]


def loss_gradient_hessian(design, labels, beta):
    logits = design @ beta
    probabilities = sigmoid(logits)
    penalty = beta.copy()
    penalty[0] = 0
    objective = float(
        np.sum(np.logaddexp(0, logits) - labels * logits) + 0.5 * (penalty @ penalty)
    )
    gradient = design.T @ (probabilities - labels) + penalty
    hessian = design.T @ ((probabilities * (1 - probabilities))[:, None] * design)
    hessian += np.diag([0.0] + [1.0] * (design.shape[1] - 1))
    return objective, gradient, hessian


def fit_calibrator(raw_features, labels):
    raw = np.asarray(raw_features, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.float64)
    if raw.ndim != 2 or raw.shape[1] != 6 or len(raw) != len(labels):
        raise ValueError("Calibration dimensions disagree")
    if not np.isfinite(raw).all() or set(labels) != {0, 1}:
        raise ValueError("Calibration requires finite features and both labels")
    means = raw.mean(axis=0)
    scales = raw.std(axis=0)
    constant = np.all(raw == raw[0], axis=0)
    means[constant] = raw[0, constant]
    scales[constant | (scales == 0)] = 1
    design = np.column_stack([np.ones(len(raw)), (raw - means) / scales])
    beta = np.zeros(7, dtype=np.float64)
    failure = None
    iteration = 0
    for iteration in range(201):
        objective, gradient, hessian = loss_gradient_hessian(design, labels, beta)
        if not (
            math.isfinite(objective)
            and np.isfinite(gradient).all()
            and np.isfinite(hessian).all()
        ):
            failure = "nonfinite objective, gradient or Hessian"
            break
        if np.max(np.abs(gradient)) <= 1e-8:
            break
        if iteration == 200:
            failure = "iteration limit"
            break
        try:
            direction = -np.linalg.solve(hessian, gradient)
        except np.linalg.LinAlgError:
            failure = "failed Newton solve"
            break
        slope = float(gradient @ direction)
        if not np.isfinite(direction).all() or slope >= 0:
            failure = "invalid Newton direction"
            break
        step = 1.0
        while step >= 2**-30:
            trial = beta + step * direction
            trial_loss, _, _ = loss_gradient_hessian(design, labels, trial)
            if (
                math.isfinite(trial_loss)
                and trial_loss <= objective + 1e-4 * step * slope
            ):
                beta = trial
                break
            step *= 0.5
        else:
            failure = "line search limit"
            break
    gradient_inf = float(np.max(np.abs(gradient)))
    return {
        "means": means.tolist(),
        "scales": scales.tolist(),
        "coefficients": beta.tolist(),
        "iterations": iteration,
        "objective": objective,
        "gradient_inf": gradient_inf,
        "converged": failure is None and gradient_inf <= 1e-8,
        "failure": failure,
        "training_rows": len(labels),
    }


def calibrated_score(fit, raw_features):
    if not fit["converged"]:
        raise ValueError("A declared calibrator did not converge")
    row = (np.asarray(raw_features) - fit["means"]) / fit["scales"]
    beta = fit["coefficients"]
    return float(sigmoid(np.array([beta[0] + row @ beta[1:]]))[0])


def scores_for(row, fits):
    c, s, e, n = (row[key] for key in ("C", "S", "E", "N"))
    scores = {
        "C": c,
        "S": s,
        "E": e,
        "N": n,
        "CS": 0.5 * (c + s),
        "CN": 0.5 * (c + n),
        "CE": 0.5 * (c + e),
        "copy": row["document_overlap"],
        "short": -row["answer_words"],
        "minicheck": row["M"],
    }
    for name, signal in (("l_cs", "S"), ("l_ce", "E"), ("l_cn", "N")):
        scores[name] = calibrated_score(fits[name], features(row, signal))
    assert set(scores) == set(METHODS)
    return {name: quantize(value) for name, value in scores.items()}


def pair_ranking(groups, candidate_scores, method):
    values = []
    for group in groups:
        by_label = {row["gold"]: row["id"] for row in group["candidates"]}
        positive = candidate_scores[by_label[1]][method]
        negative = candidate_scores[by_label[0]][method]
        values.append(
            1.0 if positive > negative else 0.5 if positive == negative else 0.0
        )
    return values


def rank_metrics(scores, labels):
    positive = [
        score for score, label in zip(scores, labels, strict=True) if label == 1
    ]
    negative = [
        score for score, label in zip(scores, labels, strict=True) if label == 0
    ]
    if not positive or not negative:
        return {"auroc": None, "average_precision": None}
    auc = sum(
        1 if p > n else 0.5 if p == n else 0 for p in positive for n in negative
    ) / (len(positive) * len(negative))
    ordered = sorted(zip(scores, labels, strict=True), key=lambda row: -row[0])
    seen, correct, ap = 0, 0, 0.0
    for _, rows in groupby(ordered, key=lambda row: row[0]):
        rows = list(rows)
        new_positive = sum(label for _, label in rows)
        seen += len(rows)
        correct += new_positive
        ap += (new_positive / len(positive)) * (correct / seen)
    return {"auroc": auc, "average_precision": ap}


def select_threshold(scores, labels):
    choices = []
    for threshold in sorted(set(scores)):
        accepted = [
            label
            for score, label in zip(scores, labels, strict=True)
            if score >= threshold
        ]
        if len(accepted) >= 30 and 5 * (len(accepted) - sum(accepted)) <= len(accepted):
            choices.append((len(accepted), threshold))
    if not choices:
        return {"kind": "abstain_all", "threshold": None, "development_accepted": 0}
    count, threshold = min(choices, key=lambda row: (-row[0], row[1]))
    return {
        "kind": "score_at_least",
        "threshold": threshold,
        "development_accepted": count,
    }


def threshold_metrics(scores, labels, setting):
    accepted = (
        [False] * len(scores)
        if setting["kind"] == "abstain_all"
        else [score >= setting["threshold"] for score in scores]
    )
    count = sum(accepted)
    wrong = sum(
        take and label == 0 for take, label in zip(accepted, labels, strict=True)
    )
    positive = sum(labels)
    refused_positive = sum(
        not take and label == 1 for take, label in zip(accepted, labels, strict=True)
    )
    return {
        "accepted": count,
        "total": len(scores),
        "wrong_accepted": wrong,
        "selective_error": wrong / count if count else None,
        "right_candidate_false_refusals": refused_positive,
        "right_candidate_total": positive,
        "right_candidate_false_refusal_rate": (
            refused_positive / positive if positive else None
        ),
    }
