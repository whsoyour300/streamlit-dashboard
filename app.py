"""상담 품질평가 대시보드.  실행: streamlit run app.py"""
import html

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from qa.data import GRADES, ITEMS, load
from qa.rules import TAG_NAME, TAGS, TEXT_COLS, highlight
from qa.style import BLUE, GRADE_COLOR, INK, MUTE, QUIET, RED, TEAL, inject_css, insight, kpi, section

st.set_page_config(page_title="상담 품질평가 대시보드", page_icon=":material/fact_check:", layout="wide")
inject_css()
df = load()
ITEM_NAME = {c: n for c, n, _ in ITEMS}
ITEM_MAX = {c: m for c, _, m in ITEMS}
SRC_COLOR = {"call_summary": BLUE, "evaluator_comment": TEAL, "agent_opinion": "#F2B33D"}

# ---------------- 사이드바: 필터 ----------------
FILTER_KEYS = ["f_date", "f_team", "f_eval", "f_cat", "f_ch"]
dmin, dmax = df.eval_date.min().date(), df.eval_date.max().date()


def reset_filters():
    for k in FILTER_KEYS:
        st.session_state.pop(k, None)


with st.sidebar:
    st.markdown('<div class="side-title">필터</div><div class="side-sub">선택한 조건이 모든 탭에 적용됩니다</div>', unsafe_allow_html=True)
    period = st.date_input("평가 기간", (dmin, dmax), min_value=dmin, max_value=dmax, key="f_date", format="YYYY-MM-DD")
    teams = st.multiselect("팀", sorted(df.team.unique()), key="f_team", placeholder="전체")
    evals = st.multiselect("평가자", sorted(df.evaluator_id.unique()), key="f_eval", placeholder="전체")
    cats = st.multiselect("문의유형", sorted(df.ticket_category.unique()), key="f_cat", placeholder="전체")
    chans = st.multiselect("상담채널", sorted(df.contact_channel.unique()), key="f_ch", placeholder="전체")
    st.button("필터 초기화", on_click=reset_filters, icon=":material/restart_alt:", width="stretch")

start, end = (period if isinstance(period, tuple) and len(period) == 2 else (dmin, dmax))
mask = df.eval_date.dt.date.between(start, end)
for col, sel in [("team", teams), ("evaluator_id", evals), ("ticket_category", cats), ("contact_channel", chans)]:
    if sel:
        mask &= df[col].isin(sel)
f = df[mask]

with st.sidebar:
    st.caption(f"적용 결과: {len(f):,}건 / 전체 {len(df):,}건")

# ---------------- 헤더 + KPI ----------------
st.markdown('<div class="page-title">상담 품질평가 대시보드</div>', unsafe_allow_html=True)
st.markdown(
    f'<div class="page-sub">{start:%Y.%m.%d} ~ {end:%Y.%m.%d} · 평가 {len(f):,}건 · 점수 5개 항목과 글 3종(상담 요약, 평가 코멘트, 상담원 의견)을 함께 봅니다</div>',
    unsafe_allow_html=True,
)
if f.empty:
    st.info("조건에 맞는 평가가 없습니다. 왼쪽 필터를 넓혀 보세요.", icon=":material/filter_alt_off:")
    st.stop()

avg, avg_all = f.total_score.mean(), df.total_score.mean()
k = st.columns(5)
with k[0]:
    kpi("평가 건수", f"{len(f):,}건", f"상담원 {f.agent_id.nunique()}명 · 평가자 {f.evaluator_id.nunique()}명")
with k[1]:
    diff = avg - avg_all
    kpi("평균 총점", f"{avg:.1f}점", "전체 평균과 같음" if abs(diff) < 0.05 else f"전체 평균 대비 {diff:+.1f}점", "base")
with k[2]:
    kpi("A등급 비율", f"{(f.grade == 'A').mean():.0%}", f"90점 이상 {int((f.grade == 'A').sum())}건", "good")
with k[3]:
    kpi("코칭 대상 (D등급)", f"{(f.grade == 'D').mean():.0%}", f"60점 미만 {int((f.grade == 'D').sum())}건", "alert")
with k[4]:
    kpi("이의제기", f"{int(f.is_appeal.sum())}건", f"점수·코멘트 불일치 {int(f.mismatch.sum())}건", "alert")

st.write("")
tab1, tab2, tab3, tab4 = st.tabs([
    ":material/monitoring: 개요", ":material/groups: 팀 · 평가자", ":material/chat: 텍스트 분석", ":material/search: 상세 조회",
])

