"""순위 평가: 보고서 #sec-predict를 옮긴 화면.

글은 Shortform.html(작업본, 2026-12-13 손볼 곳 반영판) 그대로이고, 숫자와 표는 ui.evidence가 근거 파일에서 계산한다.
기간 글, 라벨 식, 추론 검증의 512건·3.3e-16은 근거 JSON에 없어 학습 결과서(training_report.md 79·100줄)의 값을 그대로 적었다.
마크다운에서 물결표 두 개는 취소선이 되므로 기간의 ~는 \\~로 적는다.
"""
import streamlit as st

from ui import evidence, theme

d = evidence.ranking()

theme.heading("03　/　순위 평가", "스킵 위험 순위는 얼마나 정확했을까?",
              define="고른 모델을 학습에 쓰지 않은 마지막 기간에 한 번 적용해, 스킵 위험 순위와 판정이 얼마나 맞았는지 확인합니다.")
theme.para(f"{d['chosen']}은 HGB, Random Forest, 로지스틱 회귀, MLP 두 개 평균의 네 점수를 로지스틱 회귀로 결합합니다. "
           f"비교 모델인 {d['cmp']}는 입력 정보 {d['cmp_inputs']}개를 사용합니다.")
st.space("small")
theme.metrics([("제출 모델 AP", d["ap"], f"기준 AP {d['base_ap']}"),
               ("상위 10%의 스킵률", d["top_rate"], f"{d['top_skips']} ÷ {d['top_rows']}"),
               ("전체 스킵 중 포착률", d["recall"], f"{d['top_skips']} ÷ {d['test_skips']}")])
st.space("small")
theme.pair([("순위 품질 · AP", [(d["chosen"], d["ap_value"], d["ap"]), ("상수 점수", d["base_ap_value"], d["base_ap"])], True),
            ("실제 스킵률", [("위험 상위 10%", d["top_rate_value"], d["top_rate"]),
                         ("전체 평균", d["all_rate_value"], d["all_rate"])], True)])
theme.para(f"전체 스킵 약 {d['one_in']}건 중 1건이 위험 상위 10% 안에 있었습니다. "
           f"무작위로 10%를 선택할 때보다 약 {d['vs_random']}배 많이 찾은 셈입니다.")

folds = st.container(key="folds_predict", gap=None)
with folds.expander(f"최종 테스트 후보 {d['n_test_rows']}개 비교"):
    theme.table(d["test_table"], num=("AP", "Macro F1", "상위 10% 실제 스킵률"), pick=d["pick_name"], wide=True)  # 보고서 .t20
    theme.fpara(f"테스트에서 AP가 가장 높은 후보는 {d['best_ap']}, Macro F1이 가장 높은 후보는 {d['best_f1']}입니다. "
                f"제출 모델은 개발 구간에서 미리 고른 {d['chosen']}이며, 테스트 점수로 후보를 다시 고르지 않았습니다.")

with folds.expander(f"임계값으로 판정한 결과 · Macro F1 {d['macro_f1']}"):
    theme.fpara(f"점수가 임계값 {d['threshold']}(반올림 전 {d['threshold_raw']}) 이상이면 초반 스킵으로 판정합니다. "
                f"임계값은 5/5 오후 {d['threshold_rows']}건에서 Macro F1이 가장 높은 값으로 정했습니다. "
                f"상수 점수의 Macro F1은 {d['base_f1']}입니다.")
    theme.table(d["matrix"], num=tuple(d["matrix"].columns))
    theme.fpara(f"정밀도는 {d['precision']}, 재현율은 {d['recall_th']}입니다. "
                "임계값으로 나눈 판정이므로 점수 순위로 나눈 상위 10% 스킵률과 분모가 다릅니다.")

with folds.expander("평가 조건과 저장한 모델의 검증"):
    # 한 줄 문단 묶음 → '항목 | 내용' 두 칸 목록
    theme.kv([("평가 데이터", f"일반 추천 · 2022년 5월 6~8일 · 길이와 재생시간이 모두 양수인 중복 제거 영상 {d['test_rows']}건"),
              ("시간순 분할", "4/22~5/2 학습 → 5/3~5/5 검증 → 5/6~5/8 테스트"),
              ("초반 스킵 라벨", "play_time_ms < min(3000, duration_ms)"),
              ("표본", f"최종 학습 표본 {d['train_rows']}건 · 스태킹 결합 조정 5/5 오전 {d['stack_rows']}건 · "
                     f"임계값 조정 5/5 오후 {d['threshold_rows']}건"),
              ("테스트 기간", "5/6~5/8 데이터는 이전 프로젝트에서도 쓴 벤치마크이며, 이번에는 후보를 고정한 뒤 열었습니다."),
              ("점수의 뜻", "점수는 확률로 보정한 값이 아닙니다. 확률로 표시하려면 다른 기간에서 보정을 따로 검증해야 합니다.")])
    st.markdown("#### 저장한 모델의 추론 검증", text_alignment="center", anchors=False)
    theme.kv([("다시 불러온 점수", "모델 파일을 학습 과정과 분리해 다시 불러, 테스트에서 가져온 입력 512건에 점수를 매겼습니다. "
                               "점수의 최대 절대 차이는 3.3e-16이었고 분류 결과가 일치했습니다."),
              ("임계값 경계", f"임계값 직전·같음·직후 점수의 판정은 각각 {d['boundary']}이었습니다."),
              ("예외 입력", f"과거 이력이 없는 입력과 학습에서 보지 않은 태그에도 점수를 반환했고, 잘못된 값·누락·빈 배치 {d['rejected']}개는 오류로 반환했습니다.")])
    st.markdown("#### 다음 검증 단계", text_alignment="center", anchors=False)
    theme.fpara("새 기간과 신규 사용자에서 같은 기준으로 성능을 확인한 뒤, "
                "추천 순서를 바꾸는 적용은 대조군 실험으로 초반 스킵 비율과 세션 유지율을 평가합니다.")
