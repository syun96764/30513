import streamlit as st
import pandas as pd

from core.factory import create_game
from core.models import Product, Facility
from core.simulation import (
    advance_month, money_usd, format_hq_money, company_currency, get_hq_market, usd_to_hq,
    start_market_entry, start_facility_project, eligible_hq_cities, move_headquarters,
    start_product_development, start_rnd_project,
    raise_bank_loan, issue_bond, issue_equity, pay_dividend, repurchase_shares, repay_debt,
    acquisition_candidates, acquisition_price, acquire_company,
    workforce_effects
)

st.set_page_config(page_title="PROJECT TITAN Phase 6.7",layout="wide")

def reset_game():
    st.session_state.game=create_game()

if "game" not in st.session_state or st.session_state.game.get("version")!="phase5_complete":
    reset_game()

g=st.session_state.game
p=g["player"]

hq_market = get_hq_market(p)
hq_currency = company_currency(p)
hq_fx = hq_market.fx_per_usd if hq_market else 1.0

def hq_to_usd(value):
    return float(value) / max(hq_fx, 1e-9)

def currency_label():
    return hq_currency

def hq_input_value(usd_value):
    return int(round(usd_to_hq(p, usd_value)))

def compact_number(value):
    value=float(value)
    av=abs(value)
    if av >= 1e12:
        x=value/1e12
        return f"{x:.1f}".rstrip("0").rstrip(".")+"T"
    if av >= 1e9:
        x=value/1e9
        return f"{x:.1f}".rstrip("0").rstrip(".")+"B"
    if av >= 1e6:
        x=value/1e6
        return f"{x:.1f}".rstrip("0").rstrip(".")+"M"
    if av >= 1e3:
        x=value/1e3
        return f"{x:.1f}".rstrip("0").rstrip(".")+"K"
    return f"{value:,.2f}"


st.title("PROJECT TITAN — Phase 6.7")
st.caption(
    f"{g['year']}년 {g['month']}월 · 1턴 = 1개월 · "
    f"본사: {p.headquarters} · 기준 통화: {company_currency(p)}"
)

if g["game_over"]:
    reason=g.get("game_over_reason","기업이 지급불능 상태에 빠졌다.")
    st.error(f"GAME OVER — {reason}")
    if st.button("새 게임 시작"):
        reset_game(); st.rerun()
    st.stop()

with st.sidebar:
    st.header("CEO 의사결정")
    p.name=st.text_input("기업 이름",value=p.name)

    rnd_budget_hq = st.number_input(
        f"월간 R&D 예산 ({currency_label()})",
        min_value=0,
        max_value=hq_input_value(300_000_000),
        value=hq_input_value(p.rnd_budget),
        step=max(1, hq_input_value(1_000_000)),
        key="sidebar_rnd_budget"
    )
    p.rnd_budget = hq_to_usd(rnd_budget_hq)
    st.caption(f"약 {money_usd(p.rnd_budget)}")

    st.divider()
    st.subheader("환율 계산기")
    st.caption(f"현재 기준: 1 USD = {hq_fx:,.4f} {hq_currency}")

    fx_mode = st.radio(
        "환산 방향",
        [f"USD → {hq_currency}", f"{hq_currency} → USD"],
        horizontal=False,
        key="fx_mode"
    )
    fx_amount = st.number_input(
        "금액",
        min_value=0.0,
        value=1000.0,
        step=100.0,
        key="fx_amount"
    )
    if fx_mode.startswith("USD"):
        converted = fx_amount * hq_fx
        display=compact_number(converted) if abs(converted)>=1_000_000 else f"{converted:,.2f}"
        st.metric("환산 결과", f"{display} {hq_currency}")
    else:
        converted = fx_amount / max(hq_fx, 1e-9)
        display=compact_number(converted) if abs(converted)>=1_000_000 else f"{converted:,.2f}"
        st.metric("환산 결과", f"${display} USD")

    if st.button("다음 달 진행",type="primary",use_container_width=True):
        advance_month(g)
        st.rerun()
    if st.button("새 게임",use_container_width=True):
        reset_game()
        st.rerun()

# headline metrics
metrics=[
    ("현금",format_hq_money(p,p.cash)),
    ("매출",format_hq_money(p,p.last_revenue)),
    ("순이익",format_hq_money(p,p.last_net_income)),
    ("총부채",format_hq_money(p,p.total_debt)),
    ("신용등급",p.credit_rating),
    ("주가",f"${p.stock_price:.2f}"),
    ("제품 수",str(len(p.products))),
]
for col,(label,val) in zip(st.columns(7),metrics):
    col.metric(label,val)

