#!/usr/bin/env python3
"""고정한 학습 설정을 개발 폴드에서 점검한다: 과적합(학습 표본 대 평가 구간)과 설정 주변의 민감도.

제출 모델의 설정은 탐색 없이 고정한 값이다(src/modeling.py). 이 스크립트는 그 값을 바꾸지 않고,
(1) 같은 모델의 학습 표본 점수와 그 뒤 기간의 평가 점수를 나란히 재고,
(2) HistGradientBoosting의 학습률·리프 수, (3) MLP의 반복 상한을 고정 값 주변에서 바꿔 본다.
학습·분할·임계값 코드는 src/train.py와 src/modeling.py의 함수를 그대로 부른다(학습 코드는 고치지 않는다).
개발 구간(5/6 이전)만 쓴다. 테스트 파일(test.parquet)은 읽지 않는다. 제출 모델과 선택은 그대로다.

입력: src/preprocess.py가 만든 피처 표 폴더(train.parquet, validation.parquet).
출력: docs/tuning_check.json. 고정 값으로 잰 칸은 docs/evidence/development.json의 기록과 대조해
check_against_record에 남긴다. 환경은 src/requirements.txt 그대로다. 실행 시간은 맥(Apple Silicon)에서 약 7분.

    python -B docs/tuning_check.py --features work/features
"""
import argparse
import json
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

import train as T  # noqa: E402  (스레드 수 환경 변수를 numpy보다 먼저 잡도록 맨 앞에서 불러온다)

import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402
from sklearn.metrics import average_precision_score  # noqa: E402
from sklearn.neural_network import MLPClassifier  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

from modeling import (  # noqa: E402
    CV_GROUPS, FOLDS, METHODS, SEED, arrays, evaluate, fit_bank, fit_stacker,
    modeling_pipeline, score_vector, tune_threshold,
)

OUT_JSON = HERE / "tuning_check.json"
RECORD = HERE / "evidence" / "development.json"
GROUP = "B7"                      # 선정 모델의 피처 단계
HGB_RATES = (0.06, 0.12, 0.24)    # 고정 값 0.12
HGB_LEAVES = (15, 31, 63)         # 고정 값 31
MLP_GROUP = "B5"                  # 개발에서 MLP 방식이 고른 피처 단계
MLP_ITERS = (3, 6, 12, 18, 36, 72)  # 고정 값 18
TOL = 1e-9


def sig(value):
    """실행마다 끝자리가 달라질 수 있어 유효숫자 10자리로 적는다."""
    return float(f"{float(value):.10g}")


def windows(features):
    train, val = [T.table(features, name) for name in ("train", "validation")]
    dev = pa.concat_tables((train, val)).combine_chunks()
    times, ready, labels = [T.vector(dev, name) for name in ("time_ms", "label_ready_ms", "early_skip")]
    assert times.max() < T.TEST_START
    tab = T.vector(dev, "tab")
    days = (times + T.ZONE_MS) // T.DAY_MS
    strata = ((days - days.min()) * 32 + tab) * 2 + labels      # src/train.py run()과 같은 식
    return [T.make_windows(dev, times, ready, labels, strata, spec, i) for i, spec in enumerate(FOLDS, 1)]


def overfit(wins):
    """학습 표본(모델이 본 행)과 평가 구간(그 뒤 기간)의 점수. 임계값은 조정일 오후에서 정한 값을 둘 다에 쓴다."""
    cols = CV_GROUPS[GROUP]
    needed = {base for bases in METHODS.values() for base in bases}
    out = []
    for views, ys, info in wins:
        frames = [views[0], views[1], views[2], views[3], views[0]]   # 학습, 오전, 오후, 평가, 학습(점수용)
        _, _, scores, _ = fit_bank(cols, frames, ys[0], needed)
        for method in METHODS:
            stacker = fit_stacker({n: v[0] for n, v in scores.items()}, ys[1]) if method == "Stack" else None
            cal, ev, tr = [score_vector(method, {n: v[i] for n, v in scores.items()}, stacker) for i in (1, 2, 3)]
            threshold, _ = tune_threshold(ys[2], cal)
            e_tr, e_ev = evaluate(ys[0], tr, threshold), evaluate(ys[3], ev, threshold)
            out.append({"fold": info["fold"], "method": method, "group": GROUP,
                        "train_rows": int(len(ys[0])), "eval_rows": int(len(ys[3])),
                        "train_ap": sig(e_tr["ap"]), "eval_ap": sig(e_ev["ap"]),
                        "train_macro_f1": sig(e_tr["macro_f1"]), "eval_macro_f1": sig(e_ev["macro_f1"])})
        print(f"과적합 점검: 폴드 {info['fold']} 끝", flush=True)
    return out


def hgb_grid(wins):
    cols = CV_GROUPS[GROUP]
    out = []
    for rate in HGB_RATES:
        for leaves in HGB_LEAVES:
            for views, ys, info in wins:
                model = modeling_pipeline("HistGradientBoosting", cols)
                model.set_params(classifier__learning_rate=rate, classifier__max_leaf_nodes=leaves)
                model.fit(arrays(views[0], cols), ys[0])
                tr, cal, ev = [model.predict_proba(arrays(views[i], cols))[:, 1] for i in (0, 2, 3)]
                threshold, _ = tune_threshold(ys[2], cal)
                out.append({"fold": info["fold"], "learning_rate": rate, "max_leaf_nodes": leaves,
                            "fixed_setting": rate == 0.12 and leaves == 31,
                            "train_ap": sig(average_precision_score(ys[0], tr)),
                            "eval_ap": sig(average_precision_score(ys[3], ev)),
                            "eval_macro_f1": sig(evaluate(ys[3], ev, threshold)["macro_f1"])})
            print(f"HGB 민감도: 학습률 {rate}, 리프 {leaves} 끝", flush=True)
    return out


