#!/usr/bin/env python3
"""학습 표본 크기(폴드마다 300,000건)를 개발 폴드에서 점검한다.

제출 모델은 폴드마다 학습 후보에서 300,000건을 날짜·화면·라벨 비율을 유지해 뽑아 학습했다(src/train.py).
이 스크립트는 그 크기만 100,000 · 300,000 · 600,000 · 1,000,000건으로 바꿔 같은 모델 방식 8개를 다시 학습하고,
같은 평가 구간에서 점수를 잰다. 뽑는 방법(비율 유지 추출, 시드), 스태킹 조정 구간(조정일 오전), 임계값 조정 구간(조정일 오후),
평가 구간은 그대로다. 학습·분할·임계값 코드는 src/train.py와 src/modeling.py의 함수를 그대로 부른다(학습 코드는 고치지 않는다).
개발 구간(5/6 이전)만 쓴다. 테스트 파일(test.parquet)은 읽지 않는다. 제출 모델과 선택은 그대로다.

입력: src/preprocess.py가 만든 피처 표 폴더(train.parquet, validation.parquet).
출력: docs/sample_size_check.json. 300,000건으로 잰 칸은 docs/evidence/development.json의 기록과 대조해
check_against_record에 남긴다. 환경은 src/requirements.txt 그대로다. 실행 시간은 맥(Apple Silicon)에서 약 10분.
같은 자료로 다시 돌려도 점수의 끝자리는 조금 달라질 수 있다. 12/14에 두 번 돌렸을 때 폴드별 값 288개 가운데 1개가 2e-10 달랐고
(폴드 2, 100,000건, Random Forest의 AP), 나머지는 적은 자리까지 같았다. 문서의 표는 소수 넷째 자리까지라 두 결과에서 같다.

    python -B docs/sample_size_check.py --features work/features
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

import train as T  # noqa: E402  (스레드 수 환경 변수를 numpy보다 먼저 잡도록 맨 앞에서 불러온다)

import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402

from modeling import (  # noqa: E402
    CV_GROUPS, FOLDS, METHODS, SEED, evaluate, fit_bank, fit_stacker,
    proportional_sample, score_vector, smooth, timestamp, tune_threshold,
)

OUT_JSON = HERE / "sample_size_check.json"
RECORD = HERE / "evidence" / "development.json"
GROUP = "B7"                                        # 선정 모델의 피처 단계
SIZES = (100_000, 300_000, 600_000, 1_000_000)      # 제출 모델은 300,000
FIXED = 300_000
TOL = 1e-9


def sig(value):
    """실행마다 끝자리가 달라질 수 있어 유효숫자 10자리로 적는다."""
    return float(f"{float(value):.10g}")


def load(features):
    train, val = [T.table(features, name) for name in ("train", "validation")]
    dev = pa.concat_tables((train, val)).combine_chunks()
    times, ready, labels = [T.vector(dev, name) for name in ("time_ms", "label_ready_ms", "early_skip")]
    assert times.max() < T.TEST_START
    tab = T.vector(dev, "tab")
    days = (times + T.ZONE_MS) // T.DAY_MS
    strata = ((days - days.min()) * 32 + tab) * 2 + labels      # src/train.py run()과 같은 식
    return dev, times, ready, labels, strata


def run(dev, times, ready, labels, strata):
    cols = CV_GROUPS[GROUP]
    needed = {base for bases in METHODS.values() for base in bases}
    rows, folds = [], []
    for number, spec in enumerate(FOLDS, 1):
        # 조정일 오전·오후와 평가 구간은 src/train.py의 make_windows가 만든 것을 그대로 쓴다
        views, ys, info = T.make_windows(dev, times, ready, labels, strata, spec, number)
        cal_start = timestamp(spec[0])
        eligible = np.flatnonzero((times < cal_start) & (ready < cal_start))
        assert len(eligible) == info["train_eligible"] and len(eligible) >= max(SIZES)
        prior = float(labels[eligible].mean())
        assert prior == info["training_prior"]
        folds.append(info)
        for size in SIZES:
            sampled = proportional_sample(eligible, strata, size, SEED + number)   # 크기만 다르고 시드는 같다
            assert len(sampled) == size and ready[sampled].max() < cal_start
            train_view, y_train = smooth(dev.take(sampled).combine_chunks(), prior), labels[sampled]
            _, _, scores, _ = fit_bank(cols, [train_view, views[1], views[2], views[3]], y_train, needed)
            for method in METHODS:
                stacker = fit_stacker({n: v[0] for n, v in scores.items()}, ys[1]) if method == "Stack" else None
                cal, ev = [score_vector(method, {n: v[i] for n, v in scores.items()}, stacker) for i in (1, 2)]
                threshold, _ = tune_threshold(ys[2], cal)
                result = evaluate(ys[3], ev, threshold)
                rows.append({"fold": number, "train_rows": size, "fixed_setting": size == FIXED,
                             "share_of_eligible": sig(size / len(eligible)),
                             "method": method, "group": GROUP, "threshold": sig(threshold),
                             "eval_ap": sig(result["ap"]), "eval_macro_f1": sig(result["macro_f1"])})
            print(f"표본 크기 점검: 폴드 {number}, 학습 {size:,}건 끝", flush=True)
    return rows, folds


def means(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["train_rows"], row["method"]), []).append(row)
    base = {method: [r for r in items] for (size, method), items in groups.items() if size == FIXED}
    out = []
    for (size, method), items in groups.items():
        ap, f1 = [np.mean([r[k] for r in items]) for k in ("eval_ap", "eval_macro_f1")]
        ref_ap, ref_f1 = [np.mean([r[k] for r in base[method]]) for k in ("eval_ap", "eval_macro_f1")]
        by_fold = {r["fold"]: r for r in base[method]}
        out.append({"train_rows": size, "fixed_setting": size == FIXED, "method": method, "group": GROUP,
                    "folds": len(items), "mean_eval_ap": sig(ap), "mean_eval_macro_f1": sig(f1),
                    "ap_minus_fixed": sig(ap - ref_ap), "macro_f1_minus_fixed": sig(f1 - ref_f1),
                    "folds_macro_f1_above_fixed": int(sum(r["eval_macro_f1"] > by_fold[r["fold"]]["eval_macro_f1"]
                                                          for r in items)),
                    "folds_ap_above_fixed": int(sum(r["eval_ap"] > by_fold[r["fold"]]["eval_ap"] for r in items))})
    return out


def check(rows):
    """300,000건으로 잰 평가 점수가 development.json의 기록과 같은지 본다(허용 오차 1e-9)."""
    record = {(r["fold"], r["method"], r["group"]): r for r in json.loads(RECORD.read_text())["records"]}
    out = []
    for r in rows:
        if r["fixed_setting"]:
            ref = record[(r["fold"], r["method"], r["group"])]
            same = (abs(r["eval_ap"] - ref["ap"]) < TOL and abs(r["eval_macro_f1"] - ref["macro_f1"]) < TOL
                    and abs(r["threshold"] - ref["threshold"]) < TOL)
            out.append({"item": f"300,000건: 폴드 {r['fold']} {r['method']} + {r['group']}", "same_as_record": bool(same)})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--features", required=True, type=Path, help="train.parquet·validation.parquet가 있는 폴더")
    args = parser.parse_args()
    rows, folds = run(*load(args.features))
    for info in folds:
        info["training_prior"] = sig(info["training_prior"])
    out = {"scope": "개발 폴드 3개(평가 시작 4/27, 4/30, 5/3). 테스트 구간은 읽지 않는다.",
           "seed": SEED, "group": GROUP, "train_rows": list(SIZES), "fixed_train_rows": FIXED,
           "folds": folds, "by_fold": rows, "mean": means(rows), "check_against_record": check(rows)}
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    bad = [c["item"] for c in out["check_against_record"] if not c["same_as_record"]]
    print("기록과 다른 항목:", bad if bad else "없음")


if __name__ == "__main__":
    main()