# ---------------- 탭 1: 개요 ----------------
with tab1:
    c1, c2 = st.columns([1.7, 1], gap="large")
    with c1:
        section("월별 평균 총점과 평가 건수", "선: 평균 총점(왼쪽 축) · 막대: 평가 건수(오른쪽 축)")
        mon = f.groupby("month").agg(avg=("total_score", "mean"), n=("eval_id", "size")).reset_index()
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_bar(x=mon.month, y=mon.n, name="평가 건수", marker_color="#E6E9F4", secondary_y=True,
                    hovertemplate="%{x|%Y년 %m월}<br>%{y}건<extra></extra>")
        fig.add_scatter(x=mon.month, y=mon.avg, name="평균 총점", mode="lines+markers", line=dict(color=BLUE, width=3),
                        marker=dict(size=7), hovertemplate="%{x|%Y년 %m월}<br>평균 %{y:.1f}점<extra></extra>", secondary_y=False)
        fig.update_yaxes(range=[60, 90], title=None, secondary_y=False)
        fig.update_yaxes(showgrid=False, title=None, range=[0, max(mon.n.max() * 2.5, 1)], secondary_y=True)
        fig.update_xaxes(tickformat="%y.%m", dtick="M1")
        fig.update_layout(height=320, showlegend=False)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    with c2:
        section("등급 분포", "A 90점 이상 · B 75 · C 60 · D 60점 미만")
        g = f.grade.value_counts().reindex(GRADES, fill_value=0)
        fig = go.Figure(go.Bar(
            y=[f"{x}등급" for x in GRADES], x=g.values, orientation="h", marker_color=[GRADE_COLOR[x] for x in GRADES],
            text=[f"{v}건 · {v / len(f):.0%}" for v in g.values], textposition="outside", cliponaxis=False,
            hovertemplate="%{y}: %{x}건<extra></extra>"))
        fig.update_yaxes(autorange="reversed", showgrid=False)
        fig.update_xaxes(visible=False, range=[0, g.max() * 1.35])
        fig.update_layout(height=320)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    c1, c2 = st.columns([1, 1], gap="large")
    with c1:
        section("항목별 달성률", "항목 평균 ÷ 만점. 빨간 막대가 가장 약한 항목입니다")
        rate = {c: f[c].mean() / ITEM_MAX[c] for c in ITEM_NAME}
        low = min(rate, key=rate.get)
        bars = "".join(
            f'<div class="scorebar"><span>{ITEM_NAME[c]}</span><div class="t"><div class="f" style="width:{r * 100:.1f}%;background:{RED if c == low else BLUE}"></div></div>'
            f'<b>{r:.0%}</b></div>' for c, r in sorted(rate.items(), key=lambda x: x[1])
        )
        st.markdown(bars, unsafe_allow_html=True)
        insight(f"가장 약한 항목은 <b>{ITEM_NAME[low]}</b>입니다 (평균 {f[low].mean():.1f} / {ITEM_MAX[low]}점).")
    with c2:
        section("문의유형별 평균 총점", "점선은 현재 필터의 전체 평균. 값은 왼쪽 라벨에 표시")
        cat = f.groupby("ticket_category").agg(avg=("total_score", "mean"), n=("eval_id", "size")).sort_values("avg").reset_index()
        # 값을 막대 끝이 아닌 y축 라벨에 넣어, 평균 점선이 숫자와 겹치지 않게 한다
        labels = [f"{c}  <b>{a:.1f}점</b> <span style='color:{MUTE}'>({n}건)</span>" for c, a, n in zip(cat.ticket_category, cat.avg, cat.n)]
        fig = go.Figure(go.Bar(
            y=labels, x=cat.avg, orientation="h", marker_color=[RED if i == 0 else QUIET for i in range(len(cat))],
            customdata=cat.ticket_category, hovertemplate="%{customdata}: %{x:.1f}점<extra></extra>"))
        fig.add_vline(x=avg, line_dash="dot", line_color=INK, line_width=1.5,
                      annotation_text=f"평균 {avg:.1f}", annotation_position="top", annotation_font=dict(size=12, color=INK))
        fig.update_xaxes(range=[50, 90], showgrid=False)
        fig.update_yaxes(showgrid=False, ticks="", ticklabelstandoff=6)
        fig.update_layout(height=270, margin=dict(t=28))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