def mlp_iterations(wins):
    """MLP 한 개(src/modeling.py의 MLP_1과 같은 설정·시드)에서 반복 상한만 바꾼다."""
    cols = CV_GROUPS[MLP_GROUP]
    out = []
    for views, ys, info in wins:
        encoder = modeling_pipeline("LogisticRegression", cols).named_steps["features"]
        x_tr = encoder.fit_transform(arrays(views[0], cols)).astype(np.float32)
        x_cal, x_ev = [encoder.transform(arrays(views[i], cols)).astype(np.float32) for i in (2, 3)]
        for iters in MLP_ITERS:
            model = MLPClassifier(hidden_layer_sizes=(96, 48, 24), activation="relu", solver="adam", alpha=.0003,
                                  batch_size=1024, learning_rate_init=.001, early_stopping=False,
                                  random_state=SEED, max_iter=iters)
            with threadpool_limits(limits=1, user_api="blas"), warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model.fit(x_tr, ys[0])
                tr, cal, ev = [model.predict_proba(x)[:, 1] for x in (x_tr, x_cal, x_ev)]
            threshold, _ = tune_threshold(ys[2], cal)
            out.append({"fold": info["fold"], "max_iter": iters, "fixed_setting": iters == 18,
                        "last_train_loss": sig(model.loss_curve_[-1]),
                        "train_ap": sig(average_precision_score(ys[0], tr)),
                        "eval_ap": sig(average_precision_score(ys[3], ev)),
                        "eval_macro_f1": sig(evaluate(ys[3], ev, threshold)["macro_f1"])})
        print(f"MLP 반복 상한: 폴드 {info['fold']} 끝", flush=True)
    return out


def mean_by(rows, keys, fields):
    groups = {}
    for row in rows:
        groups.setdefault(tuple(row[k] for k in keys), []).append(row)
    return [{**dict(zip(keys, key)), "folds": len(items),
             **{f"mean_{f}": sig(np.mean([r[f] for r in items])) for f in fields}}
            for key, items in groups.items()]


def check(out):
    """고정 값으로 잰 평가 점수가 development.json의 기록과 같은지 본다(허용 오차 1e-9)."""
    record = {(r["fold"], r["method"], r["group"]): r for r in json.loads(RECORD.read_text())["records"]}
    rows = []
    for r in out["overfit"]:
        ref = record[(r["fold"], r["method"], r["group"])]
        rows.append((f"과적합 점검 평가 점수: 폴드 {r['fold']} {r['method']} + {r['group']}",
                     abs(r["eval_ap"] - ref["ap"]) < TOL and abs(r["eval_macro_f1"] - ref["macro_f1"]) < TOL))
    for r in out["hgb_grid"]:
        if r["fixed_setting"]:
            ref = record[(r["fold"], "HGB", GROUP)]
            rows.append((f"HGB 고정 값: 폴드 {r['fold']}",
                         abs(r["eval_ap"] - ref["ap"]) < TOL and abs(r["eval_macro_f1"] - ref["macro_f1"]) < TOL))
    for r in out["mlp_iterations"]:
        if r["fixed_setting"]:
            ref = record[(r["fold"], "MLP", MLP_GROUP)]
            rows.append((f"MLP 고정 값(18회): 폴드 {r['fold']}",
                         abs(r["eval_ap"] - ref["ap"]) < TOL and abs(r["eval_macro_f1"] - ref["macro_f1"]) < TOL))
    return [{"item": a, "same_as_record": bool(b)} for a, b in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--features", required=True, type=Path, help="train.parquet·validation.parquet가 있는 폴더")
    args = parser.parse_args()
    wins = windows(args.features)
    out = {"scope": "개발 폴드 3개(평가 시작 4/27, 4/30, 5/3). 테스트 구간은 읽지 않는다.",
           "seed": SEED, "folds": [info for _, _, info in wins]}
    out["overfit"] = overfit(wins)
    out["overfit_mean"] = mean_by(out["overfit"], ("method", "group"),
                                  ("train_ap", "eval_ap", "train_macro_f1", "eval_macro_f1"))
    out["hgb_grid"] = hgb_grid(wins)
    out["hgb_grid_mean"] = mean_by(out["hgb_grid"], ("learning_rate", "max_leaf_nodes", "fixed_setting"),
                                   ("train_ap", "eval_ap", "eval_macro_f1"))
    out["mlp_iterations"] = mlp_iterations(wins)
    out["mlp_iterations_mean"] = mean_by(out["mlp_iterations"], ("max_iter", "fixed_setting"),
                                         ("last_train_loss", "train_ap", "eval_ap", "eval_macro_f1"))
    out["check_against_record"] = check(out)
    for info in out["folds"]:
        info["training_prior"] = sig(info["training_prior"])
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    bad = [c["item"] for c in out["check_against_record"] if not c["same_as_record"]]
    print("기록과 다른 항목:", bad if bad else "없음")


if __name__ == "__main__":
    main()
