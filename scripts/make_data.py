"""상담 품질평가(QA) 가상 데이터 생성기.

수업 원천 데이터(agents, support_tickets, customers)에서 실제 ticket_id·agent_id를 표본 추출해
평가 600건을 만들고, 대시보드가 쓰는 파일을 data/ 에 저장한다. 시드 고정이라 다시 돌려도 같은 결과.

사용법 (프로젝트 루트에서):
    python scripts/make_data.py                 # 원천: ../data
    python scripts/make_data.py --src 경로
"""
import argparse
import random
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("--src", default=str(ROOT.parent / "data"), help="수업 원천 parquet 폴더")
SRC = Path(ap.parse_args().src)
OUT = ROOT / "data"
OUT.mkdir(exist_ok=True)

rng = np.random.default_rng(20261128)
random.seed(20261128)
N = 600

ag = pd.read_parquet(SRC / "agents.parquet")
tk = pd.read_parquet(SRC / "support_tickets.parquet")
cu = pd.read_parquet(SRC / "customers.parquet")[["customer_id", "plan_type", "monthly_fee", "is_churned", "churn_date"]]

# 완료된 티켓 중 600건 표본 (실제 ticket_id·agent_id 재사용 → 조인 가능)
pool = tk[tk.status == "완료"].merge(ag, on="agent_id").merge(cu, on="customer_id")
df = pool.sample(N, random_state=7).sort_values("created_date").reset_index(drop=True)

# ---------- 숫자: 항목별 점수 (상담원 특성 + 티켓 난이도와 상관) ----------
skill = (df.job_satisfaction - 3.5) * 0.6 + (df.training_hours - 20) / 30 - (df.burnout_score - 3) * 0.4
hard = (df.resolution_hours > 24).astype(int) + df.is_recontact.astype(int)
z = skill.values + rng.normal(0, 0.8, N) - 0.35 * hard.values


def scaled(maxv, base, spread, noise):
    v = base + spread * (z + rng.normal(0, noise, N))
    return np.clip(np.round(v), 0, maxv).astype(int)


df["score_greeting"] = scaled(10, 8.2, 1.0, 0.6)       # 인사·응대 10
df["score_accuracy"] = scaled(30, 23.5, 3.2, 0.9)      # 안내 정확성 30
df["score_empathy"] = scaled(20, 14.5, 2.6, 1.1)       # 공감·경청 20
df["score_resolution"] = scaled(30, 22.0, 3.8, 1.0)    # 문제 해결 30
df["score_compliance"] = np.where(rng.random(N) < 0.07, rng.integers(0, 5, N), rng.integers(8, 11, N))  # 규정준수 10
items = ["score_greeting", "score_accuracy", "score_empathy", "score_resolution", "score_compliance"]
df["total_score"] = df[items].sum(axis=1)
df["grade"] = pd.cut(df.total_score, [-1, 59, 74, 89, 100], labels=["D", "C", "B", "A"]).astype(str)

# 평가 메타
df["eval_id"] = [f"QA{i:05d}" for i in range(1, N + 1)]
df["evaluator_id"] = rng.choice(["EV01", "EV02", "EV03", "EV04", "EV05"], N, p=[.3, .25, .2, .15, .1])
# EV05는 점수를 후하게 주는 평가자 (평가자 편향 실습용)
m = df.evaluator_id == "EV05"
df.loc[m, "score_empathy"] = np.minimum(20, df.loc[m, "score_empathy"] + 3)
df.loc[m, "score_resolution"] = np.minimum(30, df.loc[m, "score_resolution"] + 3)
df["total_score"] = df[items].sum(axis=1)
df["grade"] = pd.cut(df.total_score, [-1, 59, 74, 89, 100], labels=["D", "C", "B", "A"]).astype(str)
df["eval_date"] = (pd.to_datetime(df.created_date) + pd.to_timedelta(rng.integers(2, 15, N), unit="D")).dt.strftime("%Y-%m-%d")