tabs=st.tabs([
    "대시보드",
    "글로벌 시장",
    "시설 투자",
    "제품 포트폴리오",
    "신제품 개발",
    "R&D",
    "핵심 인재·경영진",
    "재무제표",
    "자금조달",
    "주주환원",
    "부채관리",
    "기업 생태계·M&A",
    "경쟁사",
    "분석",
    "개발자 모드",
])

# 0 Dashboard
with tabs[0]:
    c1,c2,c3=st.columns(3)
    c1.metric("기업가치(EV)",format_hq_money(p,p.enterprise_value))
    c2.metric("기술력",f"{p.technology:.1f}/100")
    c3.metric("시장점유율",f"{p.market_share:.1%}")

    st.subheader("본사 관리")
    st.write(f"현재 본사: **{p.headquarters}** · 기준 통화: **{company_currency(p)}**")
    eligible=eligible_hq_cities(p)
    if eligible:
        hq_city=st.selectbox("본사 이전 가능 도시",eligible,key="hq_select")
        if hq_city!=p.headquarters:
            preview=max(2_000_000_000,p.market_cap*.03+p.total_assets*.02)
            st.warning(f"예상 본사 이전 비용: {money_usd(preview)}")
            if st.button("본사 이전 실행",key="hq_move"):
                ok,result=move_headquarters(p,hq_city)
                if ok:
                    st.success(
                        f"본사를 {hq_city}(으)로 이전했다. "
                        f"비용 {money_usd(result[0])}, 기준 통화 {result[1]}"
                    )
                    st.rerun()
                else:
                    st.error(result)
    else:
        st.info("판매 거점·R&D 센터·생산시설을 모두 완공한 도시가 있어야 본사를 이전할 수 있다.")

    if g["messages"]:
        st.subheader("이번 달 주요 뉴스")
        for msg in g["messages"]:
            st.write("•",msg)

# 1 Global market
with tabs[1]:
    st.subheader("시장 현황")
    st.dataframe(pd.DataFrame([{
        "국가":m.country,"도시":m.city,"통화":m.currency,
        "시장규모":int(m.base_demand),
        "프리미엄":f"{m.premium_share:.0%}",
        "대중":f"{m.mass_share:.0%}",
        "저가":f"{m.budget_share:.0%}",
        "규제":f"{m.regulation:.0%}",
        "상태":"진출" if m.opened else (
            "진출 준비 중" if any(x.project_type=="시장 진출" and x.city==m.city for x in p.expansion_projects)
            else "미진출"
        ),
        "최근 매출":money_usd(m.last_revenue_usd),
        "점유율":f"{m.last_share:.1%}",
    } for m in p.markets]),hide_index=True,use_container_width=True)

    candidates=[
        i for i,m in enumerate(p.markets)
        if not m.opened and not any(x.project_type=="시장 진출" and x.city==m.city for x in p.expansion_projects)
    ]
    if candidates:
        idx=st.selectbox(
            "신규 진출 시장",candidates,
            format_func=lambda i:f"{p.markets[i].country} · {p.markets[i].city}",
            key="market_entry_select"
        )
        m=p.markets[idx]
        preview_cost=220_000_000+m.base_demand*1_500+m.regulation*120_000_000
        preview_months=max(2,min(12,int(2+m.base_demand/100_000+m.regulation*4)))
        st.info(
            f"예상 투자비 {format_hq_money(p,preview_cost)} "
            f"({money_usd(preview_cost)}) · 예상 기간 {preview_months}개월"
        )
        if st.button("시장 진출 프로젝트 시작",key="market_entry_start"):
            ok,result=start_market_entry(p,g,m)
            if ok:
                st.success(f"진출 프로젝트를 시작했다. {result[1]}개월 소요")
                st.rerun()
            else:
                st.error(result)

    opened=[i for i,m in enumerate(p.markets) if m.opened]
    if opened:
        idx=st.selectbox(
            "현지 마케팅 관리",opened,
            format_func=lambda i:f"{p.markets[i].country} · {p.markets[i].city}",
            key="market_manage_select"
        )
        m=p.markets[idx]
        local_marketing_hq = st.number_input(
            f"현지 월간 마케팅 예산 ({currency_label()})",
            min_value=0,
            max_value=hq_input_value(100_000_000),
            value=hq_input_value(m.local_marketing),
            step=max(1,hq_input_value(500_000)),
            key=f"local_marketing_{idx}"
        )
        m.local_marketing = hq_to_usd(local_marketing_hq)
        st.caption(f"약 {money_usd(m.local_marketing)}")

    if p.expansion_projects:
        st.subheader("진행 중인 확장 프로젝트")
        st.dataframe(pd.DataFrame([{
            "ID":x.project_id,
            "유형":x.project_type,
            "도시":x.city,
            "시설":x.facility_type or "-",
            "목표 레벨":x.target_level if x.facility_type else "-",
            "투자비":money_usd(x.total_cost),
            "잔여 기간":f"{x.remaining_months}개월",
        } for x in p.expansion_projects]),hide_index=True,use_container_width=True)

