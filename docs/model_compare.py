#!/usr/bin/env python3
"""선정 모델(스태킹 + B7)과 고정 비교 후보의 차이가 우연 범위인지 행 단위 점수로 다시 잰다.

학습 코드(src/train.py, src/modeling.py)의 함수를 그대로 불러 개발 폴드 3개와 테스트 구간의
행 단위 점수를 다시 만든다. 학습 코드는 고치지 않는다. 계산하는 것은 다음과 같다.

- 대조: 다시 만든 지표가 기록(evidence/development.json, evidence/test_results.json)과 같은지,
  다시 만든 선정 모델의 점수·판정이 제출 모델(models/best_model.joblib)과 같은지
- 개발 구간: 선정 기준(폴드 3개 평균 Macro F1)의 차이를 사용자 단위로 다시 뽑은 95% 구간
- 테스트 구간: AP, Macro F1, 점수 상위 10% 실제 스킵률의 차이를 사용자 단위로 다시 뽑은 95% 구간과
  두 모델의 판정이 엇갈린 행으로 낸 McNemar 검정

테스트 구간은 이미 열린 구간이다. 이 계산은 테스트 전에 고정한 선택을 해석하는 데만 쓰고,
모델을 다시 고르는 데 쓰지 않는다. 필요한 패키지는 src/requirements.txt 그대로다(Python 3.12).

    python src/preprocess.py --data data/raw/KuaiRand-1K/data --output data/processed/features
    python docs/model_compare.py --features data/processed/features     # 약 5분
"""
import os

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_name] = "4"      # src/train.py와 같은 값

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

import numpy as np
import pyarrow as pa
import sklearn
from joblib import Parallel, delayed
from scipy.stats import binomtest, chi2

from best_model import load_model, predict_table
from modeling import (CV_GROUPS, FOLDS, METHODS, SEARCH_GROUPS, SEED, SMOOTH_COLUMNS, fit_bank,
                      fit_stacker, score_vector, tune_threshold)
from preprocess import DAY_MS, TEST_START, ZONE_MS
from train import REFERENCE_TEST_ROWS, make_windows, metrics, table, vector

EVIDENCE = HERE / "evidence"
OUT = HERE / "model_compare.json"
DRAWS = 2000                      # 재표본 횟수(docs/extra_analysis.py와 같다)
SELECTED = ("Stack", "B7")
TEST_SPEC = ("2022-05-05", "2022-05-06", "2022-05-09")
KEYS = ("macro_f1", "ap", "threshold", "top_decile_precision")
TOLERANCE = 1e-9                  # 기록과 같다고 보는 차이. 다시 돌릴 때마다 1e-13쯤의 계산 잡음이 생긴다


def label(recipe):
    return f"{recipe[0]}+{recipe[1]}"


def interval(values):
    low, high = np.percentile(values, [2.5, 97.5])
    return [float(low), float(high)]