# ---------- 텍스트 1: 상담 내용 요약 (사실 서술, 상담원 작성) ----------
amt = lambda: f"{random.choice([3300, 5500, 8800, 12000, 15400, 22000, 33000]):,}원"
topic = {
    "요금": [lambda: f"{random.choice(['이번달', '지난달', '3월분', '최근 2개월'])} 요금 {amt()} 과다청구 문의",
             lambda: "소액결제 내역 확인 요청", lambda: f"부가서비스 요금 {amt()} 환불 요청",
             lambda: "약정할인 미적용 문의", lambda: "자동이체 출금일 변경 요청"],
    "품질": [lambda: f"{random.choice(['자택', '사무실', '지하주차장', '출퇴근 지하철'])} 데이터 끊김 {random.choice(['일주일째', '3일째', '반복적으로', '저녁마다'])}",
             lambda: "통화 중 끊김 현상 접수", lambda: "5G 신호 약함, LTE로 자주 전환됨", lambda: "와이파이 공유기 재부팅 후에도 속도 저하"],
    "가입변경": [lambda: f"요금제 변경 문의 ({random.choice(['5G스탠다드', 'LTE기본', '5G프리미어'])}로)",
              lambda: "명의변경 서류 안내", lambda: "가족결합 추가 가능 여부 문의", lambda: "번호이동 후 유심 개통 지연"],
    "해지": [lambda: "해지 절차 및 위약금 문의", lambda: f"위약금 {amt()} 금액 확인 요청", lambda: "타사 이동 예정, 해지 일정 문의"],
    "기타": [lambda: "멤버십 포인트 사용처 문의", lambda: "앱 로그인 오류", lambda: "분실 신고 및 일시정지", lambda: "청구서 수령방법 변경"],
}
action_ok = ["안내 완료", "처리 완료", "즉시 조치함", "원격 점검 후 해결", "정정 처리함", "환불 접수 완료"]
action_ng = ["담당부서 이관", "현장 기사 방문 예약", "확인 후 재연락 약속", "고객 추가 서류 제출 대기", "처리 불가 안내"]

summaries = []
churn_signal = []
for r in df.itertuples():
    s = random.choice(topic[r.ticket_category])()
    s += ". " + (random.choice(action_ok) if r.score_resolution >= 20 else random.choice(action_ng))
    # 해지 의사 언급: 실제 이후 해지 고객에서 훨씬 자주 등장 (텍스트에만 있는 신호)
    later_churn = bool(r.is_churned) and r.churn_date is not None and r.churn_date > r.created_date
    p = 0.55 if later_churn else 0.07
    if r.ticket_category == "해지":
        p = max(p, 0.6)
    flag = random.random() < p
    churn_signal.append(flag)
    if flag and r.ticket_category != "해지":
        s += random.choice([". 고객 '계속 이러면 해지하겠다' 언급", ". 타사 이동 고려 중이라 함", ". 해지 의사 표현함", ". 고객 해지 얘기 꺼냄"])
    if r.is_recontact:
        s += random.choice([". 동일 건 재문의", ". 2회차 문의", ". 지난번 안내와 다르다고 항의"])
    if r.resolution_hours > 24 and random.random() < 0.4:
        s += f". 대기 {random.choice([3, 5, 7, 10])}분 이상 불만"
    if random.random() < 0.12:  # 표기 흔들림: 약어·띄어쓰기
        s = s.replace("문의", random.choice(["문의함", "문의 ", "문의ㅇ"])).replace(". ", random.choice([". ", ", ", " / "]))
    summaries.append(s)
df["call_summary"] = summaries

# ---------- 텍스트 2: 평가자 코멘트 (판단·근거, 평가자 작성) ----------
pos = {"score_greeting": "첫인사·끝인사 명확", "score_accuracy": "요금 구조를 정확히 설명", "score_empathy": "고객 감정에 공감 표현 적절",
       "score_resolution": "한 번에 해결하여 재문의 소지 없음", "score_compliance": "본인확인 절차 준수"}
