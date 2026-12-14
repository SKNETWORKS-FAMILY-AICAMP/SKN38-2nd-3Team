#!/usr/bin/env python3
"""전처리가 만든 행을 추론 입력 검사(src/best_model.py의 validate_record)에 그대로 넣어 본다.

전처리(src/preprocess.py)는 태그가 없는 영상의 first_tag를 빈 글자("")로 만든다. 추론 입력 검사는 범주 값이
빈 글자이면 거부한다. 이 스크립트는 (1) 구간별 빈 글자·null 수를 세고, (2) 테스트 구간 전 행을 입력 검사에 넣어
통과·거부 수를 세고, (3) 빈 글자를 문서가 허용하는 null로 바꿔 넣으면 점수와 판정이 얼마나 달라지는지 잰다.
모델과 임계값은 그대로다. 테스트 구간은 이미 평가가 끝난 구간이고, 여기서는 입력 처리만 본다(무엇도 다시 고르지 않는다).

입력: 피처 표 폴더(train·validation·test.parquet), 모델 파일. 출력: docs/inference_input_check.json.
환경은 src/requirements.txt 그대로다. 실행 시간은 맥(Apple Silicon)에서 약 1분.

    python -B docs/inference_input_check.py --features work/features --model models/best_model.joblib
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

import train as T  # noqa: E402  (스레드 수 환경 변수를 numpy보다 먼저 잡는다)

import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402
import pyarrow.compute as pc  # noqa: E402

import best_model as B  # noqa: E402

OUT_JSON = HERE / "inference_input_check.json"


def sig(value):
    return float(f"{float(value):.10g}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--features", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    args = parser.parse_args()

    out = {"splits": {}}
    for split in ("train", "validation", "test"):
        tags = T.table(args.features, split)["first_tag"]
        empty = int(pc.sum(pc.equal(tags, "")).as_py())
        out["splits"][split] = {"rows": len(tags), "first_tag_empty": empty,
                                "first_tag_empty_pct": round(100 * empty / len(tags), 2),
                                "first_tag_null": int(tags.null_count)}

    model = B.load_model(args.model)
    columns = B.input_columns(model)
    test = T.table(args.features, "test")
    labels = T.vector(test, "early_skip")
    inputs = test.select(columns).combine_chunks()

    reasons = Counter()
    for row in inputs.to_pylist():
        try:
            B.validate_record(model, row)
        except ValueError as error:
            reasons[str(error)] += 1
    rejected = sum(reasons.values())
    out["test_validate_record"] = {"rows": len(inputs), "accepted": len(inputs) - rejected, "rejected": rejected,
                                   "rejected_pct": round(100 * rejected / len(inputs), 2),
                                   "reasons": dict(reasons)}

    mask = pc.equal(inputs["first_tag"], "").combine_chunks().fill_null(False)
    index = np.flatnonzero(mask.to_numpy(zero_copy_only=False))
    as_is = B.predict_table(model, inputs)                         # 학습·평가가 쓴 경로: 빈 글자를 범주 하나로 본다
    tags = pc.if_else(mask, pa.scalar(None, pa.string()), inputs["first_tag"].combine_chunks())
    nulled = inputs.set_column(inputs.schema.get_field_index("first_tag"), "first_tag", tags)
    as_null = B.predict_table(model, nulled)                       # 문서가 허용하는 우회: null로 넣는다
    cutoff = model["threshold"]
    diff = np.abs(as_null[index] - as_is[index])
    out["test_empty_tag_rows"] = {
        "rows": int(index.size), "skip_rate_pct": round(100 * float(labels[index].mean()), 2),
        "score_abs_diff_mean": sig(diff.mean()), "score_abs_diff_median": sig(np.median(diff)),
        "score_abs_diff_max": sig(diff.max()),
        "decision_changed": int(((as_null[index] >= cutoff) != (as_is[index] >= cutoff)).sum()),
        "other_rows_same_within_1e-9": bool(np.abs(np.delete(as_null - as_is, index)).max() < 1e-9),
    }
    out["threshold"] = cutoff
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