# 2 Facilities
with tabs[2]:
    st.subheader("현재 건설 중인 시설")
    building_projects=[
        x for x in p.expansion_projects
        if x.project_type=="시설 건설" and x.status=="진행 중"
    ]
    if building_projects:
        st.dataframe(pd.DataFrame([{
            "도시":x.city,
            "시설":x.facility_type,
            "목표 레벨":x.target_level,
            "진행도":f"{x.total_months-x.remaining_months}/{x.total_months}개월",
            "남은 기간":f"{x.remaining_months}개월",
            "총 투자비":format_hq_money(p,x.total_cost),
        } for x in building_projects]),hide_index=True,use_container_width=True)
    else:
        st.info("현재 건설 중인 시설이 없다.")

    st.divider()
    opened_cities=sorted({m.city for m in p.markets if m.opened})
    if opened_cities:
        city=st.selectbox("시설 도시",opened_cities,key="facility_city")
        kind=st.selectbox("시설 유형",["판매 거점","R&D 센터","생산시설"],key="facility_kind")
        existing=next((f for f in p.facilities if f.city==city and f.facility_type==kind),None)
        next_level=existing.level+1 if existing else 1
        base_cost={"판매 거점":350e6,"R&D 센터":750e6,"생산시설":1_300e6}[kind]
        cost=base_cost*(1+(next_level-1)*.70)
        months={"판매 거점":2,"R&D 센터":4,"생산시설":6}[kind]+(next_level-1)*2
        st.info(
            f"{kind} Lv.{next_level} · 투자비 {format_hq_money(p,cost)} "
            f"({money_usd(cost)}) · 건설 기간 {months}개월"
        )
        if st.button("시설 건설 프로젝트 시작",key="facility_start"):
            ok,result=start_facility_project(p,g,city,kind)
            if ok:
                st.success(f"건설 프로젝트 시작 · {result[1]}개월")
                st.rerun()
            else:
                st.error(result)
    else:
        st.warning("진출이 완료된 시장에서만 시설 투자가 가능하다.")

    st.subheader("완공 시설")
    if p.facilities:
        st.dataframe(pd.DataFrame([{
            "도시":f.city,"시설":f.facility_type,"레벨":f.level
        } for f in p.facilities]),hide_index=True,use_container_width=True)
    else:
        st.info("완공된 시설이 없다.")

# 3 Portfolio
with tabs[3]:
    st.subheader("제품 포트폴리오")
    rows=[{
        "번호":i,
        "제품명":prod.name,
        "분야":prod.category,
        "성능":prod.performance,
        "카메라":prod.camera,
        "배터리":prod.battery,
        f"가격 ({currency_label()})":usd_to_hq(p,prod.price),
        f"월간 마케팅 ({currency_label()})":usd_to_hq(p,prod.marketing_budget),
        "판매":prod.active,
    } for i,prod in enumerate(p.products)]

    edited=st.data_editor(
        pd.DataFrame(rows),hide_index=True,use_container_width=True,
        disabled=["번호","분야","성능","카메라","배터리"],
        column_config={
            f"가격 ({currency_label()})":st.column_config.NumberColumn(
                min_value=1.0,max_value=float(hq_input_value(10000)),step=max(1.0,float(hq_input_value(10)))
            ),
            f"월간 마케팅 ({currency_label()})":st.column_config.NumberColumn(
                min_value=0.0,max_value=float(hq_input_value(300_000_000)),step=max(1.0,float(hq_input_value(500_000)))
            ),
            "판매":st.column_config.CheckboxColumn(),
        },
        key="portfolio_editor"
    )
    for _,row in edited.iterrows():
        prod=p.products[int(row["번호"])]
        prod.name=str(row["제품명"])
        prod.price=hq_to_usd(row[f"가격 ({currency_label()})"])
        prod.marketing_budget=hq_to_usd(row[f"월간 마케팅 ({currency_label()})"])
        prod.active=bool(row["판매"])

