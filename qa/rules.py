"""텍스트 코딩 규칙: 자유텍스트 → 태그(0/1)·숫자 컬럼.

data/qa_evaluations.xlsx 의 '텍스트코딩사전' 시트와 같은 규칙이다. 규칙을 바꾸면 두 곳을 함께 고친다.
"""
import html
import re

import pandas as pd

# 내용 없는 값: NULL과 함께 '작성 안 함'으로 본다
EMPTY_TEXT = {"", "-", "없음", "특이사항 없음", "양호"}

TEXT_COLS = {
    "call_summary": "상담 요약",
    "evaluator_comment": "평가 코멘트",
    "agent_opinion": "상담원 의견",
}

# tag, 이름, 대상 컬럼, 정규식, 함께 볼 점수 컬럼
TAGS = [
    ("TAG_CHURN_INTENT", "해지 의사 언급", "call_summary", r"해지하겠|해지 의사|해지 얘기|타사 이동", None),
    ("TAG_REPEAT", "재문의", "call_summary", r"재문의|2회차|지난번", "score_resolution"),
    ("TAG_HANDOFF", "미해결 이관", "call_summary", r"이관|방문 예약|재연락|처리 불가", "score_resolution"),
    ("TAG_EMPATHY_NG", "공감 부족", "evaluator_comment", r"공감 표현 부족|말 자르|기계적|감정 무시", "score_empathy"),
    ("TAG_INFO_ERR", "안내 오류", "evaluator_comment", r"안내 오류|잘못 안내|누락", "score_accuracy"),
    ("TAG_COMPLIANCE", "규정 위반", "evaluator_comment", r"본인확인 누락|고지 미흡|고지 누락", "score_compliance"),
    ("TAG_BEST", "우수사례", "evaluator_comment", r"우수사례|모범 사례|매우 우수", "total_score"),
    ("TAG_COACHING", "코칭 대상", "evaluator_comment", r"코칭|재교육", "total_score"),
    ("TAG_SYSTEM", "시스템 사유", "agent_opinion", r"시스템 장애|조회가 안", "score_resolution"),
    ("TAG_ABUSIVE", "악성 고객", "agent_opinion", r"욕설", "score_empathy"),
]
TAG_NAME = {t[0]: t[1] for t in TAGS}

NUMBERS = [
    ("amount_krw", "언급 금액(원)", "call_summary", r"([\d,]+)원"),
    ("wait_min", "대기 시간(분)", "call_summary", r"대기 (\d+)분"),
]


def clean_text(s: pd.Series) -> pd.Series:
    """앞뒤 공백 제거, 내용 없는 값은 NA로 통일."""
    s = s.astype("string").str.strip()
    return s.mask(s.isin(EMPTY_TEXT))


def apply_rules(df: pd.DataFrame) -> pd.DataFrame:
    """정리된 글 컬럼(*_clean)과 태그·숫자 컬럼을 붙여 돌려준다."""
    out = df.copy()
    for col in TEXT_COLS:
        out[f"{col}_clean"] = clean_text(out[col])
    for tag, _, col, pattern, _ in TAGS:
        out[tag] = out[f"{col}_clean"].fillna("").str.contains(pattern, regex=True).astype(int)
    for name, _, col, pattern in NUMBERS:
        out[name] = pd.to_numeric(out[f"{col}_clean"].str.extract(pattern)[0].str.replace(",", ""), errors="coerce")
    # 점수와 어긋나는 코멘트: 칭찬인데 85점 미만, 혹평인데 85점 이상
    c = out["evaluator_comment_clean"].fillna("")
    praise = c.str.contains("매우 우수|모범 사례")
    blame = c.str.contains("전반적으로 미흡|불만 심화")
    out["mismatch"] = (praise & (out.total_score < 85)) | (blame & (out.total_score >= 85))
    return out


def highlight(text, col: str) -> str:
    """규칙에 걸린 표현을 <mark>로 감싼 HTML. 입력은 escape한다."""
    if text is None or pd.isna(text) or str(text).strip() in EMPTY_TEXT:
        return '<span class="nil">작성 안 함</span>'
    text = str(text)
    spans = []
    for tag, name, c, pattern, _ in TAGS:
        if c != col:
            continue
        for m in re.finditer(pattern, text):
            spans.append((m.start(), m.end(), name))
    for _, name, c, pattern in NUMBERS:
        if c == col:
            for m in re.finditer(pattern, text):
                spans.append((m.start(), m.end(), name))
    spans.sort()
    pos, parts = 0, []
    for a, b, name in spans:
        if a < pos:
            continue
        parts.append(html.escape(text[pos:a]))
        parts.append(f'<mark title="{html.escape(name)}">{html.escape(text[a:b])}<small>{html.escape(name)}</small></mark>')
        pos = b
    parts.append(html.escape(text[pos:]))
    return "".join(parts)