neg = {"score_greeting": ["인사 생략", "말끝 흐림", "응대 톤 딱딱함"],
       "score_accuracy": ["위약금 안내 오류", "요금제 혜택 일부 잘못 안내", "할인 조건 누락"],
       "score_empathy": ["고객 말 자르고 진행", "공감 표현 부족", "불만에 대해 기계적으로 응대", "고객 감정 무시"],
       "score_resolution": ["해결책 제시 없이 종료", "타부서 이관만 하고 후속 안내 없음", "재연락 약속 후 미이행"],
       "score_compliance": ["본인확인 누락", "개인정보 고지 미흡", "녹취 고지 누락"]}
maxv = {"score_greeting": 10, "score_accuracy": 30, "score_empathy": 20, "score_resolution": 30, "score_compliance": 10}

comments = []
for r in df.itertuples():
    u = random.random()
    if u < 0.06:
        comments.append(None); continue
    if u < 0.12:
        comments.append(random.choice(["특이사항 없음", "-", "없음", "양호", ""])); continue
    ratio = {k: getattr(r, k) / maxv[k] for k in maxv}
    weak = [k for k, v in sorted(ratio.items(), key=lambda x: x[1]) if v < 0.7][:2]
    strong = [k for k, v in sorted(ratio.items(), key=lambda x: -x[1]) if v >= 0.9][:1]
    parts = []
    if random.random() < 0.08:  # 점수와 반대되는 코멘트 (점수-텍스트 불일치 실습용)
        parts = [random.choice(["전반적으로 미흡함", "고객 불만 심화시킴"])] if r.total_score >= 85 else [random.choice(["매우 우수한 응대", "모범 사례로 공유 추천"])]
    else:
        parts += [pos[k] for k in strong]
        parts += [random.choice(neg[k]) for k in weak]
        if not parts:
            parts = [random.choice(["무난함", "전반적으로 양호", "표준 응대"])]
    if r.total_score >= 92 and random.random() < 0.4:
        parts.append("우수사례 후보")
    if r.total_score < 60:
        parts.append(random.choice(["코칭 필요", "재교육 대상", "1:1 코칭 권고"]))
    sep = random.choice([". ", ", ", " / "])
    c = sep.join(parts)
    if random.random() < 0.1:
        c += f" (공감 {r.score_empathy}점 반영)"  # 텍스트 안에 숫자가 섞인 경우
    comments.append(c)
df["evaluator_comment"] = comments

# ---------- 텍스트 3: 상담원 의견 (반론·사정, 상담원 작성, 희소) ----------
agent_op = []
for r in df.itertuples():
    p = 0.55 if r.total_score < 70 else 0.12
    if random.random() > p:
        agent_op.append(None); continue
    if r.total_score < 70:
        agent_op.append(random.choice([
            "시스템 장애로 조회가 안 되어 이관할 수밖에 없었음. 재평가 요청합니다",
            "고객이 욕설을 반복해서 공감 표현이 어려웠습니다",
            "당시 대기콜이 많아 빠르게 종료하라는 지시가 있었음",
            "위약금 안내는 공지된 기준대로 했습니다. 기준 확인 부탁드립니다",
            "인정합니다. 다음부터 본인확인 먼저 하겠습니다",
            "평가 기준 이해했습니다",
        ]))
    else:
        agent_op.append(random.choice(["감사합니다", "피드백 반영하겠습니다", "확인했습니다", "넵"]))
df["agent_opinion"] = agent_op
df["is_appeal"] = df.agent_opinion.fillna("").str.contains("재평가|기준 확인")

cols = ["eval_id", "ticket_id", "agent_id", "team", "evaluator_id", "eval_date", "contact_channel", "ticket_category",
        "score_greeting", "score_accuracy", "score_empathy", "score_resolution", "score_compliance", "total_score", "grade",
        "call_summary", "evaluator_comment", "agent_opinion", "is_appeal"]
out = df[cols]
out.to_parquet(OUT / "qa_evaluations.parquet", index=False)