# 4 Product Development
with tabs[4]:
    st.subheader("신제품 개발")

    st.markdown("### 제품 개발 노하우")
    if p.product_knowhow:
        st.dataframe(pd.DataFrame([
            {"제품 종류":category,"노하우 레벨":round(level,2)}
            for category,level in sorted(p.product_knowhow.items())
        ]),hide_index=True,use_container_width=True)
        st.caption("동일 제품군을 반복 개발하면 설계·부품·공정 경험이 누적되어 목표 성능 달성률이 점진적으로 높아진다.")
    else:
        st.caption("아직 축적된 제품 개발 노하우가 없다.")

    c1,c2=st.columns(2)
    name=c1.text_input("신제품 이름","TITAN Next")
    category=c2.selectbox("제품 분야",["스마트폰","PC","전자기기","소프트웨어","반도체"])
    cost_hq=st.slider(
        f"총 개발비 ({currency_label()})",
        hq_input_value(100_000_000),
        hq_input_value(5_000_000_000),
        hq_input_value(800_000_000),
        max(1,hq_input_value(50_000_000))
    )
    cost=hq_to_usd(cost_hq)
    st.caption(f"개발비 약 {money_usd(cost)}")

    months=st.slider("개발 기간",3,36,12)

    price_hq=st.slider(
        f"출시 가격 ({currency_label()})",
        hq_input_value(99),
        hq_input_value(5000),
        hq_input_value(699),
        max(1,hq_input_value(10))
    )
    price=hq_to_usd(price_hq)
    st.caption(f"출시 가격 약 ${price:,.0f} USD")

    a,b,c=st.columns(3)
    perf=a.slider("목표 성능",40,100,82)
    cam=b.slider("목표 카메라",40,100,80)
    batt=c.slider("목표 배터리",40,100,85)

    avg_target=(perf+cam+batt)/3
    difficulty=max(0.65,0.75+max(avg_target-70,0)/45)
    recommended_cost=450_000_000*difficulty
    recommended_months=max(6.0,8.0*difficulty)
    budget_ratio=cost/max(recommended_cost,1)
    time_ratio=months/max(recommended_months,1)
    current_knowhow=float(p.product_knowhow.get(category,0.0))
    knowhow_bonus=min(0.10,(current_knowhow**0.5)*0.025)

    if budget_ratio>=1 and time_ratio>=1:
        risk_text="낮음"
    elif budget_ratio>=0.75 and time_ratio>=0.75:
        risk_text="보통"
    else:
        risk_text="높음"

    st.info(
        f"개발 난이도 분석 · 권장 개발비 {format_hq_money(p,recommended_cost)} "
        f"({money_usd(recommended_cost)}) · 권장 기간 약 {recommended_months:.0f}개월 · "
        f"목표 미달 위험: {risk_text} · "
        f"제품군 노하우 보정 +{knowhow_bonus:.1%}p"
    )
    st.caption(
        "실제 완성 성능은 개발비·개발기간·목표 난이도·기업 기술력과 개발 불확실성에 따라 결정된다."
    )

    if st.button("신제품 개발 프로젝트 시작",key="product_dev_start"):
        ok,result=start_product_development(p,g,name,category,cost,months,perf,cam,batt,price)
        if ok:
            st.success(f"신제품 개발 시작 · {result[1]}개월")
            st.rerun()
        else:
            st.error(result)

    if p.product_projects:
        st.dataframe(pd.DataFrame([{
            "ID":x.project_id,"제품":x.name,"분야":x.category,
            "총 개발비":money_usd(x.total_cost),
            "잔여 기간":f"{x.remaining_months}개월","상태":x.status
        } for x in p.product_projects]),hide_index=True,use_container_width=True)

# 5 R&D
with tabs[5]:
    st.subheader("R&D 프로젝트")
    c1,c2=st.columns(2)
    rnd_name=c1.text_input("R&D 프로젝트 이름","차세대 기술 연구")
    rnd_target=c2.selectbox("개선 대상",["성능","카메라","배터리","기술"])
    rnd_cost_hq=st.number_input(
        f"프로젝트 기준 총 연구비 ({currency_label()})",
        min_value=hq_input_value(50_000_000),
        max_value=hq_input_value(3_000_000_000),
        value=hq_input_value(300_000_000),
        step=max(1,hq_input_value(50_000_000))
    )
    rnd_cost=hq_to_usd(rnd_cost_hq)
    st.caption(f"약 {money_usd(rnd_cost)}")
    if st.button("R&D 프로젝트 시작",key="rnd_start"):
        ok,result=start_rnd_project(p,g,rnd_name,rnd_target,rnd_cost)
        if ok:
            st.success("R&D 프로젝트를 시작했다.")
            st.rerun()
        else:
            st.error(result)

    if p.rnd_projects:
        st.dataframe(pd.DataFrame([{
            "ID":x.project_id,"프로젝트":x.name,"대상":x.target,
            "진행률":f"{x.progress:.1%}","총 연구비":money_usd(x.total_cost),
            "상태":x.status
        } for x in p.rnd_projects]),hide_index=True,use_container_width=True)

