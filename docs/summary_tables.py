#!/usr/bin/env python3
"""저장소 안의 결과 JSON을 읽어 문서에 넣을 표를 만든다. 계산은 하지 않고 옮겨 적기만 한다.

읽는 파일
- docs/evidence/preprocessing_audit.json  전처리 집계(src/preprocess.py가 남긴 기록)
- docs/hypothesis_test.json               최초 가설 검정(docs/hypothesis_test.py의 결과)
- docs/model_compare.json                 선정 모델과 고정 비교 후보의 차이(docs/model_compare.py의 결과)
- docs/evidence/development.json, test_results.json  개발 폴드 기록과 최종 학습 창(src/train.py가 남긴 기록)
- docs/tuning_check.json                  고정한 학습 설정의 점검(docs/tuning_check.py의 결과)
- docs/inference_input_check.json         추론 입력 검사와 전처리 출력 대조(docs/inference_input_check.py의 결과)
- docs/evidence/inference_checks.json     추론 검증 기록(src/verify_inference.py가 남긴 기록)
- docs/sample_size_check.json             학습 표본 크기의 점검(docs/sample_size_check.py의 결과)
- docs/app_check.json                     앱 실행과 앱 안의 모델 추론 확인(docs/app_check.py의 결과)

표가 들어가는 자리는 문서 안의 `<!-- summary_tables:이름:begin -->` ~ `<!-- summary_tables:이름:end -->` 사이다.
표준 라이브러리만 쓴다. 저장소 맨 위에서 실행한다.

    python docs/summary_tables.py            # 표를 모두 화면에 찍는다
    python docs/summary_tables.py --write    # 문서 세 개(README.md, docs/가설검증.md, docs/추가분석.md)의 표 자리를 바꿔 쓴다
    python docs/summary_tables.py --json     # 이름별 표를 JSON으로 찍는다(검사 도구용)
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DOCS = [ROOT / "README.md", HERE / "가설검증.md", HERE / "추가분석.md"]
AUDIT = json.loads((HERE / "evidence" / "preprocessing_audit.json").read_text(encoding="utf-8"))
H = json.loads((HERE / "hypothesis_test.json").read_text(encoding="utf-8"))
C = json.loads((HERE / "model_compare.json").read_text(encoding="utf-8"))
DEV = json.loads((HERE / "evidence" / "development.json").read_text(encoding="utf-8"))
TEST = json.loads((HERE / "evidence" / "test_results.json").read_text(encoding="utf-8"))
TUNE = json.loads((HERE / "tuning_check.json").read_text(encoding="utf-8"))
TAGS = json.loads((HERE / "inference_input_check.json").read_text(encoding="utf-8"))
INFER = json.loads((HERE / "evidence" / "inference_checks.json").read_text(encoding="utf-8"))
SIZE = json.loads((HERE / "sample_size_check.json").read_text(encoding="utf-8"))
APP = json.loads((HERE / "app_check.json").read_text(encoding="utf-8"))

NAMES = {"Stack": "스태킹", "AllMean": "전체 모델 평균", "TreeDeepMean": "HGB·MLP 평균", "HGB": "HGB",
         "LR": "로지스틱 회귀", "DeepMean": "MLP 두 개 평균", "RF": "Random Forest", "MLP": "MLP 단독"}
# 표에 싣는 순서(개발 평균 Macro F1이 높은 순서)
ORDER = ["AllMean+B7", "TreeDeepMean+B7", "HGB+B7", "HGB+B5", "LR+B7", "DeepMean+B5", "RF+B7", "MLP+B5"]
MAIN = ["AllMean+B7", "HGB+B7", "HGB+B5", "LR+B7"]      # README에 싣는 주요 비교 대상


def name(recipe):
    method, group = recipe.split("+")
    return f"{NAMES[method]} + {group}"


def n(value):
    return f"{value:,}"


def pct(value, digits=2):
    return f"{value:.{digits}f}%"


def signed(value, digits):
    return f"{value:+.{digits}f}"


def span(pair, digits, scale=1.0):
    return f"{signed(pair[0] * scale, digits)} ~ {signed(pair[1] * scale, digits)}"


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(" :---: " for _ in header) + "|"]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def p_text(value):
    if value >= 0.0001:
        return f"{value:.4f}"
    mantissa, exponent = f"{value:.0e}".split("e")
    return f"{mantissa}e{int(exponent)}"


# ---------------------------------------------------------------- 전처리 흐름

def preprocess_flow():
    src, warm = AUDIT["source"]["standard"], AUDIT["source"]["warmup"]
    sp = AUDIT["splits"]
    after_dup = src["raw"] - src["exact_duplicates"]
    assert after_dup - src["unlabeled"] == src["eligible"] == sum(sp[k]["rows"] for k in sp)
    assert AUDIT["metadata"]["before_join"] == AUDIT["metadata"]["after_join"] == src["eligible"]
    rows = [
        ["1", "4/22\\~5/8 일반 추천 원본을 읽는다", "-", n(src["raw"])],
        ["2", "모든 필드가 같은 완전 중복 행을 지운다", n(src["exact_duplicates"]), n(after_dup)],
        ["3", "영상 길이와 재생시간이 모두 양수인<br>유효 영상에만 라벨을 붙인다", n(src["unlabeled"]), n(src["eligible"])],
        ["4", "영상 메타데이터를 영상 ID로 연결한다", "0", n(AUDIT["metadata"]["after_join"])],
        ["5", "UTC+8 기준 5/3·5/6 자정에서 나눈다", "-",
         f"학습 후보 {n(sp['train']['rows'])}<br>검증 {n(sp['validation']['rows'])}<br>테스트 {n(sp['test']['rows'])}"],
    ]
    text = table(["순서", "한 일", "빠진 행", "남은 행"], rows)
    warm_after = warm["raw"] - warm["exact_duplicates"]
    text += ("\n\n" + f"- 3번에서 빠진 {n(src['unlabeled'])}행은 지운 것이 아니다. 라벨만 붙이지 않았고, "
             "이전 기록 간격과 로그 수를 셀 때는 관측된 사건으로 남겼다.\n"
             f"- 4/8\\~4/21 일반 추천 원본 {n(warm['raw'])}행은 완전 중복 {n(warm['exact_duplicates'])}행을 지운 "
             f"{n(warm_after)}행을 사용자 과거 이력을 채우는 데만 썼다. 정답 표에는 넣지 않았다.\n"
             f"- 분할한 세 구간의 합은 {n(src['eligible'])}행으로 3번의 유효 영상 수와 같다. "
             f"구간별 사용자는 학습 후보 {sp['train']['users']}명, 검증 {sp['validation']['users']}명, 테스트 {sp['test']['users']}명이다.\n"
             f"- 완전 중복은 원본의 {pct(100 * src['exact_duplicates'] / src['raw'])}, "
             f"라벨을 붙이지 않은 행은 중복 제거 뒤의 {pct(100 * src['unlabeled'] / after_dup)}다.")
    return text


def final_window():
    w = TEST["window"]
    return (f"- 최종 모델의 학습 창은 5/5 0시 전이다. 그 창에서 반응이 5/5 0시 전에 끝났다고 근사되는 {n(w['train_eligible'])}건"
            f"(늦게 끝난 {n(w['train_excluded_late_label'])}건 제외) 가운데 {n(w['train_sample'])}건을 뽑아 학습했다. "
            "검증 구간의 5/3\\~5/4도 이 창에 들어 있다.\n"
            f"- 5/5 오전 {n(w['stack_morning'])}건으로 스태킹 결합을, 오후 {n(w['threshold_afternoon'])}건으로 임계값을 정했다.")


def baseline_note():
    b = TEST["baseline"]
    tn, fp, fn, tp = b["confusion_tn_fp_fn_tp"]
    assert fp == 0 and tp == 0
    return (f"- 상수 점수 기준선의 테스트 판정은 {n(tn + fn)}건 모두 비스킵이다. 그래서 기준선의 Macro F1 {b['macro_f1']:.4f}은 "
            f"비스킵 F1 {b['class_f1'][0]:.4f}과 스킵 F1 0의 평균이다.")


# ---------------------------------------------------------------- 가설 검정

def hyp_raw():
    r = H["raw"]
    total = r["standard_rows"] + r["random_rows"]
    s_after, r_after = r["standard_rows"] - r["standard_full_duplicates"], r["random_rows"] - r["random_full_duplicates"]
    rows = [
        ["원본 행", n(r["standard_rows"]), n(r["random_rows"])],
        ["완전 중복으로 지운 행", n(r["standard_full_duplicates"]), n(r["random_full_duplicates"])],
        ["중복 제거 뒤 같은 사용자의 다른 행과<br>기록 시각이 같은 행",
         f"{n(r['standard_rows_sharing_time'])} ({pct(100 * r['standard_rows_sharing_time'] / s_after)})",
         f"{n(r['random_rows_sharing_time'])} ({pct(100 * r['random_rows_sharing_time'] / r_after)})"],
    ]
    return (table(["확인 항목", "일반 추천", "무작위 노출"], rows)
            + f"\n\n두 파일을 합치면 {n(total)}행이다. 같은 시각을 공유하는 행은 두 출처를 합쳐서 셌다.")


def hyp_gaps():
    g = H["gaps"]
    rows = [[f"{m}분" + (" (주 기준)" if int(m) == H["main_horizon_min"] else ""), n(v["sessions"]),
             n(v["median_logs"]), pct(v["one_log_pct"])] for m, v in g["sessions"].items()]
    return (f"같은 사용자의 이웃한 기록 시각 {n(g['adjacent_pairs'])}쌍 가운데 {pct(g['under_5min_pct'])}가 5분 미만이다.\n\n"
            + table(["세션을 끊는 간격", "세션 수", "세션당 로그 수 중앙값", "로그가 1건뿐인 세션"], rows))


def compare_row(label, v):
    return [label, n(v["low_n"]), pct(v["low_rate_pct"]), n(v["high_n"]), pct(v["high_rate_pct"]),
            signed(v["diff_pp"], 2) + "%p", span(v["ci95_pp"], 2), f"{v['one_sided_p']:.4f}"]


COMPARE_HEAD = ["{}", "절반 미만<br>묶음 수", "공백률", "절반 이상<br>묶음 수", "공백률", "차이", "95% 구간(%p)", "단측 p"]


def hyp_main():
    rows = [compare_row(f"{m}분" + (" (주 기준)" if int(m) == H["main_horizon_min"] else ""), v) for m, v in H["main"].items()]
    users = H["main"][str(H["main_horizon_min"])]["users"]
    head = [COMPARE_HEAD[0].format("공백 기준")] + COMPARE_HEAD[1:]
    return (table(head, rows)
            + f"\n\n차이는 절반 이상 묶음의 공백률에서 절반 미만 묶음의 공백률을 뺀 값이다. 사용자 {n(users)}명을 복원 추출한 "
              f"재표본 {n(H['boot_reps'])}회(시드 {H['seed']})로 구간과 단측 p를 냈다. 단측 p는 \"차이 > 0\" 방향의 값이다.")


def hyp_share():
    rows = [[k, n(v["bundles"]), pct(v["exit_rate_pct"])] for k, v in H["skip_share_10m"].items()]
    return table(["묶음 안의 조기 스킵 비중", "묶음 수", "10분 공백률"], rows)


def hyp_sensitivity():
    rows = []
    for k, v in H["sensitivity_10m"].items():
        label = k.replace("일반 추천, ", "").replace("tab=", "화면 코드 ")
        label = {"무작위 노출": "무작위 노출 기록"}.get(label, label)
        label = label.replace(", 유효 영상", ",<br>유효 영상").replace("영상 길이 5초 이상, ", "영상 길이 5초 이상,<br>")
        label = label.replace("같은 시각에 영상이 1건뿐", "같은 시각에<br>영상이 1건뿐").replace("모든 유효 시청이 60초 미만", "모든 유효 시청이<br>60초 미만")
        rows.append(compare_row(label, v))
    head = [COMPARE_HEAD[0].format("바꾼 조건")] + COMPARE_HEAD[1:]
    return table(head, rows)


def hyp_standardized():
    s = H["standardized_10m"]
    cats = ["스킵 없음", "일부 스킵", "전부 스킵"]
    lo, hi = s["all_minus_some_std_ci95_pp"]
    rows = [
        ["층을 맞추기 전(같은 표본의 원비율)"] + [pct(s["raw_rate_pct"][c]) for c in cats]
        + [signed(s["all_minus_some_raw_pp"], 2) + "%p", "-"],
        ["층을 맞춘 뒤(표준화)"] + [pct(s["standardized_rate_pct"][c]) for c in cats]
        + [signed(s["all_minus_some_std_pp"], 2) + "%p", span([lo, hi], 2)],
    ]
    return (table(["10분 공백률", "스킵 없음", "일부 스킵", "전부 스킵", "전부 − 일부", "95% 구간(%p)"], rows)
            + f"\n\n세 구간이 모두 있는 층은 {n(s['strata'])}개이고, 여기에 사용자 {n(s['users'])}명의 묶음 {n(s['bundles'])}개가 들어간다.")


def hyp_check():
    c = H["check_against_record"]
    same = sum(x["same_as_record"] for x in c)
    return (f"팀 1단계 분석 기록의 숫자 {len(c)}개와 대조해 {same}개가 같았다"
            "(묶음 수와 건수는 한 건까지, 공백률과 차이는 소수 둘째 자리까지, 95% 구간은 0.1%p 이내).")


# ---------------------------------------------------------------- 모델 선택

def dev_by(recipe):
    return next(x for x in C["development"]["differences"] if x["other"] == recipe)


def test_by(recipe):
    return next(x for x in C["test"]["differences"] if x["other"] == recipe)


def rank_of(recipe):
    return next(x["rank"] for x in C["selection_path"]["development"]["ranking"] if x["recipe"] == recipe)


def model_dev(recipes):
    rows = []
    for r in recipes:
        d = dev_by(r)
        folds = "<br>".join(signed(x, 5) for x in d["difference_by_fold"])
        rows.append([name(r), f"{rank_of(r)}위", signed(d["difference"], 5), span(d["interval95"], 5), folds,
                     pct(100 * d["share_selected_not_higher"])])
    return table(["비교 대상", "개발 순위<br>(32개 중)", "평균 Macro F1<br>차이", "95% 구간", "폴드 1, 2, 3의<br>차이",
                  "선정 모델이<br>높지 않은<br>재표본"], rows)


def model_test(recipes):
    rows = []
    for r in recipes:
        d = test_by(r)
        cell = lambda k, digits, scale=1.0, unit="": (
            f"{signed(d[k]['difference'] * scale, digits)}{unit}<br>({span(d[k]['interval95'], digits, scale)})")
        rows.append([name(r), cell("ap", 5), cell("macro_f1", 5), cell("top_decile_precision", 2, 100.0, "%p")])
    return table(["비교 대상", "AP 차이", "Macro F1 차이", "상위 10% 실제 스킵률 차이"], rows)


def model_mcnemar(recipes):
    rows = []
    for r in recipes:
        m = test_by(r)["mcnemar"]
        rows.append([name(r), n(m["selected_only_correct"]), n(m["other_only_correct"]), p_text(m["p_exact_two_sided"]),
                     signed(100 * m["accuracy_difference"], 3) + "%p",
                     span(m["accuracy_difference_interval95_user_bootstrap"], 3, 100.0)])
    return table(["비교 대상", "선정 모델만<br>맞은 행", "비교 대상만<br>맞은 행", "McNemar p", "맞은 비율의 차이",
                  "사용자 재표본<br>95% 구간(%p)"], rows)


def model_single():
    rows = []
    for r in ["Stack+B7"] + ORDER:
        m = next(x for x in C["test"]["models"] if x["recipe"] == r)
        i = m["interval95"]
        rows.append([name(r) + (" (선정)" if r == "Stack+B7" else ""),
                     f"{m['ap']:.4f}<br>({i['ap'][0]:.4f} ~ {i['ap'][1]:.4f})",
                     f"{m['macro_f1']:.4f}<br>({i['macro_f1'][0]:.4f} ~ {i['macro_f1'][1]:.4f})",
                     f"{pct(100 * m['top_decile_precision'])}<br>({pct(100 * i['top_decile_precision'][0])} ~ "
                     f"{pct(100 * i['top_decile_precision'][1])})"])
    return table(["모델", "AP", "Macro F1", "상위 10% 실제 스킵률"], rows)


def model_ranking():
    dev = C["selection_path"]["development"]
    rows = []
    for r in ["Stack+B7"] + ORDER:
        x = next(v for v in dev["ranking"] if v["recipe"] == r)
        rows.append([name(r) + (" (선정)" if r == "Stack+B7" else ""), f"{x['rank']}위", f"{x['macro_f1']:.5f}", f"{x['ap']:.5f}",
                     " / ".join(f"{v:.4f}" for v in x["macro_f1_by_fold"])])
    # 평균 AP로 줄 세운 순위(후보 32개 = 방식 8개 x 피처 단계 B3·B5·B6·B7). 기록에서 바로 센다.
    by = {}
    for x in DEV["records"]:
        if x["group"] in ("B3", "B5", "B6", "B7"):
            by.setdefault(f"{x['method']}+{x['group']}", []).append(x["ap"])
    assert len(by) == dev["candidates"] and all(len(v) == dev["folds"] for v in by.values())
    ap_rank = sorted(by, key=lambda k: -sum(by[k]) / len(by[k]))
    first, second = ap_rank[0], ap_rank[1]
    mean = lambda k: sum(by[k]) / len(by[k])
    return (table(["후보", "32개 중 순위", "평균 Macro F1", "평균 AP", "폴드 1 / 2 / 3의 Macro F1"], rows)
            + f"\n\n- 후보 {dev['candidates']}개의 1위와 2위는 평균 Macro F1이 {dev['first_minus_second_macro_f1']:.5f} 다르고, "
              f"1위와 {dev['candidates']}위는 {dev['first_minus_last_macro_f1']:.4f} 다르다.\n"
              f"- 평균 AP로 줄 세워도 1위는 {name(first)}({mean(first):.5f})이고 2위는 {name(second)}({mean(second):.5f})다.")


def model_check():
    c = C["check_against_record"]
    s = c["submitted_model"]
    assert c["development_metrics_within_tolerance"] and c["development_confusion_identical"]
    assert c["test_metrics_within_tolerance"] and c["test_confusion_identical"] and s["scores_within_tolerance"]
    t = C["test"]
    return (f"- 다시 만든 지표는 기록과 같다. 개발 {c['development_records']}건(폴드 3개 × 후보 9개)과 테스트 {c['test_records']}건 모두 "
            "혼동행렬이 같고, 지표 차이는 1e-9 미만이다.\n"
            f"- 다시 만든 선정 모델과 제출 모델은 테스트 {n(s['rows'])}행에서 판정이 다른 행이 {s['decisions_differ']}건이다.\n"
            f"- 재표본은 사용자를 복원 추출해 {n(C['method']['draws'])}회 뽑았다(시드 {C['method']['seed']}). "
            f"개발 구간은 사용자 {n(C['development']['users'])}명, 테스트 구간은 {n(t['users'])}명이다.")


# ---------------------------------------------------------------- 고정한 학습 설정의 점검

TUNE_ORDER = ["Stack", "AllMean", "TreeDeepMean", "HGB", "RF", "LR", "MLP", "DeepMean"]
TUNE_NAMES = {**NAMES, "Stack": "스태킹(선정)", "MLP": "MLP 한 개"}


def f4(value):
    return f"{value:.4f}"


def gap(a, b):
    """반올림하기 전 값의 차이. 빼기 부호는 문서의 다른 표와 같이 '-'로 적는다."""
    return signed(a - b, 4)


def tuning_note():
    c = TUNE["check_against_record"]
    assert all(x["same_as_record"] for x in c)
    starts = [f["dates_cal_day_eval_start_end"][1] for f in TUNE["folds"]]
    assert starts == ["2022-04-27", "2022-04-30", "2022-05-03"] and len(TUNE["folds"]) == 3
    return (f"- 폴드마다 학습 표본은 {n(TUNE['folds'][0]['train_sample'])}건이고, 난수 시드는 {TUNE['seed']}로 학습 코드와 같다.\n"
            f"- 고정 값으로 잰 칸 {len(c)}개의 평가 점수는 개발 폴드 기록(`development.json`)과 같았다(차이 1e-9 미만). "
            "그래서 아래 표의 다른 칸도 같은 자료, 같은 분할에서 잰 값이다.")


def tuning_overfit():
    by = {x["method"]: x for x in TUNE["overfit_mean"]}
    assert set(by) == set(TUNE_ORDER) and all(x["group"] == "B7" and x["folds"] == 3 for x in by.values())
    rows = []
    for m in TUNE_ORDER:
        x = by[m]
        rows.append([TUNE_NAMES[m], f4(x["mean_train_ap"]), f4(x["mean_eval_ap"]), gap(x["mean_train_ap"], x["mean_eval_ap"]),
                     f4(x["mean_train_macro_f1"]), f4(x["mean_eval_macro_f1"]),
                     gap(x["mean_train_macro_f1"], x["mean_eval_macro_f1"])])
    text = table(["방식(피처 B7)", "학습 표본<br>AP", "평가 AP", "차이", "학습 표본<br>Macro F1", "평가<br>Macro F1", "차이"], rows)
    st, lr = by["Stack"], by["LR"]
    folds = [x for x in TUNE["overfit"] if x["method"] == "Stack"]
    fold_gaps = [x["train_ap"] - x["eval_ap"] for x in sorted(folds, key=lambda x: x["fold"])]
    assert len(fold_gaps) == 3 and all(g > 0 for g in fold_gaps)
    widest = max(by, key=lambda m: by[m]["mean_train_ap"] - by[m]["mean_eval_ap"])
    assert widest == "MLP" and lr["mean_eval_ap"] > lr["mean_train_ap"]
    # 기록에 이미 있는 값: 임계값을 정한 오후 구간의 Macro F1과 그 뒤 평가 구간의 Macro F1
    dev = sorted((x for x in DEV["records"] if x["method"] == "Stack" and x["group"] == "B7"), key=lambda x: x["fold"])
    final = next(x for x in TEST["results"] if x["method"] == "Stack" and x["group"] == "B7")
    assert len(dev) == 3
    text += ("\n\n- 차이는 학습 표본 점수에서 평가 점수를 뺀 값이고, 반올림하기 전 값으로 계산했다.\n"
             f"- 선정 모델(스태킹)의 AP는 학습 표본에서 {f4(st['mean_train_ap'])}, 그 뒤 기간에서 {f4(st['mean_eval_ap'])}이다. "
             f"차이는 {gap(st['mean_train_ap'], st['mean_eval_ap'])}이고 Macro F1 차이는 "
             f"{gap(st['mean_train_macro_f1'], st['mean_eval_macro_f1'])}다. "
             f"세 폴드 모두 같은 방향이다(AP 차이 {' / '.join(signed(g, 4) for g in fold_gaps)}).\n"
             f"- 로지스틱 회귀는 평가 점수가 오히려 높다(AP {f4(lr['mean_train_ap'])} 대 {f4(lr['mean_eval_ap'])}). "
             "평가 기간이 학습 표본보다 맞히기 쉬웠을 수 있다는 뜻이다. 그렇다면 위 차이는 과적합의 크기를 실제보다 작게 보여 준다.\n"
             f"- 차이가 가장 큰 것은 MLP 한 개다(AP {gap(by['MLP']['mean_train_ap'], by['MLP']['mean_eval_ap'])}). "
             "아래 MLP 반복 상한 점검과 같은 이야기다.\n"
             "- 기록에 이미 있던 값으로도 같은 방향을 볼 수 있다. 선정 모델의 Macro F1은 임계값을 정한 오후 구간에서 "
             f"{' / '.join(f4(x['threshold_macro_f1']) for x in dev)}, 그 뒤 평가 구간에서 "
             f"{' / '.join(f4(x['macro_f1']) for x in dev)}이었다(폴드 1 / 2 / 3). "
             f"최종 학습에서는 {f4(final['threshold_macro_f1'])}, 테스트에서 {f4(final['macro_f1'])}였다. "
             "임계값을 정한 구간보다 그 뒤 구간에서 점수가 떨어지지 않았다.")
    return text


def tuning_hgb():
    g = TUNE["hgb_grid_mean"]
    assert len(g) == 9 and sum(x["fixed_setting"] for x in g) == 1 and all(x["folds"] == 3 for x in g)
    rows = [[f"{x['learning_rate']:.2f}" + (" (고정 값)" if x["fixed_setting"] else ""),
             str(x["max_leaf_nodes"]) + (" (고정 값)" if x["fixed_setting"] else ""),
             f4(x["mean_train_ap"]), f4(x["mean_eval_ap"]), f4(x["mean_eval_macro_f1"])] for x in g]
    text = table(["학습률", "리프 수", "학습 표본 AP", "평가 AP", "평가 Macro F1"], rows)
    fixed = next(x for x in g if x["fixed_setting"])
    best_ap = max(g, key=lambda x: x["mean_eval_ap"])
    best_f1 = max(g, key=lambda x: x["mean_eval_macro_f1"])
    big = max(g, key=lambda x: (x["learning_rate"], x["max_leaf_nodes"]))
    assert big["mean_train_ap"] == max(x["mean_train_ap"] for x in g)
    assert big["mean_eval_ap"] == min(x["mean_eval_ap"] for x in g)
    text += ("\n\n" f"- 고정 값(학습률 {fixed['learning_rate']:.2f}, 리프 {fixed['max_leaf_nodes']})의 평가 AP는 {f4(fixed['mean_eval_ap'])}이다. "
             f"아홉 조합 가운데 가장 높은 값({f4(best_ap['mean_eval_ap'])}, 학습률 {best_ap['learning_rate']:.2f}·리프 {best_ap['max_leaf_nodes']})과 "
             f"{f4(best_ap['mean_eval_ap'] - fixed['mean_eval_ap'])} 차이다. Macro F1은 가장 높은 값({f4(best_f1['mean_eval_macro_f1'])})과 "
             f"{f4(best_f1['mean_eval_macro_f1'] - fixed['mean_eval_macro_f1'])} 차이다. "
             "후보 사이의 차이(10절)와 비슷한 크기다. 고정 값은 평가 점수가 거의 변하지 않는 구간 안에 있다.\n"
             f"- 용량을 키우면(학습률 {big['learning_rate']:.2f}, 리프 {big['max_leaf_nodes']}) 학습 표본 AP는 {f4(big['mean_train_ap'])}까지 오르지만 "
             f"평가 AP는 {f4(big['mean_eval_ap'])}으로 아홉 조합 가운데 가장 낮다. 고정 값은 과적합이 커지기 전 구간에 있다.\n"
             "- 아홉 조합만 본 것이다. 반복 수, 리프 최소 표본 수, 다른 모델의 설정은 바꿔 보지 않았다.")
    return text


def tuning_mlp():
    g = TUNE["mlp_iterations_mean"]
    assert [x["max_iter"] for x in g] == sorted(x["max_iter"] for x in g) and all(x["folds"] == 3 for x in g)
    rows = [[str(x["max_iter"]) + (" (고정 값)" if x["fixed_setting"] else ""), f4(x["mean_last_train_loss"]),
             f4(x["mean_train_ap"]), f4(x["mean_eval_ap"]), f4(x["mean_eval_macro_f1"])] for x in g]
    text = table(["반복 상한", "마지막 학습 손실", "학습 표본 AP", "평가 AP", "평가 Macro F1"], rows)
    fixed = next(x for x in g if x["fixed_setting"])
    best = max(g, key=lambda x: x["mean_eval_ap"])
    best_f1 = max(g, key=lambda x: x["mean_eval_macro_f1"])
    last = g[-1]
    # 폴드마다 평가 AP가 가장 높은 반복 상한
    per_fold = {}
    for x in TUNE["mlp_iterations"]:
        if x["fold"] not in per_fold or x["eval_ap"] > per_fold[x["fold"]]["eval_ap"]:
            per_fold[x["fold"]] = x
    assert len(per_fold) == 3 and {x["max_iter"] for x in per_fold.values()} == {best["max_iter"]}
    losses = [x["mean_last_train_loss"] for x in g]
    trains = [x["mean_train_ap"] for x in g]
    assert losses == sorted(losses, reverse=True) and trains == sorted(trains)
    assert best["max_iter"] < fixed["max_iter"] and best_f1["max_iter"] < fixed["max_iter"]
    text += ("\n\n" f"- 반복을 늘릴수록 학습 손실은 계속 내려가고 학습 표본 AP는 계속 오른다({f4(g[0]['mean_train_ap'])} → {f4(last['mean_train_ap'])}). "
             f"평가 AP는 {best['max_iter']}회({f4(best['mean_eval_ap'])})에서 가장 높고, 고정 값 {fixed['max_iter']}회에는 "
             f"{f4(fixed['mean_eval_ap'])}, {last['max_iter']}회에는 {f4(last['mean_eval_ap'])}로 내려간다. "
             f"세 폴드 모두 {best['max_iter']}회에서 가장 높았다.\n"
             "- 그래서 학습 기록의 \"반복 상한에 도달했다\"는 경고는 덜 학습됐다는 뜻이 아니다. "
             "이 설정에서는 반복을 늘리면 학습 표본 점수만 오르고 평가 점수는 떨어진다.\n"
             f"- 한계로 남긴다. 고정 값 {fixed['max_iter']}회는 개발 구간에서 가장 좋은 값이 아니었다"
             f"(평가 Macro F1 {best_f1['max_iter']}회 {f4(best_f1['mean_eval_macro_f1'])} 대 {fixed['max_iter']}회 {f4(fixed['mean_eval_macro_f1'])}). "
             "이 값을 다시 고르면 스태킹 전체를 다시 학습하고 테스트도 다시 해야 해서 제출 모델에는 반영하지 않았다. "
             "MLP 한 개로만 잰 것이라, 스태킹 결과가 얼마나 달라지는지는 모른다.")
    return text


# ---------------------------------------------------------------- 그 밖의 보충(기록 JSON에서 옮김)

def stack_coef():
    final = next(x for x in TEST["results"] if x["method"] == "Stack" and x["group"] == "B7")
    hgb, rf, lr, deep = final["stack_coefficients_hgb_rf_lr_deep"]
    return ("- 최종 학습에서 메타 로지스틱 회귀가 배운 계수는 "
            f"HGB {signed(hgb, 2)}, Random Forest {signed(rf, 2)}, 로지스틱 회귀 {signed(lr, 2)}, MLP 두 개 평균 {signed(deep, 2)}이고 "
            f"절편은 {signed(final['stack_intercept'], 2)}이다. 네 점수는 같은 정답을 맞히려는 값이라 담는 정보가 겹친다. "
            "그래서 계수의 크기나 음수 부호를 모델 하나하나의 기여도로 읽지 않는다.")


def empty_tag_eda():
    sp = TAGS["splits"]
    label = {"train": "학습 후보", "validation": "검증", "test": "테스트"}
    for k in sp:
        assert sp[k]["rows"] == AUDIT["splits"][k]["rows"] and sp[k]["first_tag_null"] == AUDIT["splits"][k]["null_counts"]["first_tag"]
    counts = ", ".join(f"{label[k]} {n(sp[k]['first_tag_empty'])}건({pct(sp[k]['first_tag_empty_pct'])})" for k in label)
    nulls = " / ".join(str(sp[k]["first_tag_null"]) for k in label)
    return ("- **태그가 없는 영상**의 `first_tag`는 결측(null)이 아니라 빈 글자로 들어간다. "
            f"{counts}이다. 전처리 집계의 `first_tag` 결측 {nulls}건에는 이 행들이 들어 있지 않다. "
            "학습과 평가는 이 빈 글자를 범주 하나로 썼다. 지우거나 다른 값으로 채우지 않았다.")


def empty_tag_limit():
    v, e = TAGS["test_validate_record"], TAGS["test_empty_tag_rows"]
    assert v["rejected"] == e["rows"] == TAGS["splits"]["test"]["first_tag_empty"] and len(v["reasons"]) == 1
    assert e["other_rows_same_within_1e-9"]
    return ("- 추론 함수는 태그가 없는 영상을 그대로 받지 못한다. "
            f"전처리 출력의 테스트 {n(v['rows'])}행을 추론 코드의 입력 검사(`validate_record`)에 넣으면 "
            f"{n(v['rejected'])}행({pct(v['rejected_pct'])})이 `first_tag`가 빈 글자라는 이유로 거부된다. "
            "그 값을 비워서(null) 넣으면 받지만 학습 때와 다른 범주가 된다. "
            f"그렇게 넣으면 이 행들의 점수가 평균 {e['score_abs_diff_mean']:.3f}, 최대 {e['score_abs_diff_max']:.3f} 달라지고 "
            f"{n(e['decision_changed'])}행은 판정이 바뀐다. "
            "기록된 테스트 지표는 입력 검사를 거치지 않는 경로(`predict_table`)로 계산해서 영향이 없다.")


def inference_scores():
    outs = INFER["sample_outputs"]
    thr = outs[0]["threshold"]
    assert len(outs) == 3 and all(o["threshold"] == thr for o in outs)
    a, b = INFER["sample_inputs"][0], INFER["sample_inputs"][2]
    assert [k for k in a if a[k] != b[k]] == ["first_tag"]
    assert [o["early_skip"] for o in outs] == [False, False, True]
    word = lambda o: "스킵" if o["early_skip"] else "비스킵"
    labels = ["일반 입력", "과거 이력이 없는 입력", "학습에서 보지 않은 태그"]
    scores = ", ".join(f"{k} {f4(o['score'])}({word(o)})" for k, o in zip(labels, outs))
    dist = ", ".join(f4(abs(o["score"] - thr)) for o in outs)
    return (f"- 합성 입력 세 건의 점수는 {scores}이다. 임계값은 {f4(thr)}이다.\n"
            f"- 세 점수와 임계값의 거리는 {dist}이다. 셋째 입력은 첫째 입력에서 `first_tag`만 학습에 없던 값으로 바꾼 것인데, "
            "판정이 비스킵에서 스킵으로 바뀐다. 첫째 입력의 점수가 임계값 바로 아래에 있어서다. "
            "이 예시는 코드가 도는지 보는 용도다. 모델이 태그에 얼마나 민감한지를 보여 주는 근거로 읽지 않는다.")


def use_numbers():
    final = next(x for x in TEST["results"] if x["method"] == "Stack" and x["group"] == "B7")
    tn, fp, fn, tp = final["confusion_tn_fp_fn_tp"]
    rate, top = final["positive_rate"], final["top_decile_precision"]
    assert final["top_decile_positives"] / final["top_decile_rows"] == top
    return ("- 상위 10% 목록의 실제 스킵률 " f"{pct(100 * top)}는 테스트 전체 스킵률 {pct(100 * rate)}의 {top / rate:.2f}배다. "
            f"목록 {n(final['top_decile_rows'])}건 가운데 실제 스킵은 {n(final['top_decile_positives'])}건이다. "
            f"같은 수를 점수 없이 뽑으면 기대되는 스킵은 약 {n(round(final['top_decile_rows'] * rate))}건이다.\n"
            "- 지금 임계값의 판정이 \"모두 조치\"와 \"아무것도 안 함\"보다 비용이 낮은 범위는, 미탐 비용이 오탐 비용의 "
            f"{fp / tp:.2f}배에서 {tn / fn:.2f}배 사이일 때다(테스트 혼동행렬의 FP ÷ TP, TN ÷ FN). "
            "이 범위 밖이면 임계값을 다시 정해야 한다.")


def zero_play_note():
    r, src = AUDIT["raw_scope"]["standard"], AUDIT["source"]["standard"]
    return ("- 평가 대상은 영상 길이와 재생시간이 모두 양수인 영상이다. 재생시간이 양수인지는 노출된 뒤에야 알 수 있다. "
            "그래서 추천 시점에는 그 영상이 평가 대상에 들지 미리 알 수 없다. "
            f"재생시간 0ms 기록 {n(r['play_zero'])}건(원본의 {pct(100 * r['play_zero'] / src['raw'])})에서 "
            "이 모델이 어떻게 움직이는지는 평가하지 않았다.")


def daily_test():
    d = TEST["daily_test_prevalence"]
    assert list(d) == ["2022-05-06", "2022-05-07", "2022-05-08"]
    days = ", ".join(f"{int(k[5:7])}/{int(k[8:])} {pct(100 * v)}" for k, v in d.items())
    return f"- 테스트 3일의 일자별 스킵률은 {days}로, 날마다 크게 다르지 않다."


def size_rows(method):
    rows = sorted((x for x in SIZE["mean"] if x["method"] == method), key=lambda x: x["train_rows"])
    assert [x["train_rows"] for x in rows] == SIZE["train_rows"] and all(x["folds"] == 3 and x["group"] == "B7" for x in rows)
    return rows


def size_top(rows_at):
    """그 표본 크기에서 평균 Macro F1이 가장 높은 방식."""
    best = max((x for x in SIZE["mean"] if x["train_rows"] == rows_at), key=lambda x: x["mean_eval_macro_f1"])
    return best["method"]


def sample_size():
    c = SIZE["check_against_record"]
    fixed_rows = SIZE["fixed_train_rows"]
    assert all(x["same_as_record"] for x in c) and len(c) == 3 * len(TUNE_ORDER) and SIZE["seed"] == TUNE["seed"]
    st = size_rows("Stack")
    small, fixed, large = st[0], next(x for x in st if x["fixed_setting"]), st[-1]
    assert fixed["train_rows"] == fixed_rows == TUNE["folds"][0]["train_sample"] and small["train_rows"] < fixed_rows < large["train_rows"]
    rows = []
    for x in st:
        label = n(x["train_rows"]) + ("<br>(제출 모델)" if x["fixed_setting"] else "")
        if x["fixed_setting"]:
            rows.append([label, f4(x["mean_eval_macro_f1"]), "기준", f4(x["mean_eval_ap"]), "기준", "기준"])
        else:
            rows.append([label, f4(x["mean_eval_macro_f1"]), signed(x["macro_f1_minus_fixed"], 4), f4(x["mean_eval_ap"]),
                         signed(x["ap_minus_fixed"], 4), f"{x['folds_macro_f1_above_fixed']} / {x['folds_ap_above_fixed']}"])
    text = table(["폴드마다 뽑은<br>학습 표본", "평가<br>Macro F1", f"{n(fixed_rows)}건과의<br>차이", "평가 AP",
                  f"{n(fixed_rows)}건과의<br>차이", f"{n(fixed_rows)}건보다<br>높은 폴드 수<br>(Macro F1 / AP)"], rows)
    # 점수가 표본 크기를 따라 계속 오르는지, 오르는 폭이 줄어드는지
    f1s, aps = [x["mean_eval_macro_f1"] for x in st], [x["mean_eval_ap"] for x in st]
    assert f1s == sorted(f1s) and aps == sorted(aps)
    up_small = (fixed["mean_eval_macro_f1"] - small["mean_eval_macro_f1"], fixed["mean_eval_ap"] - small["mean_eval_ap"])
    up_large = (large["macro_f1_minus_fixed"], large["ap_minus_fixed"])
    assert 0 < up_large[0] < up_small[0] and 0 < up_large[1] < up_small[1]
    assert large["folds_macro_f1_above_fixed"] == large["folds_ap_above_fixed"] == 3
    assert small["folds_macro_f1_above_fixed"] == small["folds_ap_above_fixed"] == 0
    # 방식별: 가장 큰 표본에서 고정 크기보다 AP가 얼마나 오르나
    by_method = {m: size_rows(m)[-1] for m in TUNE_ORDER}
    most = max(by_method, key=lambda m: by_method[m]["ap_minus_fixed"])
    least = min(by_method, key=lambda m: by_method[m]["ap_minus_fixed"])
    assert all(x["ap_minus_fixed"] > 0 for x in by_method.values())
    tops = [(size, size_top(size)) for size in SIZE["train_rows"]]
    # 고정 크기에서 선정 모델과 그다음 방식의 차이
    at_fixed = sorted((x for x in SIZE["mean"] if x["train_rows"] == fixed_rows), key=lambda x: -x["mean_eval_macro_f1"])
    assert at_fixed[0]["method"] == "Stack"
    second_gap = at_fixed[0]["mean_eval_macro_f1"] - at_fixed[1]["mean_eval_macro_f1"]
    assert up_large[0] > second_gap > 0
    folds = SIZE["folds"]
    shares = [large["train_rows"] / f["train_eligible"] * 100 for f in folds]
    text += ("\n\n- 선정 모델(스태킹 + B7)의 값이다. 차이는 반올림하기 전 값으로 계산했다. 뽑는 방법(날짜·화면·라벨 비율 유지)과 난수 시드, "
             "스태킹·임계값 조정 구간, 평가 구간은 그대로 두고 크기만 바꿨다. "
             f"{n(fixed_rows)}건으로 잰 칸 {len(c)}개(방식 {len(TUNE_ORDER)}개 × 폴드 3개)의 평가 점수와 임계값은 개발 폴드 기록과 같았다(차이 1e-9 미만).\n"
             f"- 표본을 {n(fixed_rows)}건에서 {n(large['train_rows'])}건으로 늘리면 평가 Macro F1이 {f4(fixed['mean_eval_macro_f1'])}에서 "
             f"{f4(large['mean_eval_macro_f1'])}로({signed(up_large[0], 4)}), AP가 {f4(fixed['mean_eval_ap'])}에서 {f4(large['mean_eval_ap'])}로"
             f"({signed(up_large[1], 4)}) 오른다. 세 폴드 모두 같은 방향이다.\n"
             f"- 오르는 폭은 줄어든다. {n(small['train_rows'])}건에서 {n(fixed_rows)}건으로 늘릴 때는 Macro F1 {signed(up_small[0], 4)}, "
             f"AP {signed(up_small[1], 4)}였다. {n(fixed_rows)}건은 점수가 완만해지는 구간에 있지만, 더 늘려도 오르기를 멈춘 것은 아니다.\n"
             f"- 방식별로 보면 {n(large['train_rows'])}건에서 여덟 방식 모두 AP가 올랐다. 가장 많이 오른 것은 {TUNE_NAMES[most].replace('(선정)', '')}"
             f"({signed(by_method[most]['ap_minus_fixed'], 4)}), 가장 적게 오른 것은 {TUNE_NAMES[least].replace('(선정)', '')}"
             f"({signed(by_method[least]['ap_minus_fixed'], 4)})다. "
             "평균 Macro F1이 가장 높은 방식은 "
             + ", ".join(f"{n(size)}건에서 {TUNE_NAMES[m].replace('(선정)', '')}" for size, m in tops) + "이다.\n"
             f"- 폴드마다 학습 후보 수가 달라서 같은 {n(large['train_rows'])}건이 차지하는 비율도 다르다"
             f"(폴드 1 / 2 / 3에서 후보 {' / '.join(n(f['train_eligible']) for f in folds)}건의 {' / '.join(pct(s, 1) for s in shares)}).\n"
             f"- 한계로 남긴다. {n(fixed_rows)}건은 탐색으로 고른 값이 아니고, 그렇게 정한 이유도 기록에 없다. "
             f"{n(large['train_rows'])}건으로 늘려 얻는 차이(Macro F1 {signed(up_large[0], 4)})는 작지만, "
             f"{n(fixed_rows)}건에서 선정 모델과 그다음 방식의 차이({signed(second_gap, 4)})보다 크다. "
             "더 큰 표본으로 다시 학습하면 조금 나아질 여지가 있다. 그러려면 최종 모델을 다시 학습하고 테스트도 다시 해야 해서 제출 모델에는 반영하지 않았다.")
    return text


def sample_size_limit():
    st = size_rows("Stack")
    fixed, large = next(x for x in st if x["fixed_setting"]), st[-1]
    assert large["macro_f1_minus_fixed"] > 0 and large["ap_minus_fixed"] > 0
    return (f"- 학습 표본 크기({n(fixed['train_rows'])}건)는 탐색으로 고른 값이 아니고, 그렇게 정한 이유도 이 저장소에 기록이 없다. "
            f"개발 구간에서 {n(large['train_rows'])}건으로 늘려 보면 선정 모델의 평가 Macro F1이 {f4(large['macro_f1_minus_fixed'])}, "
            f"AP가 {f4(large['ap_minus_fixed'])} 오른다([점검](#고정한-설정을-개발-구간에서-점검했다)). "
            "제출 모델은 이 여지를 쓰지 않았다.")


def app_check():
    report, live, model, sent = APP["report_screen"], APP["live_screen"], APP["model"], APP["screen_inputs"]
    assert report["exceptions"] == report["error_boxes"] == live["exceptions"] == live["error_boxes"] == 0
    assert APP["all_same_score"] and APP["all_same_decision"] and APP["all_evidence_same"]
    assert APP["inference_module"] == "src/best_model.py" and model["file"] == "models/best_model.joblib"
    assert (model["method"], model["group"]) == ("Stack", "B7") and model["threshold"] == next(x for x in TEST["results"] if (x["method"], x["group"]) == ("Stack", "B7"))["threshold"]
    assert sent["score_returned"] and sent["tab_fixed"] == 1 and len(sent["left_empty"]) == 3
    assert sent["sent"] + len(sent["left_empty"]) + 1 == model["input_columns"]
    return (f"- 보고서 화면과 실시간 시연을 Streamlit의 시험 도구(AppTest)로 한 번씩 돌렸을 때 예외는 {report['exceptions']}건, "
            f"{live['exceptions']}건이다. 보고서 화면은 절 {len(report['sections'])}개를 차례로 잇는다.\n"
            f"- 실시간 시연의 계산 함수에 예시 입력 {len(APP['examples'])}건을 한 건씩 넣은 점수와 판정은, 같은 입력으로 "
            "`predict_records`를 한 건씩 부른 결과와 같다(허용 오차 1e-12). 시연이 불러온 추론 코드는 "
            f"`{APP['inference_module']}`, 모델 파일은 `{model['file']}`(스태킹 + B7, 입력 {model['input_columns']}개)이다.\n"
            f"- 시연 화면이 보내는 값 {sent['sent']}개만 넣어도 점수가 나온다(예시 첫 건의 값으로 {f4(sent['score'])}, "
            f"{'스킵' if sent['early_skip'] else '비스킵'}). 나머지 {len(sent['left_empty'])}개는 비우고 `tab`은 {sent['tab_fixed']}로 둔다.\n"
            f"- 앱이 읽는 기록 JSON {len(APP['evidence_copies'])}개(`assets/evidence/`)는 `docs/evidence/`의 파일과 바이트까지 같다.")


BLOCKS = {
    "preprocess_flow": preprocess_flow,
    "final_window": final_window,
    "baseline_note": baseline_note,
    "hyp_raw": hyp_raw,
    "hyp_gaps": hyp_gaps,
    "hyp_main": hyp_main,
    "hyp_share": hyp_share,
    "hyp_sensitivity": hyp_sensitivity,
    "hyp_standardized": hyp_standardized,
    "hyp_check": hyp_check,
    "model_dev_main": lambda: model_dev(MAIN),
    "model_test_main": lambda: model_test(MAIN),
    "model_ranking": model_ranking,
    "model_dev_all": lambda: model_dev(ORDER),
    "model_test_all": lambda: model_test(ORDER),
    "model_mcnemar": lambda: model_mcnemar(ORDER),
    "model_single": model_single,
    "model_check": model_check,
    "tuning_note": tuning_note,
    "tuning_overfit": tuning_overfit,
    "tuning_hgb": tuning_hgb,
    "tuning_mlp": tuning_mlp,
    "stack_coef": stack_coef,
    "empty_tag_eda": empty_tag_eda,
    "empty_tag_limit": empty_tag_limit,
    "inference_scores": inference_scores,
    "use_numbers": use_numbers,
    "zero_play_note": zero_play_note,
    "daily_test": daily_test,
    "app_check": app_check,
    "sample_size": sample_size,
    "sample_size_limit": sample_size_limit,
}
MARK = re.compile(r"(<!-- summary_tables:(\w+):begin -->\n)(.*?)(<!-- summary_tables:\2:end -->)", re.S)


def main():
    made = {k: f() for k, f in BLOCKS.items()}
    if "--json" in sys.argv:
        print(json.dumps(made, ensure_ascii=False, indent=1))
        return
    if "--write" in sys.argv:
        for path in DOCS:
            if not path.exists():
                continue
            text = path.read_text(encoding="utf-8")
            new = MARK.sub(lambda m: m.group(1) + made[m.group(2)] + "\n" + m.group(4), text)
            if new != text:
                path.write_text(new, encoding="utf-8")
            print(f"{path.relative_to(ROOT)}: 표 자리 {len(MARK.findall(text))}곳")
        return
    for k, text in made.items():
        print(f"<!-- {k} -->\n{text}\n")


if __name__ == "__main__":
    main()
