"""데이터 로드와 조인. 화면 코드는 load()만 부른다."""
from pathlib import Path

import pandas as pd
import streamlit as st

from qa.rules import apply_rules

DATA = Path(__file__).resolve().parents[1] / "data"

ITEMS = [  # 컬럼, 이름, 만점
    ("score_greeting", "인사·응대", 10),
    ("score_accuracy", "안내 정확성", 30),
    ("score_empathy", "공감·경청", 20),
    ("score_resolution", "문제 해결", 30),
    ("score_compliance", "규정 준수", 10),
]
GRADES = ["A", "B", "C", "D"]


@st.cache_data
def load() -> pd.DataFrame:
    qa = pd.read_parquet(DATA / "qa_evaluations.parquet")
    tickets = pd.read_parquet(DATA / "tickets_qa.parquet")[["ticket_id", "customer_id", "created_date", "is_recontact", "resolution_hours"]]
    customers = pd.read_parquet(DATA / "customers_qa.parquet")[["customer_id", "plan_type", "is_churned", "churn_date"]]
    # 평가 → 티켓(ticket_id) → 고객(customer_id). 평가 표에는 해지 여부가 없어서 두 번 조인한다.
    df = qa.merge(tickets, on="ticket_id", how="left").merge(customers, on="customer_id", how="left")
    df["eval_date"] = pd.to_datetime(df["eval_date"])
    df["month"] = df["eval_date"].dt.to_period("M").dt.to_timestamp()
    return apply_rules(df)