# 6 Key talent & management
with tabs[6]:
    st.subheader("일반 직원")
    emp=pd.DataFrame([{"부서":d,"직원 수":n} for d,n in p.employees.items()])
    edited=st.data_editor(
        emp,hide_index=True,use_container_width=True,disabled=["부서"],
        column_config={"직원 수":st.column_config.NumberColumn(min_value=0,step=50)},
        key="employee_editor"
    )
    for _,row in edited.iterrows():
        p.employees[str(row["부서"])]=int(row["직원 수"])

    c1,c2,c3=st.columns(3)
    c1.metric("총 직원 수",f"{p.employee_count:,}")
    c2.metric("월간 인건비",money_usd(p.employee_cost))
    c3.metric("이사회 신뢰",f"{p.board_confidence:.1f}/100")

    st.subheader("부서별 인력 적정성")
    wf=workforce_effects(p)
    st.dataframe(pd.DataFrame([{
        "부서":dept,
        "현재 인원":data["actual"],
        "권장 인원":data["required"],
        "충원율":f"{data['ratio']:.1%}",
        "업무 효율":f"{data['effectiveness']:.1%}",
        "인력 부족":f"{data['shortage']:.1%}",
    } for dept,data in wf.items()]),hide_index=True,use_container_width=True)
    st.caption("회사 규모·제품 수·진출 시장·시설·매출이 커질수록 권장 인원이 증가한다. 인력 부족은 R&D, 생산, 마케팅, 영업, 관리 효율에 직접 영향을 준다.")

    st.subheader("핵심 인재")
    st.dataframe(pd.DataFrame([{
        "이름":e.name,"직책":e.role,"전문분야":e.specialty,
        "능력":e.skill,"충성도":round(e.loyalty,1),"사기":round(e.morale,1),
        "영향력":round(e.influence,1),"재직기간":f"{e.tenure_months}개월","상태":e.status
    } for e in p.key_employees]),hide_index=True,use_container_width=True)

    st.subheader("경영진")
    st.dataframe(pd.DataFrame([{
        "이름":e.name,"직책":e.role,"전문분야":e.specialty,
        "능력":e.skill,"충성도":e.loyalty,"평판":e.reputation,
        "위험선호":e.risk_tolerance,"상태":e.status
    } for e in p.executives]),hide_index=True,use_container_width=True)

    st.subheader("주가 위기 상태")
    d1,d2,d3=st.columns(3)
    d1.metric("고점 대비 낙폭",f"{p.stock_drawdown:.1%}")
    d2.metric("주주 압력",f"{p.shareholder_pressure:.1f}/100")
    d3.metric("적대적 인수 위험",f"{p.takeover_risk:.1f}/100")
    levels={0:"정상",1:"주의",2:"경계",3:"위기",4:"심각"}
    st.info(f"현재 주가 위기 단계: {levels.get(p.stock_crisis_level,'정상')}")

# 7 Financial statements
with tabs[7]:
    st.subheader("손익계산서 — 최근 1개월")
    income=pd.DataFrame([
        ["매출",p.last_revenue],
        ["매출원가",-p.last_cogs],
        ["매출총이익",p.last_revenue-p.last_cogs],
        ["영업비용",-p.last_operating_expense],
        ["영업이익",p.last_operating_profit],
        ["이자비용",-p.last_interest_expense],
        ["법인세",-p.last_tax],
        ["순이익",p.last_net_income],
    ],columns=["항목","금액"])
    income["금액"]=income["금액"].map(lambda x:format_hq_money(p,x))
    st.dataframe(income,hide_index=True,use_container_width=True)

    st.subheader("재무상태표")
    bs=pd.DataFrame([
        ["자산","현금",p.cash],
        ["자산","재고자산",p.inventory_value],
        ["자산","유형자산",p.property_value],
        ["부채","총부채",p.total_debt],
        ["자본","순자산",p.total_equity],
    ],columns=["구분","항목","금액"])
    bs["금액"]=bs["금액"].map(lambda x:format_hq_money(p,x))
    st.dataframe(bs,hide_index=True,use_container_width=True)

    st.subheader("현금흐름표")
    cf=pd.DataFrame([
        ["영업활동 현금흐름",p.last_operating_cash_flow],
        ["투자활동 현금흐름",p.last_investing_cash_flow],
        ["재무활동 현금흐름",p.last_financing_cash_flow],
    ],columns=["구분","금액"])
    cf["금액"]=cf["금액"].map(lambda x:format_hq_money(p,x))
    st.dataframe(cf,hide_index=True,use_container_width=True)

