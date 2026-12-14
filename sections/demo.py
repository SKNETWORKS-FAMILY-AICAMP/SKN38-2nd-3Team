"""데이터 시연: 보고서 #sec-demo를 옮긴 화면.

글은 Shortform.html(작업본, 2026-12-13 손볼 곳 반영판) 그대로이고, 숫자는 ui.evidence.demo()가 근거 파일(test_results.json의
제출 모델 값)에서 계산한다. 나머지 90%는 전체에서 상위 10%를 뺀 값이다(숫자_대조_결과.md 03).
전환 단추 두 묶음은 보고서 스크립트의 switcher('actual')·switcher('sample')와 같은 값을 보여 준다.
"""
import streamlit as st

from ui import evidence, theme

d = evidence.demo()

theme.heading("04　/　데이터 시연", "위험 점수에 따라 스킵률이 어떻게 달라질까?",
              define="위험 점수로 나눈 집단을 직접 골라, 실제로 초반에 넘긴 비율이 어떻게 다른지 비교해 봅니다.")
theme.para(f"5월 6–8일 일반 추천 영상 {d['test_rows']}건을 {d['chosen']}의 위험 점수 순으로 정렬했습니다. "
           "집단을 선택해 실제 시청 결과를 비교해 보세요.")

st.subheader("실제 집계", anchor=False, text_alignment="center")
i = theme.switch("실제 집계 대상", [a[0] for a in d["actual"]], key="demo_actual")
_, rows, skips, rate = d["actual"][i]
with st.container(key="demo_actual_result"):
    theme.metrics([("영상 수", rows, None), ("실제 초반 스킵", skips, None), ("스킵률", rate, None)], accent_first=2, key="demo_actual_metrics")
    theme.rail(float(rate.rstrip("%")), key="demo_actual")
theme.sub(f"전체 영상 {d['test_rows']}건 중 위험 점수가 높은 {d['top_rows']}건을 상위 10%로 분류했습니다.")

st.subheader("영상 100개로 환산하면?", anchor=False, text_alignment="center")
theme.para("각 집단의 실제 스킵률을 영상 100개 기준으로 환산해 반올림했습니다. 무작위 선택에는 전체 평균을 사용합니다.")
j = theme.switch("환산 기준", [s[0] for s in d["sample"]], key="demo_sample")
name, rate, n = d["sample"][j]
with st.container(key="demo_hundred", horizontal=True, horizontal_alignment="center", vertical_alignment="center", gap="large"):
    theme.matrix(n)
    with st.container(key="demo_sample_result", width="content", gap=None):
        st.markdown(f":gray[{name} · 실제 스킵률 {rate}]", text_alignment="center")
        st.markdown(f"## 약 {n}개 스킵", text_alignment="center", anchors=False)
        st.markdown(f":gray[100개 중 약 {100 - n}개는 초반에 넘기지 않음]", text_alignment="center")

st.subheader("전체 스킵 중 얼마나 찾아냈을까?", anchor=False, text_alignment="center")
theme.figure(f"전체 스킵 {d['test_skips']}건 중 포착률",
             [("위험 상위 10%", d["recall_value"], d["recall"]), ("무작위 10%", 10.0, "약 10%")], highlight_first=True)
theme.para(f"위험 상위 {d['top_rows']}건에서 {d['top_skips']}건의 스킵을 찾았습니다. "
           f"이 집단 안의 스킵률은 {d['top_rate']}이고, 전체 스킵 중 이 집단이 차지하는 비율은 {d['recall']}입니다.")
theme.sub(f"상위 10%는 예측 점수 순위로 나눴습니다. 임계값 {d['threshold']}은 별도의 이진 판정에만 사용합니다. "
          "개별 영상의 점수나 목록은 제공하지 않습니다.")
theme.jump("순위 평가로 돌아가기 ↑", "#sec-predict", key="predict")
