#!/usr/bin/env python3
"""저장소 안의 결과 JSON을 읽어 문서에 넣을 표를 만든다. 계산은 하지 않고 옮겨 적기만 한다.

읽는 파일
- docs/evidence/preprocessing_audit.json  전처리 집계(src/preprocess.py가 남긴 기록)
- docs/hypothesis_test.json               최초 가설 검정(docs/hypothesis_test.py의 결과)
- docs/model_compare.json                 선정 모델과 고정 비교 후보의 차이(docs/model_compare.py의 결과)
- docs/evidence/development.json, test_results.json  개발 폴드 기록과 최종 학습 창(src/train.py가 남긴 기록)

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