# 8 Funding
with tabs[8]:
    st.subheader("자금조달")
    c1,c2,c3=st.columns(3)
    with c1:
        loan_amt_hq=st.slider(
            f"은행 대출액 ({currency_label()})",
            hq_input_value(10_000_000),hq_input_value(10_000_000_000),
            hq_input_value(500_000_000),max(1,hq_input_value(10_000_000)),
            key="loan_amt"
        )
        loan_amt=hq_to_usd(loan_amt_hq)
        st.caption(f"약 {money_usd(loan_amt)}")
        loan_years=st.selectbox("대출 만기",["1년","3년","5년","10년"],key="loan_years")
        years=int(loan_years[:-1])
        if st.button("은행 대출 실행",key="loan_btn"):
            rate=raise_bank_loan(p,g,loan_amt,years)
            st.success(f"{years}년 만기 · 연 {rate:.2%}")
            st.rerun()
    with c2:
        bond_amt_hq=st.slider(
            f"회사채 발행액 ({currency_label()})",
            hq_input_value(10_000_000),hq_input_value(20_000_000_000),
            hq_input_value(500_000_000),max(1,hq_input_value(10_000_000)),
            key="bond_amt"
        )
        bond_amt=hq_to_usd(bond_amt_hq)
        st.caption(f"약 {money_usd(bond_amt)}")
        bond_years=st.selectbox("회사채 만기",["1년","3년","5년","7년","10년"],index=2,key="bond_years")
        years=int(bond_years[:-1])
        if st.button("회사채 발행",key="bond_btn"):
            rate=issue_bond(p,g,bond_amt,years)
            st.success(f"{years}년 만기 · 연 {rate:.2%}")
            st.rerun()
    with c3:
        equity_amt_hq=st.slider(
            f"유상증자액 ({currency_label()})",
            hq_input_value(10_000_000),hq_input_value(20_000_000_000),
            hq_input_value(500_000_000),max(1,hq_input_value(10_000_000)),
            key="equity_amt"
        )
        equity_amt=hq_to_usd(equity_amt_hq)
        st.caption(f"약 {money_usd(equity_amt)}")
        if st.button("유상증자 실행",key="equity_btn"):
            issued,price_change,issuance_ratio=issue_equity(p,equity_amt)
            st.success(
                f"{issued:,.0f}주 신규 발행 · "
                f"시가총액 대비 증자 규모 {issuance_ratio:.1%} · "
                f"즉시 주가 영향 {price_change:.1%}"
            )
            st.rerun()

# 9 Shareholder return
with tabs[9]:
    st.subheader("주주환원")
    c1,c2=st.columns(2)
    with c1:
        dividend_hq=st.number_input(
            f"배당 총액 ({currency_label()})",
            0,max(hq_input_value(p.cash),0),0,max(1,hq_input_value(10_000_000)),key="dividend"
        )
        dividend=hq_to_usd(dividend_hq)
        if st.button("배당 실행",key="dividend_btn"):
            paid=pay_dividend(p,dividend)
            st.success(f"{money_usd(paid)} 지급")
            st.rerun()
    with c2:
        buyback_hq=st.number_input(
            f"자사주 매입 금액 ({currency_label()})",
            0,max(hq_input_value(p.cash*.8),0),0,max(1,hq_input_value(10_000_000)),key="buyback"
        )
        buyback=hq_to_usd(buyback_hq)
        if st.button("자사주 매입 실행",key="buyback_btn"):
            shares,cost=repurchase_shares(p,buyback)
            st.success(f"{shares:,.0f}주 · {money_usd(cost)}")
            st.rerun()

# 10 Debt management
with tabs[10]:
    st.subheader("부채관리")
    if p.debts:
        st.dataframe(pd.DataFrame([{
            "ID":d.debt_id,"유형":d.debt_type,
            "원금":money_usd(d.principal),
            "연 이자율":f"{d.interest_rate:.2%}",
            "잔여 만기":f"{d.remaining_months}개월",
            "최초 만기":f"{d.original_months//12}년",
            "발행 시점":f"{d.issued_year}-{d.issued_month:02d}",
        } for d in p.debts]),hide_index=True,use_container_width=True)
        did=st.selectbox("조기 상환할 부채",[d.debt_id for d in p.debts],key="repay_debt")
        repay_hq=st.number_input(
            f"조기 상환 금액 ({currency_label()})",
            0,max(hq_input_value(p.cash),0),0,max(1,hq_input_value(10_000_000)),key="repay_amt"
        )
        repay=hq_to_usd(repay_hq)
        if st.button("조기 상환 실행",key="repay_btn"):
            paid=repay_debt(p,did,repay)
            st.success(f"{money_usd(paid)} 상환")
            st.rerun()
    else:
        st.info("현재 부채가 없다.")