# ---------- 대시보드용 조인 테이블 (평가 600건에 연결된 행만) ----------
tk[tk.ticket_id.isin(out.ticket_id)].to_parquet(OUT / "tickets_qa.parquet", index=False)
linked = tk[tk.ticket_id.isin(out.ticket_id)].customer_id
cu[cu.customer_id.isin(linked)].to_parquet(OUT / "customers_qa.parquet", index=False)  # 이름 등 개인 항목 제외
ag.to_parquet(OUT / "agents.parquet", index=False)

# ---------- 컬럼 정의서 (분석 역할 분류 포함) ----------
D = [
 ("eval_id", "평가ID", "string", "식별자", "QA00001~", "없음", "PK. 1행 = 상담 1건에 대한 평가 1회"),
 ("ticket_id", "티켓ID", "string", "식별자(FK)", "T000003", "없음", "support_tickets 조인키"),
 ("agent_id", "상담원ID", "string", "식별자(FK)", "AG059", "없음", "agents 조인키"),
 ("team", "소속팀", "string", "차원(범주)", "일반/가입팀/요금팀/품질팀/해지방어팀", "없음", "그룹 비교 축"),
 ("evaluator_id", "평가자ID", "string", "차원(범주)", "EV01~EV05", "없음", "평가자 편향 점검 축"),
 ("eval_date", "평가일", "date", "차원(시간)", "2025-01~2026-01", "없음", "상담일 + 2~14일"),
 ("contact_channel", "상담채널", "string", "차원(범주)", "전화/챗봇/앱/이메일", "없음", ""),
 ("ticket_category", "문의유형", "string", "차원(범주)", "요금/품질/가입변경/해지/기타", "없음", ""),
 ("score_greeting", "인사·응대 점수", "int", "측정값(숫자)", "0~10", "없음", "평가표 항목 1"),
 ("score_accuracy", "안내정확성 점수", "int", "측정값(숫자)", "0~30", "없음", "평가표 항목 2"),
 ("score_empathy", "공감·경청 점수", "int", "측정값(숫자)", "0~20", "없음", "평가표 항목 3"),
 ("score_resolution", "문제해결 점수", "int", "측정값(숫자)", "0~30", "없음", "평가표 항목 4"),
 ("score_compliance", "규정준수 점수", "int", "측정값(숫자)", "0~10", "없음", "평가표 항목 5. 0~4점은 치명 위반"),
 ("total_score", "총점", "int", "측정값(파생)", "0~100", "없음", "= 항목 1~5 합계"),
 ("grade", "등급", "string", "차원(파생 범주)", "A≥90 / B≥75 / C≥60 / D<60", "없음", "총점 구간화"),
 ("call_summary", "상담내용 요약", "text", "자유텍스트 · 사실 서술", "\"요금 12,000원 과다청구 문의. 정정 처리함\"", "없음(필수 입력)",
  "작성자: 상담원 / 시점: 상담 직후. 무엇이 있었나. 금액·대기시간 같은 숫자와 '해지 언급'처럼 숫자 컬럼에 없는 신호가 섞여 있음"),
 ("evaluator_comment", "평가 코멘트", "text", "자유텍스트 · 판단/근거", "\"공감 표현 부족, 할인 조건 누락\"", "NULL 6%, 무의미값('-','없음','특이사항 없음','') 6%",
  "작성자: 평가자 / 시점: 평가 시. 왜 그 점수인가. 점수와 어긋나는 코멘트 일부 존재"),
 ("agent_opinion", "상담원 의견", "text", "자유텍스트 · 반론/사정", "\"시스템 장애로 이관할 수밖에 없었음\"", "NULL 약 72% (작성은 선택)",
  "작성자: 상담원 / 시점: 평가 확인 후. 점수에 없는 맥락(시스템 장애, 악성 고객 등)"),
 ("is_appeal", "이의제기 여부", "bool", "측정값(텍스트 파생 플래그)", "True/False", "없음", "agent_opinion에 '재평가|기준 확인' 포함 시 True"),
]
dd = pd.DataFrame(D, columns=["컬럼명", "한글명", "물리타입", "분석 역할", "값 범위/예시", "결측 규칙", "비고"])

