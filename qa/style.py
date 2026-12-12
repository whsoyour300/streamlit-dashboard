"""화면 스타일: 색, Plotly 템플릿, CSS, KPI 카드."""
import html

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

INK = "#0F1A3D"
MUTE = "#5B6588"
LINE = "#E3E7F2"
BLUE = "#3B4FD8"
RED = "#E8452C"
TEAL = "#1E9AA0"
QUIET = "#B7BED6"
GRADE_COLOR = {"A": TEAL, "B": BLUE, "C": "#F2B33D", "D": RED}
FONT = "Pretendard, 'Noto Sans KR', system-ui, sans-serif"

pio.templates["qa"] = go.layout.Template(
    layout=dict(
        font=dict(family=FONT, size=13, color=INK),
        colorway=[BLUE, TEAL, "#F2B33D", RED, QUIET],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=16, t=8, b=8),
        xaxis=dict(showgrid=False, linecolor=LINE, ticks="", zeroline=False),
        yaxis=dict(gridcolor="#EEF1F8", zeroline=False, linecolor=LINE),
        hoverlabel=dict(bgcolor="white", bordercolor=LINE, font=dict(family=FONT, color=INK)),
        legend=dict(orientation="h", y=1.08, x=0, title=None),
        bargap=0.35,
    )
)
pio.templates.default = "qa"

CSS = """
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css');
html, body, [class*="css"], .stMarkdown, button, input, textarea { font-family: %(font)s; }
.block-container { padding-top: 2.2rem; max-width: 1320px; }
h1, h2, h3 { letter-spacing: -0.02em; }
.page-title { font-size: 32px; line-height: 1.2; font-weight: 800; margin: 0; color: %(ink)s; }
.page-sub { color: %(mute)s; margin: 4px 0 18px; font-size: 15px; }
.kpi { border: 1px solid %(line)s; border-radius: 10px; padding: 14px 16px 12px; background: #fff; height: 100%%; }
.kpi .lab { font-size: 13px; color: %(mute)s; }
.kpi .val { font-size: 28px; font-weight: 800; color: %(ink)s; line-height: 1.25; font-variant-numeric: tabular-nums; }
.kpi .sub { font-size: 12.5px; color: %(mute)s; }
.kpi.alert { border-top: 3px solid %(red)s; }
.kpi.good { border-top: 3px solid %(teal)s; }
.kpi.base { border-top: 3px solid %(blue)s; }
.sec-h { font-size: 17px; font-weight: 700; margin: 2px 0 2px; color: %(ink)s; }
.sec-p { font-size: 13.5px; color: %(mute)s; margin: 0 0 6px; }
.insight { background: #F4F6FB; border-left: 3px solid %(blue)s; border-radius: 6px; padding: 10px 14px; font-size: 14px; margin: 4px 0 10px; }
.insight.warn { border-left-color: %(red)s; background: #FDF1EE; }
.memo { border: 1px solid %(line)s; border-left: 3px solid #F2B33D; border-radius: 6px; padding: 9px 12px; margin-bottom: 8px; font-size: 14.5px; line-height: 1.8; }
.memo .who { display: block; font-size: 12px; color: %(mute)s; line-height: 1.4; }
.memo mark { background: %(red)s; color: #fff; border-radius: 3px; padding: 1px 5px; }
.memo mark small { font-size: 10.5px; opacity: .85; margin-left: 4px; }
.nil { color: %(mute)s; font-style: italic; }
.chip { display: inline-block; border-radius: 999px; padding: 2px 10px; font-size: 12.5px; font-weight: 600; margin: 0 4px 4px 0; background: #EEF1F8; color: %(ink)s; }
.chip.on { background: %(red)s; color: #fff; }
.scorebar { display: grid; grid-template-columns: 6.5em 1fr 3.6em; gap: 8px; align-items: center; font-size: 13.5px; margin-bottom: 6px; }
.scorebar .t { height: 10px; background: #EEF1F8; border-radius: 5px; overflow: hidden; }
.scorebar .f { height: 100%%; border-radius: 5px; }
.scorebar b { text-align: right; font-variant-numeric: tabular-nums; }
[data-testid="stSidebar"] .side-title { font-size: 18px; font-weight: 800; color: #fff; margin-bottom: 2px; }
[data-testid="stSidebar"] .side-sub { font-size: 13px; color: #A7B0D4; margin-bottom: 12px; }
.stTabs [data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid %(line)s; }
.stTabs [data-baseweb="tab"] { padding: 8px 14px; font-weight: 600; }
.footnote { font-size: 12.5px; color: %(mute)s; margin-top: 28px; }
</style>
""" % dict(font=FONT, ink=INK, mute=MUTE, line=LINE, red=RED, teal=TEAL, blue=BLUE)


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def kpi(label: str, value: str, sub: str = "", tone: str = "base"):
    st.markdown(
        f'<div class="kpi {tone}"><div class="lab">{html.escape(label)}</div>'
        f'<div class="val">{html.escape(value)}</div><div class="sub">{html.escape(sub)}</div></div>',
        unsafe_allow_html=True,
    )


def section(title: str, desc: str = ""):
    st.markdown(f'<div class="sec-h">{html.escape(title)}</div>' + (f'<div class="sec-p">{html.escape(desc)}</div>' if desc else ""), unsafe_allow_html=True)


def insight(text_html: str, warn: bool = False):
    """text_html은 코드에서 만든 고정 문구와 숫자만 넣는다 (사용자 입력 금지)."""
    st.markdown(f'<div class="insight{" warn" if warn else ""}">{text_html}</div>', unsafe_allow_html=True)
