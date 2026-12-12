# 상담 품질평가 대시보드 (Streamlit)

수업용 실습 프로젝트. 숫자(항목 점수)와 자유텍스트(상담 요약·평가 코멘트·상담원 의견)가 섞인 평가 데이터를
"글 → 태그·숫자 컬럼 → 점수와 교차"로 분석하는 과정을 대시보드로 보여준다.

## 실행

```bash
pip install -r requirements.txt
streamlit run app.py                # http://localhost:8501
python scripts/make_data.py         # 데이터 재생성 (원천: ../data, 시드 고정 → 항상 같은 결과)
```

## 구조

```
app.py               화면 전체 (사이드바 필터 → KPI 5개 → 탭 4개: 개요 / 팀·평가자 / 텍스트 분석 / 상세 조회)
qa/data.py           load(): parquet 읽기 + 조인 + 규칙 적용. @st.cache_data. 항목 정의(ITEMS: 컬럼, 이름, 만점)
qa/rules.py          텍스트 코딩 규칙 (TAGS, NUMBERS, EMPTY_TEXT), apply_rules(), highlight()
qa/style.py          색 상수, Plotly 템플릿 "qa", CSS, kpi()/section()/insight() 헬퍼
scripts/make_data.py 가상 데이터 생성기 + 엑셀(컬럼정의서, 텍스트코딩사전) 출력
data/                생성 결과물. 직접 고치지 말고 make_data.py로 다시 만든다
.streamlit/config.toml  테마 (밝은 본문 + 남색 사이드바)
```

## 데이터

- **가상 데이터다.** `qa_evaluations`(600행)는 Claude가 만든 것. 다만 ticket_id·agent_id는 수업 원천 데이터
  (`../data/support_tickets.parquet`, `agents`, `customers`)에서 실제 값을 표본 추출해 조인이 된다.
- 조인 경로: `qa_evaluations.ticket_id → tickets_qa.customer_id → customers_qa.is_churned`.
  평가 표에는 해지 여부가 없어서 두 번 조인해야 한다.
- `tickets_qa`, `customers_qa`는 평가 600건에 연결된 행만 잘라 둔 것. customers에서 이름 등 개인 항목은 뺐다.
- 의도적으로 넣은 실습 장치(바꾸면 수업 설명과 어긋남):
  - 해지 언급 태그 → 이후 해지율 54.7% vs 5.1% (해지 문의유형 제외)
  - "공감 부족" 코멘트 → 공감 점수 10.8 vs 16.0
  - 점수와 어긋난 코멘트 54건, 이의제기 28건
  - 평가자 EV05가 후하게 채점 (평균 80.6 vs 다른 평가자 74.5~77.4)
  - 빈 값 형태 혼재(NULL, "", "-", "없음", "특이사항 없음"), 구분자 혼재(". " ", " " / ")

## 규칙

- 텍스트 규칙은 **두 곳**에 있다: `qa/rules.py`의 `TAGS`와 `scripts/make_data.py`의 텍스트코딩사전(엑셀 시트).
  하나를 고치면 다른 하나도 맞춘다.
- 색과 글꼴은 `qa/style.py` 상수만 쓴다. 차트는 `pio.templates.default = "qa"`가 적용되므로 개별 차트에서 폰트·배경을 다시 지정하지 않는다.
- `st.markdown(..., unsafe_allow_html=True)`에 데이터 값을 넣을 때는 `html.escape()`. 사용자 입력(검색어 등)은 HTML에 넣지 않는다.
- 차트 설명 문구(insight)는 고정 문장이 아니라 필터된 데이터에서 계산한 값으로 만든다. 필터 결과가 비는 경우를 항상 처리한다.
- 화면 문구는 한국어, 쉬운 말. 수강생(정형 데이터 비전문가)이 읽는다.

## 검증

수정 후 최소한 아래를 돌려 예외가 없는지 확인한다.

```bash
python -c "from streamlit.testing.v1 import AppTest; at=AppTest.from_file('app.py',default_timeout=60).run(); print([e.value for e in at.exception])"
```

수치를 바꾸는 수정이면 위 "실습 장치" 숫자가 그대로인지 `qa.data.load()` 결과로 확인한다.