# ---------------- 탭 2: 팀 · 평가자 ----------------
with tab2:
    c1, c2 = st.columns([1, 1.3], gap="large")
    with c1:
        section("팀별 평균 총점", "괄호는 평가 건수")
        tm = f.groupby("team").agg(avg=("total_score", "mean"), n=("eval_id", "size")).sort_values("avg").reset_index()
        fig = go.Figure(go.Bar(
            y=tm.team, x=tm.avg, orientation="h", marker_color=BLUE,
            text=[f"{a:.1f}점 ({n})" for a, n in zip(tm.avg, tm.n)], textposition="outside", cliponaxis=False,
            hovertemplate="%{y}: %{x:.1f}점<extra></extra>"))
        fig.update_xaxes(range=[50, 95], showgrid=False)
        fig.update_layout(height=300)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    with c2:
        section("팀 × 항목 달성률", "색이 진할수록 높음. 팀마다 약한 항목이 다릅니다")
        hm = f.groupby("team")[list(ITEM_NAME)].mean()
        hm = (hm / pd.Series(ITEM_MAX)).rename(columns=ITEM_NAME)
        fig = px.imshow(hm, text_auto=".0%", color_continuous_scale=["#F4F6FB", "#9AA6F0", BLUE], zmin=0.5, zmax=1, aspect="auto")
        fig.update_layout(height=300, coloraxis_showscale=False)
        fig.update_xaxes(side="top", title=None)
        fig.update_yaxes(title=None)
        fig.update_traces(hovertemplate="%{y} · %{x}: %{z:.0%}<extra></extra>")
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    section("평가자별 총점 분포", "상자: 가운데 50% · 선: 중앙값 · 점: 평균. 같은 상담이라도 평가자에 따라 점수가 달라질 수 있습니다")
    ev = f.groupby("evaluator_id").total_score.agg(["mean", "size"])
    gap = (ev["mean"] - f.total_score.mean())
    top = gap.idxmax()
    fig = go.Figure()
    for e in sorted(f.evaluator_id.unique()):
        s = f.loc[f.evaluator_id == e, "total_score"]
        color = RED if (e == top and gap[top] >= 2) else BLUE
        fig.add_box(y=s, name=f"{e} ({len(s)}건)", marker_color=color, boxmean=True, boxpoints=False, line_width=1.6)
    fig.update_layout(height=320, showlegend=False)
    fig.update_yaxes(title="총점")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    if gap[top] >= 2:
        insight(f"<b>{top}</b>의 평균은 {ev.loc[top, 'mean']:.1f}점으로 현재 필터 평균보다 <b>{gap[top]:+.1f}점</b> 높습니다. "
                "평가 기준 보정(캘리브레이션)이 필요한지 확인해 보세요.", warn=True)
    else:
        insight("평가자 간 평균 차이가 2점 미만입니다.")