def clean(value):
    """저장할 때 실수를 유효숫자 10자리로 맞춘다. 실행마다 끝자리가 달라지는 계산 잡음을 지운다."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, float):
        return float(f"{value:.10g}")
    return value


# ---------------------------------------------------------------- 점수 다시 만들기

def window_scores(views, ys, recipes):
    """한 구간에서 후보별 평가 점수, 임계값, 지표를 낸다. src/train.py의 assess와 같은 순서다."""
    out = {}
    for group in CV_GROUPS:
        methods = [m for m in METHODS if (m, group) in recipes]
        if not methods:
            continue
        needed = {base for m in methods for base in METHODS[m]}
        _, _, scores, _ = fit_bank(CV_GROUPS[group], views, ys[0], needed)
        for method in methods:
            stacker = fit_stacker({n: v[0] for n, v in scores.items()}, ys[1]) if method == "Stack" else None
            cal = score_vector(method, {n: v[1] for n, v in scores.items()}, stacker)
            ev = score_vector(method, {n: v[2] for n, v in scores.items()}, stacker)
            threshold, _ = tune_threshold(ys[2], cal)
            out[method, group] = {"score": ev, "threshold": threshold,
                                  "record": metrics(ys[3], ev, threshold)}
        print(f"  {group}: {', '.join(methods)}", flush=True)
    return out


def same_as_record(mine, recorded):
    """지표 네 개의 차이(절댓값)와 혼동행렬이 같은지 돌려준다."""
    gaps = {k: abs(mine[k] - recorded[k]) for k in KEYS}
    return gaps, mine["confusion_tn_fp_fn_tp"] == recorded["confusion_tn_fp_fn_tp"]


# ---------------------------------------------------------------- 사용자 단위 재표본

def user_confusion(y, decision, user_index, n_users):
    """사용자별 TN, FP, FN, TP 건수(사용자 수 x 4)."""
    cell = y.astype(np.int64) * 2 + decision.astype(np.int64)
    return np.bincount(user_index * 4 + cell, minlength=n_users * 4).reshape(n_users, 4)


def macro_f1(conf):
    """마지막 축이 TN, FP, FN, TP인 배열의 Macro F1."""
    tn, fp, fn, tp = (conf[..., i].astype(np.float64) for i in range(4))
    pos = np.divide(2 * tp, 2 * tp + fp + fn, out=np.zeros_like(tp), where=(2 * tp + fp + fn) > 0)
    neg = np.divide(2 * tn, 2 * tn + fp + fn, out=np.zeros_like(tn), where=(2 * tn + fp + fn) > 0)
    return (pos + neg) / 2


def ranking_draws(score, y, user_index, counts):
    """사용자 가중치 표(재표본 수 x 사용자 수)마다 AP와 상위 10% 실제 스킵률을 낸다.

    점수가 같은 행은 한 덩어리로 본다. 상위 10%의 경계가 덩어리 안에 걸리면 그 덩어리의
    스킵률로 나눠 넣는다(같은 점수 안에서 무작위로 고른 것의 기댓값).
    """
    order = np.argsort(-score, kind="stable")
    s, target, users = score[order], y[order].astype(np.int64), user_index[order]
    ends = np.r_[np.flatnonzero(s[:-1] != s[1:]), len(s) - 1]
    ap, top = np.empty(len(counts)), np.empty(len(counts))
    for i, row in enumerate(counts):
        w = row[users]
        cw = np.cumsum(w)[ends]
        ctp = np.cumsum(w * target)[ends]
        precision = np.divide(ctp, cw, out=np.zeros(len(cw)), where=cw > 0)
        ap[i] = float(np.sum(np.diff(ctp, prepend=0) * precision) / ctp[-1])
        k = int(cw[-1]) // 10
        g = int(np.searchsorted(cw, k))
        before_w, before_tp = (int(cw[g - 1]), int(ctp[g - 1])) if g else (0, 0)
        rate = (int(ctp[g]) - before_tp) / (int(cw[g]) - before_w)
        top[i] = (before_tp + (k - before_w) * rate) / k
    return ap, top


def difference(name, selected, other, draws):
    """선정 모델 값에서 비교 대상 값을 뺀 차이의 요약."""
    diff = selected - other
    return {"metric": name, "interval95": interval(diff),
            "share_selected_not_higher": float(np.mean(diff <= 0)), "draws": draws}


def mcnemar(y, selected, other, user_index, counts):
    """판정이 엇갈린 행으로 낸 McNemar 검정과, 사용자 단위로 다시 뽑은 정확도 차이 구간."""
    good_s, good_o = selected == y, other == y
    only_s = int(np.count_nonzero(good_s & ~good_o))
    only_o = int(np.count_nonzero(~good_s & good_o))
    n = only_s + only_o
    statistic = (abs(only_s - only_o) - 1) ** 2 / n if n else 0.0
    per_user = np.bincount(user_index, weights=(good_s.astype(np.int64) - good_o.astype(np.int64)),
                           minlength=counts.shape[1])
    rows = np.bincount(user_index, minlength=counts.shape[1])
    boot = (counts @ per_user) / (counts @ rows)
    return {"selected_only_correct": only_s, "other_only_correct": only_o,
            "decisions_differ": int(np.count_nonzero(selected != other)),
            "chi2_continuity": float(statistic),
            "p_chi2": float(chi2.sf(statistic, 1)) if n else 1.0,
            "p_exact_two_sided": float(binomtest(only_s, n, 0.5).pvalue) if n else 1.0,
            "accuracy_difference": (only_s - only_o) / len(y),
            "accuracy_difference_interval95_user_bootstrap": interval(boot)}


# ---------------------------------------------------------------- 실행

def run(features, model_path, jobs):
    lock = json.loads((EVIDENCE / "selection_before_test.json").read_text())
    recorded_dev = json.loads((EVIDENCE / "development.json").read_text())["records"]
    recorded_test = json.loads((EVIDENCE / "test_results.json").read_text())
    initial = json.loads((EVIDENCE / "initial_validation.json").read_text())
    recipes = [tuple(r) for r in lock["fixed_comparators"]]
    assert SELECTED == (lock["selected"]["method"], lock["selected"]["group"]) and SELECTED in recipes
    others = [r for r in recipes if r != SELECTED]

    train, val = [table(features, name) for name in ("train", "validation")]
    dev = pa.concat_tables((train, val)).combine_chunks()
    del train, val
    times, ready, labels = [vector(dev, name) for name in ("time_ms", "label_ready_ms", "early_skip")]
    assert times.max() < TEST_START
    tab = vector(dev, "tab")
    days = (times + ZONE_MS) // DAY_MS
    strata = ((days - days.min()) * 32 + tab) * 2 + labels      # src/train.py의 run과 같다
    dev_users = vector(dev, "user_id")
    test = table(features, "test")
    assert len(test) == REFERENCE_TEST_ROWS

    check = {"development": [], "test": []}
    folds = []
    for number, spec in enumerate(FOLDS, 1):
        print(f"개발 폴드 {number}", flush=True)
        views, ys, info = make_windows(dev, times, ready, labels, strata, spec, number)
        eval_start, end = info_bounds(spec)
        users = dev_users[np.flatnonzero((times >= eval_start) & (times < end))]
        assert len(users) == len(ys[3])
        result = window_scores(views, ys, recipes)
        for recipe, value in result.items():
            old = next(r for r in recorded_dev if r["fold"] == number and (r["method"], r["group"]) == recipe)
            gaps, same = same_as_record(value["record"], old)
            check["development"].append({"fold": number, "recipe": label(recipe),
                                         "max_metric_gap": max(gaps.values()), "confusion_identical": same})
        folds.append({"y": ys[3], "users": users, "result": result, "rows": len(users)})

    print("테스트 구간", flush=True)
    views, ys, info = make_windows(dev, times, ready, labels, strata, TEST_SPEC, 4, test)
    y_test, test_users = ys[3], vector(test, "user_id")
    result = window_scores(views, ys, recipes)
    for recipe, value in result.items():
        old = next(r for r in recorded_test["results"] if (r["method"], r["group"]) == recipe)
        gaps, same = same_as_record(value["record"], old)
        check["test"].append({"recipe": label(recipe), "max_metric_gap": max(gaps.values()),
                              "confusion_identical": same})

    # 제출 모델과 다시 만든 선정 모델을 맞대 본다(앱과 같이 평활 전 입력을 준다)
    artifact = load_model(model_path)
    plain = views[3].select([c for c in views[3].column_names if c not in SMOOTH_COLUMNS])
    shipped = predict_table(artifact, plain)
    mine = result[SELECTED]
    submitted = {
        "rows": len(shipped),
        "scores_within_tolerance": bool(np.max(np.abs(shipped - mine["score"])) < TOLERANCE),
        "threshold_artifact": artifact["threshold"], "threshold_refit": mine["threshold"],
        "decisions_differ": int(np.count_nonzero((shipped >= artifact["threshold"])
                                                 != (mine["score"] >= mine["threshold"]))),
        "artifact_sklearn": artifact["sklearn"], "runtime_sklearn": sklearn.__version__,
    }

    # ---- 테스트 구간: 사용자 단위 재표본
    rng = np.random.default_rng(SEED)
    uniq, index = np.unique(test_users, return_inverse=True)
    counts = rng.multinomial(len(uniq), np.full(len(uniq), 1 / len(uniq)), size=DRAWS)
    print(f"테스트 재표본 {DRAWS}회(사용자 {len(uniq)}명)", flush=True)
    ranked = Parallel(n_jobs=jobs)(
        delayed(ranking_draws)(result[r]["score"], y_test, index, counts) for r in recipes)
    draws, decisions, exact = {}, {}, {}
    ones = np.ones((1, len(uniq)), dtype=np.int64)
    for recipe, (ap, top) in zip(recipes, ranked):
        decisions[recipe] = result[recipe]["score"] >= result[recipe]["threshold"]
        conf = user_confusion(y_test, decisions[recipe], index, len(uniq))
        draws[recipe] = {"macro_f1": macro_f1(counts @ conf), "ap": ap, "top_decile_precision": top}
        ap_all, top_all = ranking_draws(result[recipe]["score"], y_test, index, ones)
        exact[recipe] = {"macro_f1": float(macro_f1(conf.sum(axis=0))), "ap": float(ap_all[0]),
                         "top_decile_precision": float(top_all[0])}
    test_models = []
    for recipe in recipes:
        rec = result[recipe]["record"]
        test_models.append({
            "recipe": label(recipe), "threshold": result[recipe]["threshold"],
            **{k: rec[k] for k in ("macro_f1", "ap", "top_decile_precision")},
            "interval95": {k: interval(v) for k, v in draws[recipe].items()},
            # 가중치를 모두 1로 둔 재표본 함수의 값이 기록 값과 같은지(동점 처리 방식만 다르다)
            "unweighted_matches_record": all(abs(exact[recipe][k] - rec[k]) < TOLERANCE
                                             for k in exact[recipe]),
        })
    test_differences = []
    for other in others:
        row = {"selected": label(SELECTED), "other": label(other)}
        for key in ("ap", "macro_f1", "top_decile_precision"):
            row[key] = {"difference": result[SELECTED]["record"][key] - result[other]["record"][key],
                        **difference(key, draws[SELECTED][key], draws[other][key], DRAWS)}
            row[key].pop("metric")
        row["mcnemar"] = mcnemar(y_test, decisions[SELECTED], decisions[other], index, counts)
        test_differences.append(row)

    # ---- 개발 구간: 선정 기준(폴드 3개 평균 Macro F1)을 사용자 단위로 다시 뽑는다
    dev_uniq = np.unique(np.concatenate([f["users"] for f in folds]))
    dev_counts = np.random.default_rng(SEED + 1).multinomial(
        len(dev_uniq), np.full(len(dev_uniq), 1 / len(dev_uniq)), size=DRAWS)
    dev_draws, dev_point, dev_fold, dev_fold_draws = {}, {}, {}, {}
    for recipe in recipes:
        per_fold_draws, per_fold_point = [], []
        for f in folds:
            idx = np.searchsorted(dev_uniq, f["users"])
            value = f["result"][recipe]
            conf = user_confusion(f["y"], value["score"] >= value["threshold"], idx, len(dev_uniq))
            per_fold_draws.append(macro_f1(dev_counts @ conf))
            per_fold_point.append(value["record"]["macro_f1"])
        dev_draws[recipe] = np.mean(per_fold_draws, axis=0)
        dev_point[recipe] = float(np.mean(per_fold_point))
        dev_fold[recipe] = per_fold_point
        dev_fold_draws[recipe] = per_fold_draws
    development = {
        "criterion": lock["criterion"], "users": len(dev_uniq), "draws": DRAWS,
        "evaluation_rows_by_fold": [f["rows"] for f in folds],
        "models": [{"recipe": label(r), "mean_macro_f1": dev_point[r], "macro_f1_by_fold": dev_fold[r],
                    "interval95": interval(dev_draws[r])} for r in recipes],
        "differences": [{
            "selected": label(SELECTED), "other": label(o),
            "difference": dev_point[SELECTED] - dev_point[o],
            "difference_by_fold": [a - b for a, b in zip(dev_fold[SELECTED], dev_fold[o])],
            "interval95": interval(dev_draws[SELECTED] - dev_draws[o]),
            "interval95_by_fold": [interval(a - b) for a, b in
                                   zip(dev_fold_draws[SELECTED], dev_fold_draws[o])],
            "share_selected_not_higher": float(np.mean(dev_draws[SELECTED] - dev_draws[o] <= 0)),
        } for o in others],
    }

    out = {
        "note": "테스트 구간은 이미 열린 구간이다. 테스트 전에 고정한 선택을 해석하는 데만 쓴다.",
        "method": {
            "resampling": "사용자를 복원 추출한다(같은 사용자의 행은 함께 움직인다). 백분위수 95% 구간.",
            "fixed": "모델과 임계값은 고정한다. 학습 표본·난수·임계값을 다시 정할 때의 변동은 담지 않는다.",
            "seed": SEED, "draws": DRAWS,
            "multiplicity": "비교 대상 8개의 구간과 p는 여러 번 비교한 것을 보정하지 않은 값이다.",
            "mcnemar": "행이 서로 독립이라고 가정한다. 같은 사용자의 행이 묶여 있어 p는 실제보다 작게 나온다. "
                       "Macro F1이 아니라 정확도의 차이를 본다.",
        },
        "selection_path": selection_path(initial, recorded_dev, lock, recorded_test),
        "check_against_record": {
            "development_records": len(check["development"]),
            "tolerance": TOLERANCE,
            "development_metrics_within_tolerance": all(r["max_metric_gap"] < TOLERANCE
                                                        for r in check["development"]),
            "development_confusion_identical": all(r["confusion_identical"] for r in check["development"]),
            "test_records": len(check["test"]),
            "test_metrics_within_tolerance": all(r["max_metric_gap"] < TOLERANCE for r in check["test"]),
            "test_confusion_identical": all(r["confusion_identical"] for r in check["test"]),
            "submitted_model": submitted,
        },
        "development": development,
        "test": {"rows": len(y_test), "positives": int(y_test.sum()), "users": len(uniq),
                 "models": test_models, "differences": test_differences},
        "versions": {"python": sys.version.split()[0], "sklearn": sklearn.__version__,
                     "numpy": np.__version__, "pyarrow": pa.__version__},
    }
    out = clean(out)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"저장: {OUT.name}", flush=True)
    return out


def info_bounds(spec):
    from modeling import timestamp
    return timestamp(spec[1]), timestamp(spec[2])


def selection_path(initial, recorded_dev, lock, recorded_test):
    """기록 JSON만 읽어 초기 검증 → 개발 폴드 비교 → 고정 → 테스트의 경로를 한 곳에 모은다."""
    groups = {}
    for r in recorded_dev:
        groups.setdefault((r["method"], r["group"]), []).append(r)
    means = [{"recipe": label(k), "macro_f1": float(np.mean([x["macro_f1"] for x in v])),
              "ap": float(np.mean([x["ap"] for x in v])),
              "macro_f1_by_fold": [x["macro_f1"] for x in sorted(v, key=lambda x: x["fold"])]}
             for k, v in groups.items() if k[1] in SEARCH_GROUPS]
    means.sort(key=lambda r: (r["macro_f1"], r["ap"]), reverse=True)
    for rank, row in enumerate(means, 1):
        row["rank"] = rank
    wanted = {label(tuple(r)) for r in lock["fixed_comparators"]} | {m["recipe"] for m in means[:5]}
    return {
        "initial_validation": {
            "train_sample": initial["train"], "validation_rows": initial["validation"],
            "metric": "AP", "constant_ap": initial["baseline_ap"],
            "records": [{"model": r["model"], "group": r["group"], "ap": r["ap"]} for r in initial["records"]],
            "test_opened": initial["test_opened"],
        },
        "development": {
            "candidates": len(means), "folds": len(FOLDS), "criterion": lock["criterion"],
            "first_minus_second_macro_f1": means[0]["macro_f1"] - means[1]["macro_f1"],
            "first_minus_last_macro_f1": means[0]["macro_f1"] - means[-1]["macro_f1"],
            "ranking": [m for m in means if m["recipe"] in wanted],
        },
        "locked_before_test": {"selected": label((lock["selected"]["method"], lock["selected"]["group"])),
                               "test_opened": lock["test_opened"]},
        "test_record": [{"recipe": label((r["method"], r["group"])),
                         **{k: r[k] for k in ("macro_f1", "ap", "top_decile_precision")}}
                        for r in recorded_test["results"]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--features", required=True, type=Path, help="src/preprocess.py가 만든 피처 표 폴더")
    parser.add_argument("--model", type=Path, default=HERE.parent / "models" / "best_model.joblib")
    parser.add_argument("--jobs", type=int, default=4, help="재표본을 나눠 돌릴 프로세스 수")
    args = parser.parse_args()
    out = run(args.features, args.model, args.jobs)
    c = out["check_against_record"]
    ok = (c["development_confusion_identical"] and c["test_confusion_identical"]
          and c["development_metrics_within_tolerance"] and c["test_metrics_within_tolerance"]
          and c["submitted_model"]["scores_within_tolerance"]
          and c["submitted_model"]["decisions_differ"] == 0
          and all(m["unweighted_matches_record"] for m in out["test"]["models"]))
    print("기록 대조:", "같다" if ok else "다르다", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