# 11 Ecosystem & M&A
with tabs[11]:
    st.subheader("기업 생태계")
    rows=[{
        "기업":c.name,
        "유형":c.tier,
        "현금":money_usd(c.cash),
        "매출":money_usd(c.last_revenue),
        "순이익":money_usd(c.last_net_income),
        "시가총액":money_usd(c.market_cap),
        "제품 수":len(c.products),
    } for c in g["competitors"]]
    st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)

    candidates=acquisition_candidates(g)
    if candidates:
        target_name=st.selectbox("인수 대상",[c.name for c in candidates],key="mna_target")
        target=next(c for c in candidates if c.name==target_name)
        price=acquisition_price(target)
        st.warning(f"예상 인수 가격: {format_hq_money(p,price)} ({money_usd(price)})")
        if st.button("기업 인수 실행",key="mna_btn"):
            ok,result=acquire_company(p,g,target_name)
            if ok:
                st.success(f"{target_name} 인수 완료 · {money_usd(result)}")
                st.rerun()
            else:
                st.error(result)
    else:
        st.info("현재 인수 가능한 스타트업·성장기업이 없다.")

# 12 Competitors
with tabs[12]:
    st.subheader("경쟁사")
    st.dataframe(pd.DataFrame([{
        "기업":c.name,
        "유형":c.tier,
        "현금":money_usd(c.cash),
        "매출":money_usd(c.last_revenue),
        "순이익":money_usd(c.last_net_income),
        "부채":money_usd(c.total_debt),
        "신용등급":c.credit_rating,
        "제품 수":len(c.products),
        "장기 전략":c.strategic_plan,
        "전략 잔여기간":f"{c.strategy_months_left}개월",
        "진출 도시":sum(m.opened for m in c.markets),
    } for c in g["competitors"]]),hide_index=True,use_container_width=True)

# 13 Analysis
with tabs[13]:
    st.subheader("경영 분석")
    if p.history:
        h=pd.DataFrame(p.history).set_index("period")
        charts=[
            ("revenue","매출"),
            ("global_market_share","전체 시장점유율"),
            ("net_income","순이익"),
            ("cash","현금"),
            ("debt","총부채"),
            ("stock_price","주가"),
            ("markets","진출 도시 수"),
            ("products","제품 수"),
        ]
        for key,label in charts:
            st.caption(label)
            if key=="global_market_share":
                st.metric("현재 전체 시장점유율",f"{p.market_share:.2%}")
                st.line_chart(h[key]*100)
            else:
                st.line_chart(h[key])
    else:
        st.info("다음 달을 진행하면 분석 데이터가 누적된다.")

