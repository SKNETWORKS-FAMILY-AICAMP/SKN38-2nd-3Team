"""개요: 보고서 #sec-overview를 옮긴 화면.

글은 Shortform.html(작업본, 2026-12-13 손볼 곳 반영판) 그대로이고, 숫자는 ui.evidence가 근거 파일에서 계산한다.
"""
import pandas as pd
import streamlit as st

from ui import evidence, theme

d = evidence.overview()

st.caption("KuaiRand-1K　/　시청 행동 예측", text_alignment="center")  # 12/14 사용자: '연구' 대신 프로젝트 목표에 맞게 '예측'
st.title("초반에 넘길 영상을 미리 알 수 있을까?", anchor=False, text_alignment="center")
theme.definition("무엇을 예측했고 어떤 결과를 얻었는지 한눈에 정리한 요약입니다.")
# 결과 문단(회색, 줄은 저절로 나뉨. 보고서 .intro p는 680px이나 다른 문단과 같은 글 폭(지금 880px)에 맞춤). '위험 상위 10%의'는 보고서 .keep처럼 줄이 나뉘지 않게 붙임 빈칸
theme.para(f":gray[사용자 {d['users']}명의 시청 기록으로 추천 영상의 스킵 위험을 예측했습니다. "
           f"위험\u00a0상위\u00a010%의 실제 스킵률은 전체 평균의 {d['lift']}배였습니다.]")
theme.jump("데이터 시연 보기 ↓", "#sec-demo", key="demo", button=True)

st.space("small")
with st.container(key="card_summary"):
    st.subheader("초반 스킵률 비교", anchor=False, text_alignment="center")
    st.caption("최종 테스트　·　2022년 5월 6–8일", text_alignment="center")
    theme.metrics([("위험 상위 10%", d["top_rate"], f"{d['top_rows']}건 중 {d['top_skips']}건"),
                   ("전체 평균", d["all_rate"], f"{d['test_rows']}건 중 {d['test_skips']}건"),
                   ("전체 평균 대비", f"{d['lift']}배", "상위 10% 스킵률 ÷ 전체 스킵률")], accent_first=True)
    st.divider(gap="small")
    st.altair_chart(theme.bars([("위험 상위 10%", d["top_rate_value"], d["top_rate"]),
                                ("전체 평균", d["all_rate_value"], d["all_rate"])]),
                    width="stretch", alt="두 집단의 실제 스킵률")

st.subheader("분석 과정", anchor=False, text_alignment="center")
with st.container(key="steps_overview"):
    steps = [("시청 기록 정리", f"영상 길이와 재생시간이 모두 양수인 일반 추천 기록 {d['eligible']}건을 선별했습니다."),
             ("스킵 위험 예측", f"추천 시점에 알 수 있는 영상 정보와 이전 시청 이력 등 {d['inputs']}개 항목으로 위험 점수를 매겼습니다."),
             ("새 기간에서 검증", f"학습에 쓰지 않은 마지막 3일의 영상 {d['test_rows']}건으로 순위와 판정 성능을 평가했습니다.")]
    for i, (col, (title, text)) in enumerate(zip(st.columns(3, gap="large"), steps), start=1):
        with col:
            st.caption(f"{i:02d}", text_alignment="center")
            st.markdown(f"**{title}**", text_alignment="center")
            st.markdown(f":gray[{text}]", text_alignment="center")

theme.note("초반 스킵 기준", "재생시간이 3초와 영상 길이 중 더 짧은 값보다 작은 경우입니다. "
           "3초 미만 영상도 끝까지 봤다면 스킵에서 제외합니다.", key="skip_rule")

folds = st.container(key="folds_overview", gap=None)
with folds.expander("3초 기준의 근거와 다른 기준의 결과"):
    theme.fpara("Pan 등은 콰이쇼우 추천 시스템 연구에서 3초 미만 시청을 부정 피드백으로 분류했습니다. "
                "같은 서비스의 KuaiRand 기록에 이 기준을 적용했습니다.")
    paper = pd.DataFrame({
        "논문 분류": ["GVV · 훑어보기 (Glance Video Viewing)", "EVV · 몰입 시청 (Engaged Video Viewing)",
                  "FVV · 집중 시청 (Focused Video Viewing)"],
        "시청 기준": ["3초 미만 시청", "같은 영상 시청자 50%보다 오래 봄", "같은 영상 시청자 60%보다 오래 봄"],
        "해석": ["부정 피드백 → 이번 분석의 초반 스킵", "긍정 피드백", "더 강한 긍정 피드백"],
    }).set_index("논문 분류")
    theme.table(paper)
    theme.fsub("논문의 시청 분류는 공개 자료 기준이며, 이 프로젝트에서 따로 검증하지 않았습니다.")
    s = d["sens"]
    theme.fpara(f"기준별 스킵률은 2초에서 {s[2]}, 3초에서 {s[3]}, 5초에서 {s[5]}였습니다. "
                "2초와 5초는 민감도 확인에만 사용했습니다.")
    theme.fsub(f"4월 22일–5월 8일 일반 추천 원본 중 영상 길이 5초 이상, 재생시간이 양수인 {d['sens_rows']}행 기준입니다. "
               "중복 제거 전이라 최종 테스트 집단과 다릅니다.")
    st.markdown("[참고 논문 보기 ↓](#sources)", text_alignment="center")  # 보고서처럼 가운데(12/13)

with folds.expander("학습과 검증에 사용한 기간"):
    theme.fpara("4월 8–21일 기록으로 이전 시청 이력을 채웠습니다. "
                "4월 22일–5월 8일 기록은 날짜 순서대로 나누어 과거 데이터로 학습하고 이후 날짜로 평가했습니다.")
    split = pd.DataFrame(d["splits"]).set_index("구간(UTC+8)")
    theme.table(split, num=("유효 영상", "초반 스킵", "비율"), wide=True)  # 보고서 .t51
    theme.fpara(f"최종 테스트에서 초반에 넘긴 영상은 {d['test_skips']}건, 넘기지 않은 영상은 {d['test_keeps']}건입니다.")
