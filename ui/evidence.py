"""화면에 쓰는 숫자를 근거 파일(assets/evidence/*.json)에서 읽는다.

근거 파일은 결과서 묶음 standard_early_skip/evidence/의 사본이다(sha256 같음, 2026-12-13).
화면 글에 들어가는 숫자는 되도록 여기서 계산해 넣고, 직접 적는 값(기간 글, 논문 값)은 페이지 코드에 둔다.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

import pandas as pd

EVIDENCE = Path(__file__).resolve().parent.parent / "assets" / "evidence"

# 입력 단계별 입력 수(preprocess.GROUPS, modeling.CV_GROUPS: B5 13개, B6 = B5 + 누적 수 2개, B7 = B6 + 보정 비율 2개)
INPUTS = {"B5": 13, "B6": 15, "B7": 17}


@lru_cache(maxsize=None)
def load(name: str) -> dict:
    return json.loads((EVIDENCE / f"{name}.json").read_text(encoding="utf-8"))


def num(n: int) -> str:
    """정수를 천 단위 쉼표로: 896857 → '896,857'"""
    return f"{int(n):,}"


def pct(x: float, digits: int = 2) -> str:
    """비율을 백분율로: 0.37456 → '37.46%'"""
    return f"{x * 100:.{digits}f}%"


def selected_test() -> dict:
    """테스트 전에 고른 제출 모델(selection_before_test.selected)의 최종 테스트 결과."""
    sel = load("selection_before_test")["selected"]
    rows = [r for r in load("test_results")["results"] if (r["method"], r["group"]) == (sel["method"], sel["group"])]
    if len(rows) != 1:
        raise ValueError(f"제출 모델 {sel['method']} + {sel['group']}의 테스트 결과가 {len(rows)}개")
    return rows[0]


def splits() -> list[dict]:
    """시간순 분할 표(개요의 '학습과 검증에 사용한 기간'과 데이터 안내의 '시간순 분할'이 같은 표)."""
    rows = []
    for key, name, use in [("train", "5/3 이전 · 학습 후보", "초기 실험과 시간순 폴드의 학습 후보"),
                           ("validation", "5/3–5/5 · 검증", "초기 검증과 개발 구간, 최종 조정일"),
                           ("test", "5/6–5/8 · 최종 테스트", "선택을 고정한 뒤 전수 평가")]:
        s = load("preprocessing_audit")["splits"][key]
        rows.append({"구간(UTC+8)": name, "유효 영상": num(s["rows"]), "초반 스킵": num(s["skips"]),
                     "비율": pct(s["skips"] / s["rows"]), "어디에 썼나요?": use})
    return rows


def overview() -> dict:
    """개요 화면의 숫자."""
    audit = load("preprocessing_audit")
    t = selected_test()
    eda = audit["raw_scope"]["standard"]
    base = eda["eda_length_ge_5s_play_positive"]
    return {
        "users": num(audit["analysis_users"]),
        "eligible": num(audit["source"]["standard"]["eligible"]),
        "inputs": INPUTS["B7"],
        "top_rate": pct(t["top_decile_precision"]),
        "top_rate_value": t["top_decile_precision"] * 100,
        "top_rows": num(t["top_decile_rows"]),
        "top_skips": num(t["top_decile_positives"]),
        "all_rate": pct(t["positive_rate"]),
        "all_rate_value": t["positive_rate"] * 100,
        "test_rows": num(t["rows"]),
        "test_skips": num(t["positives"]),
        "test_keeps": num(t["rows"] - t["positives"]),
        "lift": f"{t['top_decile_precision'] / t['positive_rate']:.2f}",
        "sens_rows": num(base),
        "sens": {sec: pct(eda[f"eda_play_lt_{sec * 1000}"] / base) for sec in (2, 3, 5)},
        "splits": splits(),
    }


# 근거 파일의 이름 → 화면 글(Shortform.html과 같은 말)
METHODS = {"Stack": "스태킹", "AllMean": "전체 모델 평균", "TreeDeepMean": "HGB·MLP 평균", "HGB": "HistGradientBoosting",
           "LR": "로지스틱 회귀", "DeepMean": "MLP 두 개 평균", "RF": "Random Forest", "MLP": "MLP 단독"}
GROUPS = {"B0": "후보 영상·화면·시간", "B1": "직전 묶음", "B2": "최근 반응·세션 진행", "B3": "영상 메타데이터",
          "B4": "사용자 누적률", "B5": "세션 누적률", "B6": "누적률의 분모(사용자·세션 시청 건수)", "B7": "보정한 누적률(사용자·세션)"}
# 초기 검증(initial_validation)의 모델 이름 → (막대 이름, 표 이름)
INITIAL_MODELS = {"HistGradientBoosting": ("HGB", "HistGradientBoosting + B5"),
                  "LogisticRegression": ("로지스틱 회귀", "로지스틱 회귀 + B5"),
                  "RandomForest": ("Random Forest", "Random Forest + B5")}
SUBMITTED = " (제출 모델)"


def f4(x: float) -> str:
    """AP·Macro F1 등 0~1 점수를 소수 넷째 자리로: 0.43197 → '0.4320'"""
    return f"{x:.4f}"


def gain(a: float, b: float) -> str:
    """a − b를 화면에 보이는 반올림 값끼리 빼서(숫자_대조_결과.md 볼 거리 2): 0.6283 − 0.6227 → '0.0056'"""
    return f"{round(a, 4) - round(b, 4):.4f}"


def day(iso: str) -> str:
    """'2022-04-26' → '4월 26일'"""
    _, m, d = iso.split("-")
    return f"{int(m)}월 {int(d)}일"


def _dev_mean(method: str, group: str, key: str) -> float:
    vals = [r[key] for r in load("development")["records"] if (r["method"], r["group"]) == (method, group)]
    if len(vals) != len(load("development")["folds"]):
        raise ValueError(f"개발 기록 {method} + {group}: 폴드 {len(vals)}개")
    return sum(vals) / len(vals)


def comparator() -> tuple[str, str]:
    """테스트 전에 고정한 비교 모델: fixed_comparators 중 방식별로 고른 조합이 아닌 것(HGB + B5)."""
    sel = load("selection_before_test")
    picked = {(p["method"], p["group"]) for p in sel["per_method"].values()}
    extra = [tuple(c) for c in sel["fixed_comparators"] if tuple(c) not in picked]
    if len(extra) != 1:
        raise ValueError(f"비교 모델이 하나가 아님: {extra}")
    return extra[0]


def features() -> dict:
    """모델 비교 화면(#sec-features)의 숫자와 표."""
    iv, dev, sel = load("initial_validation"), load("development"), load("selection_before_test")
    hgb = {r["group"]: r["ap"] for r in iv["records"] if r["model"] == "HistGradientBoosting"}
    b5 = [r for r in iv["records"] if r["group"] == "B5"]
    stages = sorted(hgb)

    stage_rows = [{"단계": g, "추가 정보": GROUPS[g], "검증 AP": f4(hgb[g]),
                   "앞 단계보다": "—" if i == 0 else f"+{gain(hgb[g], hgb[stages[i - 1]])}"} for i, g in enumerate(stages)]
    models = sorted([("상수 점수", "상수 점수", iv["baseline_ap"])] +
                    [(*INITIAL_MODELS[r["model"]], r["ap"]) for r in b5], key=lambda m: m[2])
    lr_ap = next(r["ap"] for r in b5 if r["model"] == "LogisticRegression")

    picks = sorted(sel["per_method"].values(), key=lambda p: (p["macro_f1"], p["ap"]), reverse=True)
    chosen = sel["selected"]
    if (picks[0]["method"], picks[0]["group"]) != (chosen["method"], chosen["group"]):
        raise ValueError("개발 평균 1등이 제출 모델과 다름")
    name = lambda p: METHODS[p["method"]] + (SUBMITTED if p["method"] == chosen["method"] else "")
    dev_groups = sorted({r["group"] for r in dev["records"] if r["method"] == "HGB"})
    hgb_dev = {g: (_dev_mean("HGB", g, "ap"), _dev_mean("HGB", g, "macro_f1")) for g in dev_groups}
    mlp_fits = [m for fold in dev["fit_history"].values() for grp in fold.values() for k, m in grp.items() if k.startswith("MLP")]
    hgb_pick = sel["per_method"]["HGB"]
    (fold_train,) = {f["train_sample"] for f in dev["folds"]}  # 폴드마다 같은 학습 표본 수
    if not all(m["iteration_warning"] for m in mlp_fits):
        raise ValueError("반복 상한 경고가 없는 MLP 학습이 있음: 화면 글('모두 도달')을 고쳐야 함")
    return {
        "b0": f4(hgb["B0"]), "b5": f4(hgb["B5"]),
        "stage_bars": [(f"{g} · {GROUPS[g]}", hgb[g] * 100, f4(hgb[g])) for g in stages],
        "model_bars": [(bar, ap * 100, f4(ap)) for bar, _, ap in models],
        "validation": num(iv["validation"]),
        "gain_b0_b5": gain(hgb["B5"], hgb["B0"]), "gap_lr_hgb": gain(hgb["B5"], lr_ap),
        "stage_table": pd.DataFrame(stage_rows).set_index("단계"),
        "eligible": num(iv["eligible_after_completion_cutoff"]), "train": num(iv["train"]),
        "gain_b3_b5": gain(hgb["B5"], hgb["B3"]),
        "model_table": pd.DataFrame([{"모델": t, "AP": f4(ap)} for _, t, ap in models]).set_index("모델"),
        "n_groups": len(sel["candidate_groups"]), "groups": "·".join(sel["candidate_groups"]),
        "n_methods": len(sel["per_method"]), "n_candidates": len(sel["candidate_groups"]) * len(sel["per_method"]),
        "chosen": f"{METHODS[chosen['method']]} + {chosen['group']}",
        "dev_bars": [(f"{name(p)} · {p['group']}", p["macro_f1"] * 100, f4(p["macro_f1"])) for p in picks],
        "stack_vs_hgb": f"{(chosen['macro_f1'] - hgb_pick['macro_f1']) * 100:.2f}",
        "cal_days": ", ".join(day(f["dates_cal_day_eval_start_end"][0]) for f in dev["folds"]),
        "fold_train": num(fold_train),
        "hgb_table": pd.DataFrame([{"단계": g, "추가 정보": GROUPS[g], "평균 AP": f4(ap), "평균 Macro F1": f4(f1)}
                                   for g, (ap, f1) in hgb_dev.items()]).set_index("단계"),
        "b5_f1": f4(hgb_dev["B5"][1]), "b7_f1": f4(hgb_dev["B7"][1]),
        "pick_table": pd.DataFrame([{"모델 방식": name(p), "고른 입력 단계": p["group"], "평균 Macro F1": f4(p["macro_f1"]),
                                     "평균 AP": f4(p["ap"])} for p in picks]).set_index("모델 방식"),
        "pick_name": name(picks[0]),
        "mlp_fits": len(mlp_fits),
        "inputs": INPUTS[chosen["group"]],
    }


def ranking() -> dict:
    """순위 평가 화면(#sec-predict)의 숫자와 표."""
    tr, chk = load("test_results"), load("inference_checks")
    t, base, win = selected_test(), tr["baseline"], tr["window"]
    sel = load("selection_before_test")["selected"]
    cmp_ = comparator()
    tn, fp, fn, tp = t["confusion_tn_fp_fn_tp"]
    if tp + fn != t["positives"] or tn + fp + fn + tp != t["rows"]:
        raise ValueError("혼동행렬 합이 테스트 건수와 다름")

    def label(r):
        if (r["method"], r["group"]) == (sel["method"], sel["group"]):
            return METHODS[r["method"]] + SUBMITTED
        return METHODS[r["method"]] + (" (비교 모델)" if (r["method"], r["group"]) == cmp_ else "")
    results = sorted(tr["results"], key=lambda r: r["macro_f1"], reverse=True)
    rows = [{"미리 고정한 모델": "상수 점수", "입력 단계": "—", "AP": f4(base["ap"]), "Macro F1": f4(base["macro_f1"]),
             "상위 10% 실제 스킵률": "—"}]
    rows += [{"미리 고정한 모델": label(r), "입력 단계": r["group"], "AP": f4(r["ap"]), "Macro F1": f4(r["macro_f1"]),
              "상위 10% 실제 스킵률": pct(r["top_decile_precision"])} for r in results]
    best_ap = max(tr["results"], key=lambda r: r["ap"])
    best_f1 = max(tr["results"], key=lambda r: r["macro_f1"])
    word = {False: "넘기지 않음", True: "초반 스킵"}
    b = chk["threshold_boundary"]
    if b["actual"] != b["expected"]:
        raise ValueError("임계값 경계 판정이 기대와 다름")
    recall = t["top_decile_recall"]
    return {
        "chosen": f"{METHODS[sel['method']]} + {sel['group']}",
        "cmp": f"HGB + {cmp_[1]}", "cmp_inputs": INPUTS[cmp_[1]],
        "ap": f4(t["ap"]), "ap_value": t["ap"] * 100, "base_ap": f4(base["ap"]), "base_ap_value": base["ap"] * 100,
        "top_rate": pct(t["top_decile_precision"]), "top_rate_value": t["top_decile_precision"] * 100,
        "all_rate": pct(t["positive_rate"]), "all_rate_value": t["positive_rate"] * 100,
        "top_rows": num(t["top_decile_rows"]), "top_skips": num(t["top_decile_positives"]),
        "test_rows": num(t["rows"]), "test_skips": num(t["positives"]), "test_keeps": num(t["rows"] - t["positives"]),
        "recall": pct(recall), "one_in": round(1 / recall), "vs_random": f"{recall / 0.10:.2f}",
        "test_table": pd.DataFrame(rows).set_index("미리 고정한 모델"), "pick_name": METHODS[sel["method"]] + SUBMITTED,
        "n_test_rows": len(rows),
        "best_ap": f"{METHODS[best_ap['method']]} + {best_ap['group']}({f4(best_ap['ap'])})",
        "best_f1": f"{METHODS[best_f1['method']]} + {best_f1['group']}({f4(best_f1['macro_f1'])})",
        "macro_f1": f4(t["macro_f1"]), "base_f1": f4(base["macro_f1"]),
        "threshold": f4(t["threshold"]), "threshold_raw": repr(t["threshold"]),
        "threshold_rows": num(win["threshold_afternoon"]), "stack_rows": num(win["stack_morning"]),
        "train_rows": num(win["train_sample"]),
        "matrix": pd.DataFrame({
            f"테스트 {num(t['rows'])}건": ["실제 초반 스킵", "실제 넘기지 않음", "합계"],
            "초반 스킵으로 판정": [num(tp), num(fp), num(tp + fp)],
            "넘기지 않음으로 판정": [num(fn), num(tn), num(fn + tn)],
            "합계": [num(tp + fn), num(fp + tn), num(t["rows"])]}).set_index(f"테스트 {num(t['rows'])}건"),
        "precision": f"{pct(tp / (tp + fp))}({num(tp)} ÷ {num(tp + fp)})",
        "recall_th": f"{pct(tp / (tp + fn))}({num(tp)} ÷ {num(tp + fn)})",
        "boundary": "·".join(word[x] for x in b["actual"]),
        "rejected": len(chk["rejected_cases"]),
    }


def js_round(x: float) -> int:
    """자바스크립트 Math.round와 같은 반올림(.5는 올림): 32.5 → 33. 파이썬 round는 .5를 짝수 쪽으로 보낸다."""
    return math.floor(x + 0.5)


def demo() -> dict:
    """데이터 시연 화면(#sec-demo)의 숫자. 나머지 90%는 제출 모델의 전체 값에서 상위 10%를 빼서 구한다(숫자_대조_결과.md 03)."""
    t = selected_test()
    sel = load("selection_before_test")["selected"]
    rows, pos = t["rows"], t["positives"]
    top_rows, top_pos = t["top_decile_rows"], t["top_decile_positives"]
    rest_rows, rest_pos = rows - top_rows, pos - top_pos
    rates = {"top": pct(top_pos / top_rows), "rest": pct(rest_pos / rest_rows), "all": pct(pos / rows)}
    if pct(t["top_decile_precision"]) != rates["top"] or pct(t["positive_rate"]) != rates["all"]:
        raise ValueError("상위 10%·전체 스킵률이 근거의 비율과 다름")
    # 실제 집계 3칸 전환: (단추 글, 영상 수, 실제 초반 스킵, 스킵률)
    actual = [("위험 상위 10%", num(top_rows), num(top_pos), rates["top"]),
              ("나머지 90%", num(rest_rows), num(rest_pos), rates["rest"]),
              ("전체 영상", num(rows), num(pos), rates["all"])]
    # 영상 100개 환산 3칸 전환: 화면에 보이는 스킵률(소수 둘째 자리)을 반올림한 개수(보고서 Math.round와 같게)
    sample = [(name, rates[k], js_round(float(rates[k].rstrip("%")))) for name, k in
              [("위험 상위 10%", "top"), ("무작위 선택", "all"), ("나머지 90%", "rest")]]
    return {
        "chosen": f"{METHODS[sel['method']]} + {sel['group']}",
        "test_rows": num(rows), "test_skips": num(pos), "top_rows": num(top_rows), "top_skips": num(top_pos),
        "top_rate": rates["top"], "actual": actual, "sample": sample,
        "recall": pct(t["top_decile_recall"]), "recall_value": t["top_decile_recall"] * 100,
        "threshold": f4(t["threshold"]),
    }


# 저장한 모델의 입력 조건(근거 묶음 best_model.py의 INTEGER·RATES·CATEGORY·REQUIRED와 같은 값, 2026-12-13 확인).
# 근거 JSON에는 이 묶음이 없어서 옮겨 적고, inference_checks.json의 시험 입력과 맞는지 data_guide()에서 확인한다.
INTEGER = ("duration_ms", "tab", "hour_utc8", "prev_gap_ms", "session_prior_events", "upload_age_days", "user_past_n", "session_past_n")
RATES = ("prev_skip_rate", "recent5_skip_rate", "user_past_skip_rate", "session_past_skip_rate")
CATEGORY = ("video_type", "first_tag")
REQUIRED = ("duration_ms", "tab", "hour_utc8", "session_prior_events", "user_past_n", "session_past_n")
# B7의 보정 비율 두 열과 보정 세기 m(근거 묶음 modeling.py의 SMOOTH_COLUMNS, smooth()의 (20, 10)). 추론 코드가 안에서 계산한다.
SMOOTH = ("user_skip_smoothed", "session_skip_smoothed")
SMOOTH_M = {"user": 20, "session": 10}


def _utc8_minute(iso: str) -> str:
    """'2022-04-21T23:01:34.007000+08:00' → '4월 21일 23:01'"""
    date, time = iso.split("T")
    return f"{day(date)} {time[:5]}"


def _days(first: str, last: str) -> str:
    """같은 달의 두 날짜(UTC+8 시각) → '5월 6–8일'"""
    (_, m1, d1), (_, m2, d2) = first[:10].split("-"), last[:10].split("-")
    if m1 != m2:
        raise ValueError(f"기간이 두 달에 걸침: {first} ~ {last}")
    return f"{int(m1)}월 {int(d1)}–{int(d2)}일"


def data_guide() -> dict:
    """데이터 안내 절(#sec-data)의 숫자와 표, 용어 설명 안의 숫자."""
    audit, chk, tr, dev = load("preprocessing_audit"), load("inference_checks"), load("test_results"), load("development")
    src, raw, meta = audit["source"]["standard"], audit["raw_scope"]["standard"], audit["metadata"]
    t = selected_test()
    sel = load("selection_before_test")["selected"]
    cmp_ = comparator()
    tn, fp, fn, tp = t["confusion_tn_fp_fn_tp"]
    dedup = src["raw"] - src["exact_duplicates"]  # 중복 제거 후 원본 행

    # 입력 열: 시험 입력의 열 차례 = 전처리 집계의 결측 수 열 차례(B5 13개 + 누적 수 2개)
    sample, no_history = chk["sample_inputs"][0], chk["sample_inputs"][1]
    columns = list(sample)
    if columns != list(audit["splits"]["test"]["null_counts"]) or len(columns) != INPUTS["B6"]:
        raise ValueError(f"입력 열 차례가 근거끼리 다름: {columns}")
    groups = {"정수": INTEGER, "비율": RATES, "범주": CATEGORY}
    time_cols = tuple(c for c in columns if not any(c in g for g in groups.values()))
    if (tuple(c for c in columns if isinstance(sample[c], str)) != CATEGORY
            or tuple(c for c in columns if no_history[c] is not None) != REQUIRED
            or time_cols != ("prev_mean_play_ms",) or sorted(sum(groups.values(), time_cols)) != sorted(columns)):
        raise ValueError("입력 조건 묶음이 시험 입력(inference_checks.sample_inputs)과 맞지 않음")
    if meta["before_join"] != meta["after_join"] or meta["matched_id"] != meta["before_join"] or meta["before_join"] != src["eligible"]:
        raise ValueError("영상 정보 연결 전후 행 수가 다름: 화면 글('같고 모두 짝이 맞았습니다')을 고쳐야 함")
    order = lambda names: " ".join(c for c in columns if c in names)
    (fold_train,) = {f["train_sample"] for f in dev["folds"]}  # 폴드마다 같은 학습 표본 수(용어 '개발 폴드')

    return {
        # 데이터 규모
        "users": num(audit["analysis_users"]), "raw": num(src["raw"]), "eligible": num(src["eligible"]),
        "splits": splits(), "first_train": _utc8_minute(audit["splits"]["train"]["utc8"][0]),
        "late_excluded": num(tr["window"]["train_excluded_late_label"]),
        "neighbor_pairs": num(chk["feature_integrity"]["test"]["same_user_time_neighbor_pairs_checked"]),
        "quality": [
            ("필요한 원본 열의 빈 값", num(raw["missing_selected_field"]),
             "키와 입력 열을 읽고 사용자·시각 정렬, 유효한 키, 일반 추천 표시를 검사했습니다."),
            ("완전히 겹치는 행", num(src["exact_duplicates"]),
             "모든 값이 같은 행만 뺐습니다. 같은 사용자·같은 시각이어도 영상이 다르면 남겼습니다."),
            ("같은 사용자·시각을 공유하는 행(중복 제거 후)", f"{num(raw['tied_after_dedup'])} ({pct(raw['tied_after_dedup'] / dedup)})",
             "같은 시각 안의 순서를 가정하지 않고 한 묶음으로 다뤘습니다."),
            ("재생시간 0ms / 영상 길이 0ms", f"{num(raw['play_zero'])} / {num(raw['duration_zero'])}",
             f"유효 영상에만 초반 스킵 라벨을 붙였습니다. 두 조건에 함께 걸린 원본 행은 {num(raw['play_and_duration_zero'])}건입니다."),
            ("재생시간 0ms 중 화면 코드 tab=0", f"{num(raw['zero_play_tab0'])} ({pct(raw['zero_play_tab0'] / raw['play_zero'])})",
             "특정 화면에 몰려 있습니다. 0ms를 모두 스킵으로 보면 화면 차이가 섞일 수 있어 그렇게 하지 않았습니다."),
            ("영상 길이보다 긴 재생시간", num(raw["play_greater_than_positive_duration"]),
             "원인을 확정할 수 없어 지우거나 잘라 내지 않았습니다. 길이와 재생시간이 양수이면 원래 식대로 라벨을 붙였습니다."),
            ("라벨에서 뺀 기록 / 유효 영상(중복 제거 후)", f"{num(src['unlabeled'])} / {num(src['eligible'])}",
             "정답은 길이와 재생시간이 양수인 영상에만 만들었습니다. 이전 기록과의 간격과 기록 수에는 뺀 행도 관측된 사건으로 넣었습니다."),
        ],
        "meta_rows": num(meta["after_join"]), "meta_missing": num(meta["before_join"] - meta["with_metadata"]),
        "future_upload": num(meta["future_upload"]), "test_rows": num(t["rows"]),
        # 입력 정보
        "inputs": INPUTS[sel["group"]], "chosen": f"{METHODS[sel['method']]} + {sel['group']}",
        "cmp": f"HGB + {cmp_[1]}", "cmp_group": cmp_[1], "cmp_inputs": INPUTS[cmp_[1]],
        "columns": columns + list(SMOOTH), "saved_inputs": len(columns), "smooth": SMOOTH, "m": SMOOTH_M,
        "conditions": [(f"정수 {len(INTEGER)}개", order(INTEGER)), (f"비율 {len(RATES)}개", order(RATES)),
                       (f"시간 {len(time_cols)}개", order(time_cols)), (f"범주 {len(CATEGORY)}개", order(CATEGORY)),
                       (f"꼭 넣어야 하는 값 {len(REQUIRED)}개", order(REQUIRED))],
        "optional": len(columns) - len(REQUIRED),
        # 용어 설명 안의 숫자
        "tied": num(raw["tied_after_dedup"]), "tied_pct": pct(raw["tied_after_dedup"] / dedup),
        "ap": f4(t["ap"]), "base_ap": f4(tr["baseline"]["ap"]), "test_skips": num(t["positives"]),
        "top_rows": num(t["top_decile_rows"]), "top_skips": num(t["top_decile_positives"]),
        "top_rate": pct(t["top_decile_precision"]), "recall_top": pct(t["top_decile_recall"]),
        "predicted": num(tp + fp), "tp": num(tp), "precision": pct(tp / (tp + fp)), "recall": pct(tp / (tp + fn)),
        "macro_f1": f4(t["macro_f1"]), "threshold": f4(t["threshold"]),
        "test_days": _days(*audit["splits"]["test"]["utc8"]),
        "cal_days": ", ".join(day(f["dates_cal_day_eval_start_end"][0]) for f in dev["folds"]),
        "fold_train": num(fold_train),
    }