# ---------------- 탭 3: 텍스트 분석 ----------------
with tab3:
    insight("글 컬럼 3종에 <b>규칙 사전</b>(정규식)을 적용해 태그(0/1)를 만들었습니다. 태그가 생기면 숫자처럼 세고, 나누고, 점수와 비교할 수 있습니다. "
            "규칙은 <code>qa/rules.py</code>와 엑셀의 '텍스트코딩사전' 시트에 있습니다.")
    c1, c2 = st.columns([1, 1], gap="large")
    with c1:
        section("태그 빈도", "막대 색은 태그를 뽑은 글 컬럼")
        tf = pd.DataFrame([(TAG_NAME[t], TEXT_COLS[c], c, int(f[t].sum())) for t, _, c, _, _ in TAGS], columns=["tag", "src", "col", "n"])
        tf = tf.sort_values("n")
        fig = go.Figure(go.Bar(
            y=tf.tag, x=tf.n, orientation="h", marker_color=[SRC_COLOR[c] for c in tf.col],
            text=[f"{n}건 · {n / len(f):.0%}" for n in tf.n], textposition="outside", cliponaxis=False,
            customdata=tf.src, hovertemplate="%{y} (%{customdata})<br>%{x}건<extra></extra>"))
        fig.update_xaxes(visible=False, range=[0, max(tf.n.max(), 1) * 1.3])
        fig.update_layout(height=380)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.markdown(" ".join(f'<span class="chip" style="background:{SRC_COLOR[c]};color:#fff">{n}</span>' for c, n in TEXT_COLS.items()), unsafe_allow_html=True)
    with c2:
        section("태그별 점수 비교", "태그가 있는 평가와 없는 평가의 관련 점수 평균")
        options = [t for t, *_ , s in TAGS if s]
        tag = st.selectbox("태그 선택", options, format_func=lambda t: TAG_NAME[t], index=options.index("TAG_EMPATHY_NG"), key="tag_cmp")
        score_col = next(s for t, *_, s in TAGS if t == tag)
        mx = 100 if score_col == "total_score" else ITEM_MAX[score_col]
        label = "총점" if score_col == "total_score" else ITEM_NAME[score_col]
        on, off = f[f[tag] == 1], f[f[tag] == 0]
        if on.empty:
            st.info("현재 필터에는 이 태그가 붙은 평가가 없습니다.")
        else:
            fig = go.Figure(go.Bar(
                x=[f"{TAG_NAME[tag]} 있음 ({len(on)}건)", f"없음 ({len(off)}건)"], y=[on[score_col].mean(), off[score_col].mean()],
                marker_color=[RED, QUIET], text=[f"{on[score_col].mean():.1f}점", f"{off[score_col].mean():.1f}점"], textposition="outside",
                cliponaxis=False, hovertemplate="%{x}<br>평균 %{y:.1f}점<extra></extra>"))
            fig.update_yaxes(range=[0, mx * 1.12], title=f"{label} 평균 (만점 {mx})")
            fig.update_layout(height=300, bargap=0.5)
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            d = on[score_col].mean() - off[score_col].mean()
            insight(f"<b>{TAG_NAME[tag]}</b> 태그가 있는 평가는 {label} 평균이 <b>{d:+.1f}점</b> 차이 납니다.", warn=d < 0)

    st.divider()
    c1, c2 = st.columns([1, 1], gap="large")
    with c1:
        section("글에만 있는 신호: 해지 언급과 실제 해지", "상담 요약의 해지 언급 태그 × 고객 표의 해지 여부 (평가 → 티켓 → 고객 조인)")
        base = f[f.ticket_category != "해지"]
        if base.empty:
            st.info("해지 외 문의유형이 필터에 없습니다.")
        else:
            cr = base.groupby("TAG_CHURN_INTENT").is_churned.agg(["mean", "size"]).reindex([1, 0])
            fig = go.Figure(go.Bar(
                x=[f"해지 언급 있음 ({int(cr.loc[1, 'size']) if 1 in cr.index and pd.notna(cr.loc[1, 'size']) else 0}명)", f"언급 없음 ({int(cr.loc[0, 'size']) if pd.notna(cr.loc[0, 'size']) else 0}명)"],
                y=cr["mean"].fillna(0).values, marker_color=[RED, QUIET],
                text=[f"{v:.1%}" if pd.notna(v) else "-" for v in cr["mean"]], textposition="outside", cliponaxis=False,
                hovertemplate="%{x}<br>이후 해지율 %{y:.1%}<extra></extra>"))
            fig.update_yaxes(tickformat=".0%", range=[0, max(cr["mean"].fillna(0).max() * 1.25, 0.1)], title="이후 실제 해지율")
            fig.update_layout(height=300, bargap=0.5)
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            in_cat = f[(f.ticket_category == "해지") & (f.TAG_CHURN_INTENT == 1)]
            note = f" 해지 문의 상담({len(in_cat)}건)은 '타사 이동'이 문의 주제 자체라 신호가 아니므로 뺐습니다 (해지율 {in_cat.is_churned.mean():.1%})." if len(in_cat) else ""
            insight("점수 컬럼에는 없고 글에만 있는 정보입니다." + note)
    with c2:
        section("점수와 어긋나는 코멘트", "칭찬('매우 우수', '모범 사례')인데 85점 미만, 혹평('전반적으로 미흡')인데 85점 이상")
        mm = f[f.mismatch].sort_values("total_score")[["eval_id", "evaluator_id", "total_score", "grade", "evaluator_comment"]]
        st.dataframe(
            mm, hide_index=True, width="stretch", height=300,
            column_config={
                "eval_id": "평가ID", "evaluator_id": "평가자",
                "total_score": st.column_config.ProgressColumn("총점", min_value=0, max_value=100, format="%d"),
                "grade": "등급", "evaluator_comment": st.column_config.TextColumn("평가 코멘트", width="large"),
            },
        )
        st.caption(f"{len(mm)}건 · 재검토 목록으로 활용하세요.")