# 14 Developer mode
with tabs[14]:
    st.subheader("개발자 모드")

    if "developer_mode_unlocked" not in st.session_state:
        st.session_state.developer_mode_unlocked=False

    if not st.session_state.developer_mode_unlocked:
        st.warning("개발자 전용 기능이다. 비밀번호를 입력해야 한다.")
        dev_password=st.text_input("개발자 모드 비밀번호",type="password",key="developer_password")
        if st.button("개발자 모드 열기",key="developer_unlock"):
            if dev_password=="moonil30513":
                st.session_state.developer_mode_unlocked=True
                st.success("개발자 모드가 활성화됐다.")
                st.rerun()
            else:
                st.error("비밀번호가 올바르지 않다.")
    else:
        top1,top2=st.columns([4,1])
        top1.success("개발자 모드 활성화")
        if top2.button("잠금",key="developer_lock"):
            st.session_state.developer_mode_unlocked=False
            st.rerun()

        st.warning("아래 기능은 정상적인 게임 밸런스를 무시하는 치트 기능이다.")

        st.markdown("### 자금 충원")
        cash_amount=st.number_input(
            "추가할 USD",
            min_value=1_000_000.0,
            max_value=10_000_000_000_000.0,
            value=1_000_000_000.0,
            step=100_000_000.0,
            format="%.0f",
            key="dev_cash_amount"
        )
        if st.button("자금 즉시 충원",key="dev_add_cash"):
            p.cash+=float(cash_amount)
            st.success(f"{money_usd(cash_amount)}를 즉시 충원했다.")
            st.rerun()

        st.divider()
        st.markdown("### 즉시 신규 시장 진출")
        unopened=[m for m in p.markets if not m.opened]
        if unopened:
            market_idx=st.selectbox(
                "시장",
                range(len(unopened)),
                format_func=lambda i:f"{unopened[i].country} · {unopened[i].city}",
                key="dev_market_select"
            )
            if st.button("선택 시장 즉시 진출",key="dev_open_market"):
                market=unopened[market_idx]
                market.opened=True
                p.expansion_projects=[
                    x for x in p.expansion_projects
                    if not (x.project_type=="시장 진출" and x.city==market.city)
                ]
                st.success(f"{market.country} · {market.city} 시장에 즉시 진출했다.")
                st.rerun()
        else:
            st.info("모든 시장에 이미 진출했다.")

        st.divider()
        st.markdown("### 즉시 시설 건설")
        dev_cities=sorted(m.city for m in p.markets if m.opened)
        if dev_cities:
            c1,c2=st.columns(2)
            dev_city=c1.selectbox("도시",dev_cities,key="dev_facility_city")
            dev_kind=c2.selectbox(
                "시설",
                ["판매 거점","R&D 센터","생산시설"],
                key="dev_facility_kind"
            )
            existing=next(
                (f for f in p.facilities if f.city==dev_city and f.facility_type==dev_kind),
                None
            )
            next_level=existing.level+1 if existing else 1
            st.caption(f"실행 시 {dev_kind} Lv.{next_level}이 즉시 완공된다.")
            if st.button("시설 즉시 건설",key="dev_build_facility"):
                p.expansion_projects=[
                    x for x in p.expansion_projects
                    if not (
                        x.project_type=="시설 건설"
                        and x.city==dev_city
                        and x.facility_type==dev_kind
                    )
                ]
                if existing:
                    existing.level+=1
                    level=existing.level
                else:
                    p.facilities.append(Facility(dev_city,dev_kind,1))
                    level=1
                st.success(f"{dev_city}의 {dev_kind} Lv.{level} 건설을 즉시 완료했다.")
                st.rerun()

        st.divider()
        st.markdown("### 즉시 신제품 출시")
        d1,d2=st.columns(2)
        dev_product_name=d1.text_input("제품명",value="TITAN Developer Edition",key="dev_product_name")
        dev_category=d2.text_input("제품 종류",value="스마트폰",key="dev_product_category")

        s1,s2,s3=st.columns(3)
        dev_perf=s1.slider("성능",1,100,90,key="dev_product_perf")
        dev_cam=s2.slider("카메라",1,100,90,key="dev_product_cam")
        dev_batt=s3.slider("배터리",1,100,90,key="dev_product_batt")

        p1,p2=st.columns(2)
        dev_price=p1.number_input(
            "출시 가격 (USD)",min_value=1.0,max_value=10000.0,
            value=899.0,step=10.0,key="dev_product_price"
        )
        dev_marketing=p2.number_input(
            "월간 마케팅 (USD)",min_value=0.0,max_value=1_000_000_000.0,
            value=20_000_000.0,step=1_000_000.0,format="%.0f",
            key="dev_product_marketing"
        )
        if st.button("신제품 즉시 출시",key="dev_launch_product"):
            if len(p.products)>=10:
                st.error("현재 제품 포트폴리오 한도 10개에 도달했다.")
            elif not dev_product_name.strip():
                st.error("제품명을 입력해야 한다.")
            else:
                p.products.append(Product(
                    dev_product_name.strip(),dev_category.strip() or "스마트폰",
                    float(dev_perf),float(dev_cam),float(dev_batt),
                    float(dev_price),float(dev_marketing),True
                ))
                p.product_knowhow[dev_category.strip() or "스마트폰"]=(
                    p.product_knowhow.get(dev_category.strip() or "스마트폰",0.0)+1.0
                )
                st.success(f"{dev_product_name.strip()}을 즉시 출시했다.")
                st.rerun()

        st.divider()
        st.markdown("### 부채")
        st.write(f"현재 총부채: **{money_usd(p.total_debt)}**")
        if st.button("모든 부채 즉시 상환",key="dev_clear_debt"):
            cleared=p.total_debt
            p.debts.clear()
            st.success(f"{money_usd(cleared)}의 부채를 개발자 치트로 모두 상환 처리했다. 현금은 차감되지 않는다.")
            st.rerun()

        st.divider()
        st.markdown("### CEO 해임 방지")
        protect=st.toggle(
            "CEO 해임 방지 활성화",
            value=bool(getattr(p,"ceo_dismissal_protection",False)),
            key="dev_ceo_protection_toggle"
        )
        if protect != bool(getattr(p,"ceo_dismissal_protection",False)):
            p.ceo_dismissal_protection=protect
            if protect:
                st.success("CEO 해임 방지가 활성화됐다.")
            else:
                st.info("CEO 해임 방지가 해제됐다.")
            st.rerun()

        if p.ceo_dismissal_protection:
            st.caption("주가 폭락, 주주 압력, 이사회 신뢰 조건과 관계없이 CEO 해임 게임오버가 발생하지 않는다.")

