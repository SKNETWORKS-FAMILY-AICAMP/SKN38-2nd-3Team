#!/usr/bin/env python3
"""Streamlit 앱이 이 저장소만으로 뜨고, 실시간 시연이 제출한 모델로 예측하는지 확인한다.

1. 보고서 화면(app.py, 주소 /)과 실시간 시연(주소 /?view=live)을 Streamlit의 시험 도구(AppTest)로 한 번씩 돌려 예외가 없는지 본다.
2. 실시간 시연의 계산 함수(live/page.py의 evaluate)에 예시 입력(src/example_input.json)을 한 건씩 넣고,
   추론 코드(src/best_model.py의 predict_records)를 같은 입력으로 한 건씩 부른 결과와 견준다.
   같은 입력을 같은 함수에 두 번 넣어도 점수 끝자리(1e-16 안팎)는 달라질 수 있어, 허용 오차 1e-12로 견주고 점수는 유효숫자 10자리로 적는다.
3. 시연 화면이 실제로 보내는 모양(영상 유형·첫 태그·업로드 뒤 일수 없이 11개 값만)으로도 점수가 나오는지 본다.
4. 앱이 읽는 기록 JSON(assets/evidence/)이 docs/evidence/의 파일과 바이트까지 같은지 본다.

환경은 저장소 맨 위 requirements.txt 그대로다(Python 3.12). 브라우저 쪽 화면(live/web/)과 영상 재생은 이 스크립트로 보지 않는다.
출력: docs/app_check.json. 저장소 맨 위에서 실행한다.

    python -B docs/app_check.py
"""
import hashlib
import json
import logging
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
logging.disable(logging.WARNING)      # 서버 없이 돌릴 때 Streamlit이 찍는 안내 줄을 끈다

from streamlit.testing.v1 import AppTest  # noqa: E402

from live import page  # noqa: E402  (src/를 import 경로에 넣고 best_model을 불러온다)
from ui import onepage  # noqa: E402

OUT_JSON = HERE / "app_check.json"
TOL = 1e-12
SCREEN_INPUTS = ("duration_ms", "hour_utc8", "prev_mean_play_ms", "prev_skip_rate", "prev_gap_ms", "recent5_skip_rate",
                 "session_prior_events", "user_past_skip_rate", "user_past_n", "session_past_skip_rate", "session_past_n")


def sig(value):
    """실행마다 끝자리가 달라질 수 있어 유효숫자 10자리로 적는다."""
    return float(f"{float(value):.10g}")


def screen(view=None):
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    if view:
        test.query_params["view"] = view
    test.run()
    return {"exceptions": len(test.exception), "error_boxes": len(test.error)}


def main():
    model = page.get_model()
    columns = page.input_columns(model)
    assert set(SCREEN_INPUTS) < set(columns)
    examples = json.loads((ROOT / "src" / "example_input.json").read_text(encoding="utf-8"))
    rows = []
    for number, record in enumerate(examples, 1):
        app = page.evaluate(model, {"id": number, "input": {key: record.get(key) for key in columns}})
        direct = page.predict_records(model, [record])[0]
        rows.append({"example": number, "app_score": sig(app["score"]), "direct_score": sig(direct["score"]),
                     "same_score": abs(app["score"] - direct["score"]) < TOL,
                     "app_early_skip": app["early_skip"], "direct_early_skip": direct["early_skip"],
                     "same_decision": app["early_skip"] == direct["early_skip"]})
    partial = page.evaluate(model, {"id": 0, "input": {key: examples[0][key] for key in SCREEN_INPUTS}})
    evidence = []
    for path in sorted((ROOT / "assets" / "evidence").glob("*.json")):
        twin = HERE / "evidence" / path.name
        evidence.append({"file": path.name, "same_bytes": twin.exists() and path.read_bytes() == twin.read_bytes()})
    out = {
        "report_screen": {**screen(), "sections": [title for _, title, _ in onepage.SECTIONS]},
        "live_screen": screen("live"),
        "model": {"file": "models/best_model.joblib", "method": model["method"], "group": model["group"],
                  "threshold": model["threshold"], "input_columns": len(columns),
                  "sha256": hashlib.sha256((ROOT / "models" / "best_model.joblib").read_bytes()).hexdigest()},
        "inference_module": Path(sys.modules[page.predict_records.__module__].__file__).resolve().relative_to(ROOT).as_posix(),
        "examples": rows,
        "tolerance": TOL,
        "all_same_score": all(r["same_score"] for r in rows),
        "all_same_decision": all(r["same_decision"] for r in rows),
        "screen_inputs": {"sent": len(SCREEN_INPUTS), "left_empty": sorted(set(columns) - set(SCREEN_INPUTS) - {"tab"}),
                          "tab_fixed": partial["tab"], "score_returned": isinstance(partial["score"], float),
                          "score": sig(partial["score"]), "early_skip": partial["early_skip"]},
        "evidence_copies": evidence,
        "all_evidence_same": all(e["same_bytes"] for e in evidence),
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ok = (out["report_screen"]["exceptions"] == 0 and out["live_screen"]["exceptions"] == 0
          and out["all_same_score"] and out["all_same_decision"] and out["all_evidence_same"])
    print("앱 확인:", "문제 없음" if ok else "확인 필요")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