# ---------------- 탭 4: 상세 조회 ----------------
with tab4:
    c1, c2, c3 = st.columns([1.4, 1.4, 1])
    q = c1.text_input("글 검색", placeholder="예: 위약금, 이관, 욕설", key="q")
    want = c2.multiselect("태그 포함", [t for t, *_ in TAGS], format_func=TAG_NAME.get, key="want", placeholder="태그를 고르면 모두 포함한 건만")
    gsel = c3.pills("등급", GRADES, selection_mode="multi", key="gsel")

    v = f.copy()
    if q:
        hit = pd.Series(False, index=v.index)
        for col in TEXT_COLS:
            hit |= v[col].fillna("").str.contains(q, regex=False)
        v = v[hit]
    for t in want:
        v = v[v[t] == 1]
    if gsel:
        v = v[v.grade.isin(gsel)]
    tag_cols = [t for t, *_ in TAGS]
    v = v.assign(tags=v[tag_cols].apply(lambda r: [TAG_NAME[t] for t in tag_cols if r[t]], axis=1))

    left, right = st.columns([1.6, 1], gap="large")
    with left:
        section(f"평가 목록 {len(v):,}건", "행을 클릭하면 오른쪽에 평가표가 열립니다")
        show = v[["eval_id", "team", "ticket_category", "total_score", "grade", "tags"]]
        event = st.dataframe(
            show, hide_index=True, width="stretch", height=520, on_select="rerun", selection_mode="single-row", key="grid",
            column_config={
                "eval_id": "평가ID", "team": st.column_config.TextColumn("팀", width="small"),
                "ticket_category": st.column_config.TextColumn("유형", width="small"),
                "total_score": st.column_config.ProgressColumn("총점", min_value=0, max_value=100, format="%d"),
                "grade": st.column_config.TextColumn("등급", width="small"), "tags": st.column_config.ListColumn("태그", width="large"),
            },
        )
        st.download_button("현재 목록 CSV 내려받기", v.drop(columns=["tags"]).to_csv(index=False).encode("utf-8-sig"),
                           file_name="qa_evaluations_filtered.csv", mime="text/csv", icon=":material/download:")
    with right:
        rows = event.selection.rows if event else []
        if v.empty:
            st.info("조건에 맞는 평가가 없습니다.")
        else:
            r = v.iloc[rows[0]] if rows else v.iloc[0]
            if not rows:
                st.caption("선택한 행이 없어 첫 번째 평가를 보여줍니다.")
            with st.container(border=True):
                st.markdown(
                    f'<div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px;flex-wrap:wrap">'
                    f'<span class="sec-h" style="font-size:20px">{html.escape(r.eval_id)}</span>'
                    f'<span class="chip" style="background:{GRADE_COLOR[r.grade]};color:#fff;font-size:14px">{r.grade}등급 · {r.total_score}점</span></div>'
                    f'<div class="sec-p">{r.eval_date:%Y-%m-%d} · {html.escape(r.team)} · {html.escape(r.agent_id)} · 평가자 {html.escape(r.evaluator_id)} · '
                    f'{html.escape(r.contact_channel)} · {html.escape(r.ticket_category)}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown("".join(
                    f'<div class="scorebar"><span>{n}</span><div class="t"><div class="f" style="width:{r[c] / m * 100:.0f}%;background:{RED if r[c] / m < 0.7 else BLUE}"></div></div>'
                    f'<b>{r[c]}/{m}</b></div>' for c, n, m in ITEMS), unsafe_allow_html=True)
                who = {"call_summary": "상담원 · 상담 직후", "evaluator_comment": "평가자 · 평가 시", "agent_opinion": "상담원 · 평가 확인 후"}
                st.markdown("".join(
                    f'<div class="memo"><span class="who">{TEXT_COLS[c]} · {who[c]}</span>{highlight(r[c], c)}</div>' for c in TEXT_COLS),
                    unsafe_allow_html=True)
                tags_html = "".join(f'<span class="chip on">{html.escape(t)}</span>' for t in r.tags) or '<span class="nil">걸린 태그 없음</span>'
                churn = "예" if r.is_churned else "아니오"
                st.markdown(
                    f'<div class="sec-p" style="margin-top:6px">뽑아낸 태그</div>{tags_html}'
                    f'<div class="sec-p" style="margin-top:10px">조인 정보 · 티켓 {html.escape(r.ticket_id)} → 고객 {html.escape(str(r.customer_id))} · '
                    f'요금제 {html.escape(str(r.plan_type))} · 이후 해지 <b>{churn}</b>{" (" + str(r.churn_date) + ")" if r.is_churned else ""}</div>',
                    unsafe_allow_html=True,
                )

st.markdown('<div class="footnote">수업용 가상 데이터 · 평가 600건은 수업 데이터의 support_tickets, customers, agents와 조인됩니다. '
            '데이터 생성: <code>scripts/make_data.py</code></div>', unsafe_allow_html=True)
