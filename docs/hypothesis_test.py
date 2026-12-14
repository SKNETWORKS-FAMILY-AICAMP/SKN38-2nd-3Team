#!/usr/bin/env python3
"""최초 가설 H1(조기 스킵이 많은 기록 묶음 뒤에 로그 공백이 더 자주 생긴다)을 원본으로 다시 검정한다.

팀의 1단계 분석(12/8)을 이 저장소에서 다시 돌릴 수 있게 새로 짠 코드다. 1단계 분석 코드는 남아 있지 않아,
남은 기록(분석 문서의 정의와 숫자)을 따라 다시 구현했고, 결과를 기록 숫자와 대조한 표를
hypothesis_test.json의 check_against_record에 남긴다.

입력: KuaiRand-1K 원본 두 파일(4/22~5/8 일반 추천 로그, 같은 기간 무작위 노출 로그). 받는 법은 data/README.md.
출력: docs/hypothesis_test.json(숫자), docs/hypothesis_gaps.png(기록 간격 분포 그림).
필요한 패키지: numpy, pandas, matplotlib. 실행 시간은 맥(Apple Silicon)에서 약 10초다.

    python docs/hypothesis_test.py --data /path/to/KuaiRand-1K/data

정의(모두 원본 time_ms 기준)
- 기록 묶음: 같은 사용자의 같은 time_ms. 같은 시각 안의 재생 순서는 원본에 없어 묶음 하나로 본다.
- 완전 중복(모든 열이 같은 행)은 출처마다 지운다.
- 유효 영상: 일반 추천 행 가운데 영상 길이 > 0, 재생시간 > 0. 조기 스킵: play_time_ms < min(3000, duration_ms).
- 묶음의 스킵 비중: 그 묶음 유효 일반 추천 영상 가운데 조기 스킵 비율. 절반 이상이면 "높음" 그룹.
- 로그 공백(결과 변수): 다음 기록(두 출처를 합친 다음 time_ms)까지 기준 시간 이상이거나 다음 기록이 없음.
- 관측 끝: 두 파일을 합친 마지막 time_ms. 관측 끝 전 기준 시간 안에 시작한 묶음은 다음 기록과 상관없이 뺀다.
- 검정: 사용자 1,000명을 복원 추출해 그 사용자의 묶음을 함께 가져오는 부트스트랩 4,000회(시드 20261208).
  차이 = 높음 그룹 공백률 - 낮음 그룹 공백률. 95% 구간은 2.5·97.5 백분위수.
  가설 방향이 차이 > 0이라 단측 p = (1 + #{재표본 차이 - 관측 차이 >= 관측 차이}) / (4000 + 1) (중심 이동 부트스트랩).
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT_JSON = HERE / "hypothesis_test.json"
OUT_PNG = HERE / "hypothesis_gaps.png"
STANDARD = "log_standard_4_22_to_5_08_1k.csv"
RANDOM = "log_random_4_22_to_5_08_1k.csv"
SEED = 20261208
B = 4000
MIN = 60_000
HORIZONS = (5, 10, 20, 30)
MAIN = 10  # 그룹별 결과를 보기 전에 정한 주 기준(분)
KEYS = ["user_id", "time_ms"]

# 1단계 분석 기록의 숫자(대조용). 묶음 수와 공백률(%)이다.
RECORD = {
    "main": {5: (646422, 23.49, 380383, 14.18, -9.31, -10.54, -8.10),
             10: (646337, 12.28, 380326, 10.47, -1.81, -2.76, -0.94),
             20: (646108, 8.05, 380154, 8.03, -0.02, -0.75, 0.66),
             30: (645868, 6.70, 379983, 6.75, 0.05, -0.57, 0.63)},
    "skip_share_10m": {"스킵 없음": (290594, 18.13), "일부 스킵, 절반 미만": (355743, 7.50),
                       "절반 이상 스킵, 일부는 시청": (276817, 7.68), "전부 스킵": (103509, 17.91)},
    "sensitivity_10m": {
        "무작위 노출": (15306, 12.56, 26034, 8.07, -4.49),
        "일반 추천, 같은 시각에 영상이 1건뿐": (36505, 42.90, 26795, 37.20, -5.69),
        "일반 추천, tab=1만, 유효 영상 5건 고정": (121904, 7.96, 63507, 4.49, -3.47),
        "일반 추천, tab=1만, 유효 영상 6건 고정": (173538, 5.14, 111833, 2.62, -2.52),
        "일반 추천, tab=0만": (49654, 6.29, 14548, 7.00, 0.70),
        "일반 추천, tab=1만": (459659, 13.56, 292409, 11.10, -2.46),
        "일반 추천, tab=4만": (75541, 8.50, 33042, 7.22, -1.29),
        "일반 추천, 모든 유효 시청이 60초 미만": (391656, 10.03, 342934, 10.21, 0.18),
        "일반 추천, 0ms도 스킵에 포함": (589793, 12.63, 553337, 11.76, -0.87),
        "일반 추천, 영상 길이 5초 이상, 2초 스킵": (779179, 11.62, 247333, 11.56, -0.06),
        "일반 추천, 영상 길이 5초 이상, 3초 스킵": (646365, 12.28, 380147, 10.47, -1.81),
        "일반 추천, 영상 길이 5초 이상, 5초 스킵": (496001, 13.46, 530511, 9.88, -3.58)},
    "gaps": {"adjacent_pairs": 1153030, "under_5min_pct": 79.57,
             "sessions": {5: 236577, 10: 143048, 20: 100161, 30: 83568}},
}


def load(data):
    s = pd.read_csv(Path(data) / STANDARD)
    r = pd.read_csv(Path(data) / RANDOM)
    raw = {"standard_rows": len(s), "random_rows": len(r)}
    s, r = s.drop_duplicates(), r.drop_duplicates()
    raw["standard_full_duplicates"] = raw["standard_rows"] - len(s)
    raw["random_full_duplicates"] = raw["random_rows"] - len(r)
    both = pd.concat([s.assign(src=0), r.assign(src=1)], ignore_index=True)
    size = both.groupby(KEYS).size().rename("bundle_rows_all")
    raw["standard_rows_sharing_time"] = int((s.join(size, on=KEYS).bundle_rows_all > 1).sum())
    raw["random_rows_sharing_time"] = int((r.join(size, on=KEYS).bundle_rows_all > 1).sum())
    return s, r, both, size, raw


def timeline(both):
    ts = both[KEYS].drop_duplicates().sort_values(KEYS).reset_index(drop=True)
    ts["next_ms"] = ts.groupby("user_id")["time_ms"].shift(-1)
    return ts


def gap_summary(ts):
    gap = (ts.next_ms - ts.time_ms).dropna().to_numpy()
    users = ts.user_id.nunique()
    out = {"adjacent_pairs": int(gap.size), "under_5min_pct": round(100 * float((gap < 5 * MIN).mean()), 2),
           "sessions": {}}
    for m in HORIZONS:
        out["sessions"][m] = int((gap >= m * MIN).sum()) + users
    return out, gap


def session_stats(ts, size, m):
    t = ts.join(size, on=KEYS)
    new = t.groupby("user_id")["time_ms"].diff().fillna(np.inf) >= m * MIN
    sid = new.cumsum()
    per = t.groupby(sid).bundle_rows_all.sum()
    return int(per.median()), round(100 * float((per == 1).mean()), 2)


def bundles(rows, ts, end, h, skip_rule):
    """rows: 스킵 비중을 셀 행. skip_rule(rows) -> bool 배열."""
    rows = rows.assign(skip=skip_rule(rows))
    b = rows.groupby(KEYS).agg(n=("skip", "size"), k=("skip", "sum")).reset_index().merge(ts, on=KEYS)
    b = b[b.time_ms <= end - h].copy()
    b["exit"] = b.next_ms.isna() | (b.next_ms - b.time_ms >= h)
    b["high"] = b.k / b.n >= 0.5
    return b


def user_matrix(b, flag):
    g = b.assign(f=flag).groupby(["user_id", "f"]).exit.agg(["size", "sum"]).unstack(fill_value=0)
    # 열: 낮음 묶음 수, 낮음 공백 수, 높음 묶음 수, 높음 공백 수
    m = np.column_stack([g[("size", False)], g[("sum", False)], g[("size", True)], g[("sum", True)]]).astype(float)
    return m


def boot_diff(m, rng_seed=SEED):
    rng = np.random.default_rng(rng_seed)
    n = m.shape[0]
    idx = rng.integers(0, n, size=(B, n))
    w = np.zeros((B, n))
    np.add.at(w, (np.repeat(np.arange(B), n), idx.ravel()), 1)
    s = w @ m
    with np.errstate(invalid="ignore", divide="ignore"):
        d = s[:, 3] / s[:, 2] - s[:, 1] / s[:, 0]
    return d[np.isfinite(d)]


def compare(b, flag=None, rng_seed=SEED):
    flag = b.high if flag is None else flag
    m = user_matrix(b, flag)
    t = m.sum(axis=0)
    lo, hi = t[1] / t[0], t[3] / t[2]
    obs = hi - lo
    d = boot_diff(m, rng_seed)
    p = (1 + int(((d - obs) >= obs).sum())) / (d.size + 1)
    return {"low_n": int(t[0]), "low_rate_pct": round(100 * lo, 2), "high_n": int(t[2]),
            "high_rate_pct": round(100 * hi, 2), "diff_pp": round(100 * obs, 2),
            "ci95_pp": [round(100 * float(np.percentile(d, 2.5)), 2), round(100 * float(np.percentile(d, 97.5)), 2)],
            "one_sided_p": round(p, 4), "users": int(m.shape[0]), "boot_reps": int(d.size)}


def three_way(b):
    return np.where(b.k == 0, "스킵 없음", np.where(b.k == b.n, "전부 스킵", "일부 스킵"))


def standardized(b, size, rows_std):
    """사용자·화면·유효 영상 수·전체 로그 수가 같은 층에서 세 구간이 모두 있는 층만 남기고,
    층별 공백률을 층의 묶음 수로 가중 평균한다. 1단계 기록의 층 규칙은 남아 있지 않아 이 정의로 다시 계산했다."""
    tabs = rows_std.groupby(KEYS).tab.agg(["min", "max"])
    tab = pd.Series(np.where(tabs["min"] == tabs["max"], tabs["min"], -1), index=tabs.index, name="tab_one")
    d = b.join(size, on=KEYS).join(tab, on=KEYS)
    d["cat"] = three_way(d)
    strata = ["user_id", "tab_one", "n", "bundle_rows_all"]
    cnt = d.groupby(strata + ["cat"]).size().unstack(fill_value=0)
    keep = cnt[(cnt > 0).all(axis=1)].reset_index()[strata]
    d = d.merge(keep, on=strata)
    cats = ["스킵 없음", "일부 스킵", "전부 스킵"]

    def rates(x):
        st = x.groupby(strata + ["cat"]).exit.mean().unstack()
        w = x.groupby(strata).size()
        return {c: float((st[c] * w).sum() / w.sum()) for c in cats}

    raw = d.groupby("cat").exit.mean()
    std = rates(d)
    # 사용자 묶음 부트스트랩: 층은 사용자 안에 있으므로, 사용자를 k번 뽑으면 그 사용자 층의 가중치가 k배가 되고
    # 층별 공백률은 그대로다. 그래서 사용자별 (가중치 x 층별 차이)의 합과 가중치 합만 있으면 된다.
    st = d.groupby(strata + ["cat"]).exit.mean().unstack()
    w = d.groupby(strata).size()
    delta = (st["전부 스킵"] - st["일부 스킵"]) * w
    num = delta.groupby(level="user_id").sum()
    den = w.groupby(level="user_id").sum()
    rng = np.random.default_rng(SEED)
    n = num.size
    idx = rng.integers(0, n, size=(B, n))
    cnt = np.zeros((B, n))
    np.add.at(cnt, (np.repeat(np.arange(B), n), idx.ravel()), 1)
    diffs = (cnt @ num.to_numpy()) / (cnt @ den.to_numpy())
    return {"bundles": int(len(d)), "users": int(d.user_id.nunique()), "strata": int(len(keep)),
            "raw_rate_pct": {c: round(100 * float(raw[c]), 2) for c in cats},
            "standardized_rate_pct": {c: round(100 * std[c], 2) for c in cats},
            "all_minus_some_raw_pp": round(100 * float(raw["전부 스킵"] - raw["일부 스킵"]), 2),
            "all_minus_some_std_pp": round(100 * (std["전부 스킵"] - std["일부 스킵"]), 2),
            "all_minus_some_std_ci95_pp": [round(100 * float(np.percentile(diffs, 2.5)), 2),
                                           round(100 * float(np.percentile(diffs, 97.5)), 2)]}


def plot(gap, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for f in ("AppleGothic", "Apple SD Gothic Neo", "NanumGothic", "Noto Sans CJK KR", "Malgun Gothic"):
        if any(f == x.name for x in font_manager.fontManager.ttflist):
            plt.rcParams["font.family"] = f
            break
    plt.rcParams["axes.unicode_minus"] = False
    mins = gap / MIN
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=150)
    ax.hist(np.clip(mins, 0, 60), bins=np.arange(0, 61, 1), color="#4C78A8")
    for m in HORIZONS:
        ax.axvline(m, color="#E45756" if m == MAIN else "#9D9D9D", lw=1.6 if m == MAIN else 1, ls="-" if m == MAIN else "--")
        ax.text(m + 0.4, ax.get_ylim()[1] * 0.92, f"{m}분" + (" (주 기준)" if m == MAIN else ""), fontsize=8)
    ax.set_yscale("log")
    ax.set_xlabel("같은 사용자의 이웃한 기록 시각 사이 간격(분, 60분 이상은 60에 모음)")
    ax.set_ylabel("간격 수(로그 눈금)")
    ax.set_title(f"이웃한 기록 시각 {gap.size:,}쌍의 간격 분포와 세션 기준 후보")
    fig.tight_layout()
    fig.savefig(path, metadata={"Software": None})
    plt.close(fig)


def check(out):
    """1단계 기록과 대조한다. 묶음 수·건수는 같아야 하고, 공백률은 소수 둘째 자리까지 같아야 한다."""
    res = []
    for m, rec in RECORD["main"].items():
        got = out["main"][str(m)]
        res.append((f"{m}분 묶음 수·공백률", (got["low_n"], got["low_rate_pct"], got["high_n"], got["high_rate_pct"],
                                         got["diff_pp"]) == rec[:5]))
        lo, hi = got["ci95_pp"]
        res.append((f"{m}분 95% 구간(기록과 0.1%p 이내)", abs(lo - rec[5]) <= 0.1 and abs(hi - rec[6]) <= 0.1))
    for k, rec in RECORD["skip_share_10m"].items():
        got = out["skip_share_10m"][k]
        res.append((f"10분 {k}", (got["bundles"], got["exit_rate_pct"]) == rec))
    for k, rec in RECORD["sensitivity_10m"].items():
        got = out["sensitivity_10m"][k]
        res.append((f"조건 변경: {k}", (got["low_n"], got["low_rate_pct"], got["high_n"], got["high_rate_pct"],
                                       got["diff_pp"]) == rec))
    g = out["gaps"]
    res.append(("이웃한 기록 쌍", g["adjacent_pairs"] == RECORD["gaps"]["adjacent_pairs"]))
    res.append(("5분 미만 비율", g["under_5min_pct"] == RECORD["gaps"]["under_5min_pct"]))
    for m, v in RECORD["gaps"]["sessions"].items():
        res.append((f"{m}분 세션 수", g["sessions"][str(m)]["sessions"] == v))
    return [{"item": a, "same_as_record": bool(b)} for a, b in res]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", required=True, help="KuaiRand-1K/data 폴더")
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()

    s, r, both, size, raw = load(args.data)
    ts = timeline(both)
    end = int(both.time_ms.max())
    gaps, gap = gap_summary(ts)
    out = {"inputs": [STANDARD, RANDOM], "seed": SEED, "boot_reps": B, "main_horizon_min": MAIN,
           "observation_end_ms": end, "raw": raw}
    gaps["sessions"] = {str(m): dict(zip(("sessions", "median_logs", "one_log_pct"),
                                         (gaps["sessions"][m],) + session_stats(ts, size, m))) for m in HORIZONS}
    out["gaps"] = gaps

    s_valid = s[(s.duration_ms > 0) & (s.play_time_ms > 0)]
    early = lambda x: (x.play_time_ms < np.minimum(3000, x.duration_ms)).to_numpy()

    out["main"] = {}
    for m in HORIZONS:
        b = bundles(s_valid, ts, end, m * MIN, early)
        out["main"][str(m)] = compare(b)
        if m == MAIN:
            b10 = b
    out["excluded_near_end_10m"] = int((ts.time_ms > end - MAIN * MIN).sum())

    share = b10.k / b10.n
    cat4 = np.select([b10.k == 0, share < 0.5, b10.k < b10.n], ["스킵 없음", "일부 스킵, 절반 미만", "절반 이상 스킵, 일부는 시청"],
                     "전부 스킵")
    out["skip_share_10m"] = {c: {"bundles": int((cat4 == c).sum()), "exit_rate_pct": round(100 * float(b10.exit[cat4 == c].mean()), 2)}
                             for c in ["스킵 없음", "일부 스킵, 절반 미만", "절반 이상 스킵, 일부는 시청", "전부 스킵"]}

    # 분석 조건을 바꾼 비교(10분). 1단계 기록의 보조 비교 가운데 정의가 분명한 것만 다시 계산한다.
    h = MAIN * MIN
    sens = {}
    r_valid = r[(r.duration_ms > 0) & (r.play_time_ms > 0)]
    sens["무작위 노출"] = compare(bundles(r_valid, ts, end, h, early))
    one = b10.join(size, on=KEYS).bundle_rows_all == 1
    sens["일반 추천, 같은 시각에 영상이 1건뿐"] = compare(b10[one.to_numpy()])
    tabs = s_valid.groupby(KEYS).tab.agg(["min", "max"])
    t1 = b10.join(tabs, on=KEYS)
    for t in (0, 1, 4):
        sel = ((t1["min"] == t) & (t1["max"] == t)).to_numpy()
        sens[f"일반 추천, tab={t}만"] = compare(b10[sel])
    for n in (5, 6):
        sel = ((t1["min"] == 1) & (t1["max"] == 1) & (t1.n == n)).to_numpy()
        sens[f"일반 추천, tab=1만, 유효 영상 {n}건 고정"] = compare(b10[sel])
    mx = s_valid.groupby(KEYS).play_time_ms.max()
    sel = (b10.join(mx.rename("mx"), on=KEYS).mx < 60_000).to_numpy()
    sens["일반 추천, 모든 유효 시청이 60초 미만"] = compare(b10[sel])
    s_zero = s[s.duration_ms > 0]
    sens["일반 추천, 0ms도 스킵에 포함"] = compare(bundles(s_zero, ts, end, h, lambda x: (x.play_time_ms < np.minimum(3000, x.duration_ms)).to_numpy()))
    s5 = s_valid[s_valid.duration_ms >= 5000]
    for sec in (2, 3, 5):
        sens[f"일반 추천, 영상 길이 5초 이상, {sec}초 스킵"] = compare(bundles(s5, ts, end, h, lambda x, sec=sec: (x.play_time_ms < sec * 1000).to_numpy()))
    out["sensitivity_10m"] = sens

    out["standardized_10m"] = standardized(b10, size, s_valid)
    out["check_against_record"] = check(out)

    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if not args.no_plot:
        plot(gap, OUT_PNG)
    bad = [c["item"] for c in out["check_against_record"] if not c["same_as_record"]]
    print(json.dumps(out["main"][str(MAIN)], ensure_ascii=False))
    print("기록과 다른 항목:", bad if bad else "없음")


if __name__ == "__main__":
    main()
