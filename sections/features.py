"""모델 비교: 보고서 #sec-features를 옮긴 화면.

글은 Shortform.html(작업본, 2026-12-13 손볼 곳 반영판) 그대로이고, 숫자와 표는 ui.evidence가 근거 파일에서 계산한다.
학습 설정 표와 난수 시드는 근거 JSON에 없어 학습 결과서(training_report.md 37–45줄)의 글을 그대로 적었다.
"""
import math
import pandas as pd
import streamlit as st

from ui import evidence, theme

d = evidence.features()

theme.heading("02　/　모델 비교", "이전 시청 기록이 예측에 얼마나 도움이 됐을까?",
              define="입력 정보를 단계별로 늘리고 모델 방식을 바꿔 가며, 검증 기간 성능으로 제출 모델을 고른 과정입니다.")
theme.para(f"같은 모델에서 이전 시청 정보를 추가하자 검증 AP가 {d['b0']}에서 {d['b5']}로 올랐습니다. "
           "가장 큰 변화는 직전 기록 묶음을 추가했을 때 나타났습니다.")
theme.note("AP(평균 정밀도)", "스킵 위험이 높다고 예측한 순서대로 정렬했을 때 실제 스킵이 앞쪽에 얼마나 모이는지 나타냅니다. "
           "1에 가까울수록 순위를 더 잘 매깁니다.", key="ap")
st.space("small")
theme.pair([("입력 단계별 검증 AP", d["stage_bars"], False), ("B5로 고정한 모델별 검증 AP", d["model_bars"], False)])
theme.sub(f"5월 3–5일 검증 {d['validation']}건 · AP 범위 0–1 · 입력 단계 비교에는 HistGradientBoosting(HGB)을 사용했습니다.")
theme.para(f"입력 정보를 B0에서 B5까지 늘렸을 때의 차이({d['gain_b0_b5']})가 "
           f"같은 B5에서 로지스틱 회귀와 HGB의 차이({d['gap_lr_hgb']})보다 컸습니다.")

with st.container(key="folds_features_ap", gap=None).expander("검증 단계별 증가량과 모델 비교표"):
    theme.table(d["stage_table"], num=("검증 AP", "앞 단계보다"))
    theme.fpara(f"학습 가능 {d['eligible']}건 중 {d['train']}건을 고정했습니다. B3에서 B5까지 AP는 {d['gain_b3_b5']} 올랐습니다.")
    theme.table(d["model_table"], num=("AP",))

st.space("medium")
st.subheader("제출 모델 선정", anchor=False, text_alignment="center")
theme.para(f"입력 단계 {d['n_groups']}가지({d['groups']})와 모델 방식 {d['n_methods']}가지를 조합한 후보 {d['n_candidates']}개를 "
           f"세 번의 시간순 분할로 평가했습니다. 평균 Macro F1이 가장 높았던 **{d['chosen']}**을 최종 테스트 전에 선택했습니다.")
# 그림은 표와 같은 본문 열 폭(880px)을 채운다(2026-12-13 HIG 정렬 정리. 그 전에는 보고서처럼 900px 상자)
# 후보끼리 차이가 0.005 안쪽이라 0–1 막대로는 모두 같은 길이로 보였다.
# 가로축을 값 둘레 0.001 단위로 좁힌 점 그림으로 그리고, 축을 좁혔다는 것을 그림 아래 글에 적는다
vals = [v / 100 for _, v, _ in d["dev_bars"]]
f1_domain = (math.floor((min(vals) - 0.0005) * 1000) / 1000, math.ceil((max(vals) + 0.0005) * 1000) / 1000)
theme.figure("개발 구간 평균 Macro F1", d["dev_bars"], highlight_first=True, label_width=210, domain=f1_domain)
theme.sub(f"Macro F1은 스킵과 비스킵 각각의 F1 점수를 같은 비중으로 평균합니다. "
          f"같은 B7에서 스태킹은 HGB보다 {d['stack_vs_hgb']}%p 높았습니다. "
          f"후보 사이 차이가 작아 가로축을 {f1_domain[0]:.3f}–{f1_domain[1]:.3f}로 좁혀 점으로 나타냈습니다.")

folds = st.container(key="folds_features_dev", gap=None)
with folds.expander("개발 폴드별 평가 방식과 전체 점수"):
    theme.fpara(f"조정일을 {d['cal_days']}로 바꿔 세 번 나눴습니다. 폴드마다 {d['fold_train']}건을 학습했습니다. "
                "앞선 검증과 표본 및 평가 기간이 다릅니다.")
    theme.table(d["hgb_table"], num=("평균 AP", "평균 Macro F1"))
    theme.fpara(f"B5에서 B7로 늘렸을 때 평균 Macro F1은 {d['b5_f1']}에서 {d['b7_f1']}로 올랐습니다. "
                "방식별로 평균 Macro F1이 가장 높은 입력 단계를 골랐고 동점일 때는 평균 AP를 사용했습니다.")
    theme.table(d["pick_table"], num=("평균 Macro F1", "평균 AP"), pick=d["pick_name"])

with folds.expander("모델별 학습 설정과 한계"):
    settings = pd.DataFrame({
        "모델": ["로지스틱 회귀", "Random Forest", "HistGradientBoosting", "MLP · MLP 두 개 평균", "HGB·MLP 평균", "전체 모델 평균", "스태킹"],
        "적용한 설정": [
            "최대 반복 300. 희소 원핫 인코딩, 일부 시간·건수 변수의 log1p, 중앙값 대체·결측 표시, 수치 표준화",
            "트리 64개, 최대 깊이 15, 리프 최소 30개. 원핫 인코딩과 수치 중앙값 대체·결측 표시",
            "최대 반복 100, 학습률 0.12, 리프 최대 31개, 리프 최소 60개, 조기 종료 끔. 범주는 학습에서 인코딩하고 수치 결측은 트리에서 처리",
            "은닉층 96·48·24, ReLU/Adam, alpha 0.0003, 배치 크기 1024, 초기 학습률 0.001, 최대 18회. 평균에는 고정 시드 두 개 사용",
            "HGB와 MLP 두 개 평균의 점수를 반씩 반영",
            "HGB·Random Forest·로지스틱 회귀·MLP 두 개 평균의 점수를 같은 비중으로 반영",
            "위 네 점수를 조정일 오전 구간에서 로지스틱 회귀로 결합. 메타 모델 최대 반복 200"],
    }).set_index("모델")
    theme.table(settings, first_width="23%")
    theme.fpara("새 하이퍼파라미터 탐색 대신 기존 학습 설정을 고정하고 입력 단계·결합 방식·임계값을 비교했습니다. "
                f"난수 시드는 20261208입니다. MLP 학습 {d['mlp_fits']}회가 모두 반복 상한에 도달했다는 경고가 있어, "
                "이 설정과 학습 예산 안에서의 비교입니다.")

# 데이터 안내가 위로 가서 ↑(12/13). 보고서처럼 데이터 안내의 '입력 정보' 탭을 열고 절 첫머리로 간다(sections/data_guide.py SCRIPT)
theme.jump(f"입력 정보 {d['inputs']}개 살펴보기 ↑", "#sec-data-features", key="inputs")