# ---------- 텍스트 코딩 사전 (텍스트 → 범주 태그 규칙) ----------
T = [
 ("call_summary", "TAG_CHURN_INTENT", "해지 의사 언급", "해지하겠|해지 의사|해지 얘기|타사 이동", "이후 실제 해지 여부(customers.is_churned)와 비교"),
 ("call_summary", "TAG_REPEAT", "재문의/반복", "재문의|2회차|지난번", "support_tickets.is_recontact와 일치하는지 검증"),
 ("call_summary", "TAG_WAIT", "대기 불만", "대기 \\d+분", "숫자 추출 → wait_min 컬럼"),
 ("call_summary", "NUM_AMOUNT", "언급 금액", "[\\d,]+원", "숫자 추출 → amount_krw 컬럼"),
 ("call_summary", "TAG_HANDOFF", "미해결 이관", "이관|방문 예약|재연락|처리 불가", "score_resolution 저점과 교차"),
 ("evaluator_comment", "TAG_EMPATHY_NG", "공감 부족", "공감 표현 부족|말 자르|기계적|감정 무시", "score_empathy와 교차 → 불일치 탐지"),
 ("evaluator_comment", "TAG_INFO_ERR", "안내 오류", "안내 오류|잘못 안내|누락", "score_accuracy와 교차"),
 ("evaluator_comment", "TAG_COMPLIANCE", "규정 위반", "본인확인 누락|고지 미흡|고지 누락", "score_compliance와 교차"),
 ("evaluator_comment", "TAG_COACHING", "코칭 대상", "코칭|재교육", "grade D와 일치하는지"),
 ("evaluator_comment", "TAG_BEST", "우수사례", "우수사례|모범 사례|매우 우수", "고득점과 일치하는지"),
 ("evaluator_comment", "EMPTY_TEXT", "의미 없는 값", "^(-|없음|특이사항 없음|양호)?$", "NULL과 함께 '코멘트 없음'으로 통일"),
 ("agent_opinion", "TAG_SYSTEM", "시스템 사유", "시스템 장애|조회가 안", "점수 보정 검토 대상"),
 ("agent_opinion", "TAG_ABUSIVE", "악성 고객", "욕설", "점수 보정 검토 대상"),
 ("agent_opinion", "TAG_ACCEPT", "수용", "인정|이해했|반영하겠|확인했|감사", ""),
]
td = pd.DataFrame(T, columns=["대상 컬럼", "태그코드", "태그명", "탐지 규칙(정규식)", "숫자 컬럼과의 연결"])

from openpyxl.styles import Alignment, Font, PatternFill

with pd.ExcelWriter(OUT / "qa_evaluations.xlsx", engine="openpyxl") as w:
    out.to_excel(w, sheet_name="qa_evaluations", index=False)
    dd.to_excel(w, sheet_name="컬럼정의서", index=False)
    td.to_excel(w, sheet_name="텍스트코딩사전", index=False)
    widths = {"qa_evaluations": {"P": 60, "Q": 45, "R": 50}, "컬럼정의서": {"A": 20, "B": 16, "D": 26, "E": 40, "F": 36, "G": 70},
              "텍스트코딩사전": {"A": 18, "B": 20, "C": 16, "D": 42, "E": 46}}
    for name, ws in w.sheets.items():
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="2F4F6F")
        ws.freeze_panes = "A2"
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 13
        for k, v in widths[name].items():
            ws.column_dimensions[k].width = v
    ws = w.sheets["컬럼정의서"]
    fills = {"식별자": "E8E8E8", "차원": "DCEBFA", "측정값": "DFF3E3", "자유텍스트": "FDEBD3"}
    for row in ws.iter_rows(min_row=2):
        for k, f in fills.items():
            if str(row[3].value).startswith(k):
                for c in row: c.fill = PatternFill("solid", fgColor=f)
        for c in row: c.alignment = Alignment(wrap_text=True, vertical="top")

print("qa_evaluations", out.shape, "| tickets", len(linked), "| customers", linked.nunique())
