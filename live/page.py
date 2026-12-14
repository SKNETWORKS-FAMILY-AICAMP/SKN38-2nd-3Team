"""실시간 쇼츠 시연(주소 /?view=live): 유튜브 영상을 보며 Stack + B7 모델이 다음 영상마다 스킵 위험을 계산하는 화면.

화면(web/)이 보낸 입력 한 건을 src/best_model.py의 load_model·predict_records로 계산해 돌려준다. 모델 파일은 models/best_model.joblib이다.
- 처음에는 단독 Streamlit 앱으로 만든 시연을 보고서 앱에 합쳤다. 계산(evaluate)과 주고받기(reply/request)는 그때와 같다.
- 보고서는 밝은 테마라 이 쪽에만 어두운 바탕 CSS를 씌우고, 맨 위에 SkipCast 로고와 보고서로 돌아가는 링크를 붙였다.
- src/modeling.py가 `from preprocess import ...`처럼 맨 위 이름으로 서로 부르므로 src/ 폴더를 sys.path에 넣는다.
- 모델 입력은 Streamlit 서버로 보내고, 시청 기록·선호 목록은 브라우저 탭 저장소에 둔다. 영상 재생에는 YouTube 연결이 필요하다.
"""
import base64
import sys
from pathlib import Path

import streamlit as st
from streamlit.components.v1 import declare_component

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
SRC = REPO / "src"   # 추론 코드는 제출한 것 하나만 쓴다
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from best_model import input_columns, load_model, predict_records  # noqa: E402

DARK_ICON = base64.b64encode((ROOT.parent / "assets" / "skipcast_dark.svg").read_bytes()).decode("ascii")

CSS = """<style>
header[data-testid="stHeader"]{display:none}
.stApp,[data-testid="stMain"]{background:#101113}
.block-container{padding:0 1rem 0!important;max-width:none!important}
.lv-head{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:14px 4px 12px;
 font-family:-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Malgun Gothic',sans-serif}
.lv-brand{display:flex;align-items:center;gap:9px;min-height:36px;border-radius:6px;text-decoration:none!important}
.lv-brand:before{content:'';flex:none;width:30px;height:30px;background:url("data:image/svg+xml;base64,%(logo)s") center/contain no-repeat}
.lv-brand b{font-size:1.12rem;font-weight:800;letter-spacing:-.02em;line-height:1}.lv-s{color:#eef5ff}.lv-c{color:#70b7ff}
.lv-brand:focus-visible{outline:2px solid #70b7ff;outline-offset:4px}
.lv-back{color:#c9d1d9!important;font-size:.9rem;text-decoration:none!important}.lv-back:hover{color:#fff!important}
</style>""".replace("%(logo)s", DARK_ICON)


@st.cache_resource
def get_model():
    return load_model(REPO / "models" / "best_model.joblib")


def evaluate(model, request):
    row = {key: request["input"].get(key) for key in input_columns(model)}
    row["tab"] = 1
    result = predict_records(model, [row])[0]
    smooth = {}
    for kind, weight in (("user", 20), ("session", 10)):
        n = row[kind + "_past_n"]
        rate = row[kind + "_past_skip_rate"] or 0
        smooth[kind + "_skip_smoothed"] = (rate*n + weight*model["prior"])/(n+weight)
    return dict(result, smoothed=smooth, tab=1, method=model["method"], group=model["group"])


def render() -> None:
    st.set_page_config(page_title="SkipCast · 실시간 쇼츠 시연")  # 탭 제목(app.py의 보고서 제목을 이 쪽에서만 바꿈)
    st.html(CSS + '<div class="lv-head"><a class="lv-brand" href="./" target="_self" aria-label="SkipCast 보고서로">'
            '<b><span class="lv-s">Skip</span><span class="lv-c">Cast</span></b></a>'
            '<a class="lv-back" href="./" target="_self">← 숏폼 시청 행동 분석 보고서</a></div>')
    viewer = declare_component("shorts_viewer", path=ROOT / "web")
    model = get_model()
    previous = st.session_state.get("reply", {})
    request = viewer(key="player", reply=previous, info={
        "threshold": model["threshold"], "method": model["method"], "group": model["group"]
    }, default=None)
    if request and request.get("id") != previous.get("id"):
        try:
            response = evaluate(model, request)
        except (ValueError, KeyError, TypeError, OverflowError):
            response = {"error": "입력값을 확인할 수 없습니다."}
        st.session_state.reply = {"id": request["id"], "result": response}
        st.rerun()
