import random
from .models import (
    Company, Product, ProductDevelopment, KeyEmployee, Executive, RnDProject, Debt,
    Market, Facility, ExpansionProject
)

MARKET_DATA = [
    ("한국","서울","KRW",1200,260000,.34,.50,.16,.24,.78),
    ("한국","부산","KRW",1200,90000,.25,.55,.20,.24,.72),
    ("미국","뉴욕","USD",1,420000,.42,.43,.15,.26,.70),
    ("미국","샌프란시스코","USD",1,250000,.48,.40,.12,.26,.68),
    ("미국","오스틴","USD",1,180000,.28,.54,.18,.26,.66),
    ("일본","도쿄","JPY",145,380000,.38,.48,.14,.30,.82),
    ("중국","베이징","CNY",7.2,500000,.18,.58,.24,.25,.88),
    ("독일","베를린","EUR",.92,210000,.32,.50,.18,.29,.76),
]

RATING_PREMIUM = {
    "AAA":.010,"AA":.015,"A":.022,"BBB":.035,"BB":.055,"B":.080,"CCC":.130
}

def create_markets():
    return [Market(*x) for x in MARKET_DATA]

def money_usd(v):
    sign = "-" if v < 0 else ""
    v = abs(v)
    if v >= 1e9:
        return f"{sign}${v/1e9:.2f}B"
    return f"{sign}${v/1e6:.2f}M"

def get_hq_market(company):
    return next((m for m in company.markets if m.city == company.headquarters), None)

def company_currency(company):
    m = get_hq_market(company)
    return m.currency if m else "USD"

def usd_to_hq(company, usd):
    m = get_hq_market(company)
    if not m:
        return usd
    return usd * m.fx_per_usd

def format_hq_money(company, usd):
    currency = company_currency(company)
    value = usd_to_hq(company, usd)
    symbols = {"KRW":"₩","USD":"$","EUR":"€","JPY":"¥","CNY":"¥"}
    s = symbols.get(currency, currency + " ")
    if abs(value) >= 1e12:
        return f"{s}{value/1e12:.2f}T"
    if abs(value) >= 1e9:
        return f"{s}{value/1e9:.2f}B"
    return f"{s}{value/1e6:.2f}M"

def product_quality(p):
    return p.performance*.40 + p.camera*.30 + p.battery*.30

def facility_level(company, city, kind):
    f = next((x for x in company.facilities if x.city == city and x.facility_type == kind), None)
    return f.level if f else 0

def market_product_score(company, market, product):
    if not market.opened or not product.active:
        return 0.0
    q = product_quality(product)
    price_fit = max(.20, 1.9 - product.price/950)
    segment_fit = (
        market.premium_share*(q/100)
        + market.mass_share*(q/100)*price_fit
        + market.budget_share*price_fit
    )
    sales_bonus = facility_level(company, market.city, "판매 거점") * 2.5
    hq_bonus = 7.0 if company.headquarters == market.city else 0.0
    wf=workforce_effects(company)
    marketing_eff=wf["마케팅"]["effectiveness"]
    sales_eff=wf["영업"]["effectiveness"]
    production_eff=wf["생산"]["effectiveness"]

    product_marketing = product.marketing_budget / 1e6 * .18 * marketing_eff
    local_marketing = market.local_marketing / 1e6 * .08 * marketing_eff
    staff_factor=(.80+.20*sales_eff)*(.84+.16*production_eff)

    return max(
        .01,
        q*.44 + company.reputation*.28 + company.technology*.12
        + segment_fit*32 + product_marketing + local_marketing
        + sales_bonus + hq_bonus
    ) * price_fit * staff_factor

def reset_market_month(company):
    for m in company.markets:
        m.last_revenue_usd = 0.0
        m.last_units = 0.0
        m.last_share = 0.0

def simulate_global_sales(companies, state):
    for c in companies:
        c.last_revenue = 0.0
        c.last_cogs = 0.0
        c.last_tax = 0.0
        reset_market_month(c)

    for base in state["market_catalog"]:
        entries = []
        for c in companies:
            market = next((m for m in c.markets if m.city == base.city and m.country == base.country), None)
            if not market or not market.opened:
                continue
            for product in c.products:
                if product.active:
                    score=market_product_score(c, market, product)

                    # 이미 높은 전체 점유율을 보유한 기업은 추가 성장 난도가 높아진다.
                    saturation=1.0
                    if c.market_share >= .07:
                        saturation*=.92
                    if c.market_share >= .15:
                        saturation*=.85
                    if c.market_share >= .25:
                        saturation*=.76
                    if c.market_share >= .35:
                        saturation*=.68

                    entries.append((c, market, product, score*saturation))

        if not entries:
            continue

        # 화면에 직접 등장하지 않는 중소업체·지역 브랜드·기타 경쟁자의 몫.
        # 이 점수가 시장 전체 분모에 들어가므로 플레이어와 주요 경쟁사가
        # 시장을 쉽게 100% 가까이 독식할 수 없다.
        outside_competition = max(
            285.0,
            155.0 + base.regulation*125.0 + base.base_demand/3000
        )
        total_score = sum(e[3] for e in entries) + outside_competition

        for c, m, product, score in entries:
            share = score / max(total_score, 1e-9)
            units = base.base_demand * share

            wf=workforce_effects(c)
            prod_shortage=wf["생산"]["shortage"]
            prod_eff=wf["생산"]["effectiveness"]
            supply_factor=max(.45,1-prod_shortage*.55)
            units*=supply_factor

            revenue = units * product.price
            shortage_cost=1+prod_shortage*.28
            overstaff_eff=max(.96,1-max(0,prod_eff-1)*.08)
            cogs = revenue * c.variable_cost_ratio * shortage_cost * overstaff_eff

            m.last_units += units
            m.last_revenue_usd += revenue
            c.last_revenue += revenue
            c.last_cogs += cogs

            gross_profit = max(0.0, revenue - cogs)
            c.last_tax += gross_profit * base.tax_rate * .03

        # market-level share by company
        city_total = sum(
            next((m.last_units for m in c.markets if m.city == base.city and m.country == base.country), 0.0)
            for c in companies
        )
        for c in companies:
            m = next((m for m in c.markets if m.city == base.city and m.country == base.country), None)
            if m and m.opened:
                m.last_share = m.last_units / max(city_total, 1e-9)

def interest_expense(company):
    return sum(d.principal * d.interest_rate / 12 for d in company.debts)

def update_financials(company):
    product_marketing = sum(p.marketing_budget for p in company.products if p.active)
    local_marketing = sum(m.local_marketing for m in company.markets if m.opened)
    facility_opex = sum((2_000_000 + f.level*750_000) for f in company.facilities)

    execs=executive_bonus(company)
    operating_efficiency=max(.90,1-min(execs["operations"]*.015,.10))
    wf=workforce_effects(company)
    admin_shortage=wf["관리"]["shortage"]
    admin_eff=wf["관리"]["effectiveness"]
    admin_penalty=1+admin_shortage*.22
    admin_overstaff=max(.97,1-max(0,admin_eff-1)*.04)

    company.last_operating_expense = (
        company.fixed_cost + company.employee_cost + company.rnd_budget
        + product_marketing + local_marketing + facility_opex
    ) * operating_efficiency * 1.07 * admin_penalty * admin_overstaff
    company.last_operating_profit = (
        company.last_revenue - company.last_cogs - company.last_operating_expense
    )
    company.last_interest_expense = interest_expense(company)
    pretax = company.last_operating_profit - company.last_interest_expense
    company.last_tax += max(0.0, pretax * .18)
    company.last_net_income = pretax - company.last_tax
    company.cash += company.last_net_income
    company.retained_earnings += company.last_net_income
    company.last_operating_cash_flow = company.last_net_income

def update_credit_rating(company):
    debt_ratio = company.total_debt / max(company.total_assets, 1)
    annual_interest = interest_expense(company) * 12
    coverage = company.last_operating_profit*12/annual_interest if annual_interest else 20
    liquidity = company.cash / max(company.last_operating_expense, 1)

    score = 80 - debt_ratio*45 + min(max(coverage,-10),15)*1.2 + min(liquidity,20)*.8
    if company.last_net_income < 0:
        score -= 8
    company.credit_score = max(0,min(100,score))
    s = company.credit_score
    company.credit_rating = (
        "AAA" if s>=92 else "AA" if s>=84 else "A" if s>=72 else
        "BBB" if s>=60 else "BB" if s>=48 else "B" if s>=35 else "CCC"
    )

def update_stock(company,state=None):
    prev = company.history[-1]["revenue"] if company.history else company.last_revenue
    growth = (company.last_revenue-prev)/prev if prev > 0 else 0
    margin = company.last_net_income/company.last_revenue if company.last_revenue else -1
    debt_penalty = min(company.total_debt/max(company.market_cap,1)*.15,.10)
    portfolio_bonus = min(len(company.products)*.002,.012)
    global_bonus = min(sum(m.opened for m in company.markets)*.001,.01)
    change = max(
        -.25, min(
            .25,
            growth*.30 + margin*.14 + (company.credit_score-60)/2600
            - debt_penalty + portfolio_bonus + global_bonus
        )
    )

    # Phase 6.6: 초반 실적 노이즈로 주가가 지나치게 빠르게 무너지는 현상을 완화한다.
    # 상승폭은 유지하고 하락폭만 단계적으로 완충한다.
    if state is not None and change < 0:
        elapsed=max(0,(state["year"]-2010)*12+(state["month"]-1))
        if elapsed < 12:
            change *= .35
        elif elapsed < 24:
            change *= .60

    company.stock_price = max(.5, company.stock_price*(1+change))

def service_debt(company, messages):
    matured = []
    for d in company.debts:
        d.remaining_months -= 1
        if d.remaining_months <= 0:
            if company.cash >= d.principal:
                company.cash -= d.principal
                matured.append(d)
                messages.append(f"{company.name}: {d.debt_type} {money_usd(d.principal)} 만기 상환 완료")
            else:
                d.remaining_months = 1
                messages.append(f"{company.name}: {d.debt_type} 만기 상환 자금 부족")
    for d in matured:
        company.debts.remove(d)

def progress_rnd(company):
    active = [p for p in company.rnd_projects if p.status == "진행 중"]
    if not active or company.rnd_budget <= 0:
        return []
    completed = []
    per_project = company.rnd_budget / len(active)
    rnd_center_levels = sum(f.level for f in company.facilities if f.facility_type == "R&D 센터")
    staff = company.employees.get("R&D",0)
    specialist = sum(e.skill/100 for e in company.key_employees if e.status=="재직" and e.specialty in ["R&D","반도체"])
    wf=workforce_effects(company)
    rnd_staff_eff=wf["R&D"]["effectiveness"]
    efficiency = (
        1 + min(staff/1200,1)*.22 + specialist*.04 + min(rnd_center_levels*.07,.35)
    ) * rnd_staff_eff

    for p in active:
        monthly_need = max(p.total_cost / 18, 1)
        gain = min(.25, (per_project/monthly_need)*.06*efficiency)
        p.progress = min(1.0,p.progress+gain)
        if p.progress >= 1:
            p.status = "완료"
            completed.append(p)
            inc = 4 + company.technology*.025
            if p.target == "성능":
                for prod in company.products:
                    prod.performance=min(100,prod.performance+inc)
            elif p.target == "카메라":
                for prod in company.products:
                    prod.camera=min(100,prod.camera+inc)
            elif p.target == "배터리":
                for prod in company.products:
                    prod.battery=min(100,prod.battery+inc)
            else:
                company.technology=min(100,company.technology+inc*1.5)
            company.reputation=min(100,company.reputation+1.0)
    return completed

def start_rnd_project(company,state,name,target,cost):
    if len([p for p in company.rnd_projects if p.status=="진행 중"]) >= 3:
        return False,"동시에 진행 가능한 R&D 프로젝트는 최대 3개다."
    pid = state["next_rnd_id"]; state["next_rnd_id"] += 1
    company.rnd_projects.append(RnDProject(pid,name,target,float(cost)))
    return True,pid

def start_product_development(company,state,name,category,cost,months,perf,cam,batt,price):
    if len(company.products) + len(company.product_projects) >= 10:
        return False,"제품 포트폴리오 한도는 10개다."
    if company.cash < cost:
        return False,"현금이 부족하다."
    company.cash -= cost
    company.last_investing_cash_flow -= cost
    pid = state["next_product_id"]; state["next_product_id"] += 1
    company.product_projects.append(ProductDevelopment(
        pid,name,category,float(cost),int(months),int(months),
        float(perf),float(cam),float(batt),float(price)
    ))
    return True,(cost,months)

def product_development_outcome(company, project):
    """
    개발비, 개발기간, 목표 난이도, 기업 기술력에 따라 실제 완성 성능을 계산한다.

    - 예산과 기간이 충분하면 목표치에 근접한다.
    - 높은 목표치를 짧은 기간/낮은 예산으로 시도하면 미달 폭이 커질 수 있다.
    - 기업 기술력이 높을수록 동일 조건에서 성공 확률과 달성률이 상승한다.
    """
    targets = [
        project.target_performance,
        project.target_camera,
        project.target_battery,
    ]
    avg_target = sum(targets) / 3

    # 목표 난이도: 70을 넘어가는 스펙부터 급격히 비싸진다고 가정한다.
    difficulty = max(0.65, 0.75 + max(avg_target - 70, 0) / 45)

    # 목표 수준에 따라 권장 총개발비와 기간을 산출한다.
    recommended_cost = 450_000_000 * difficulty
    recommended_months = max(6.0, 8.0 * difficulty)

    budget_ratio = project.total_cost / max(recommended_cost, 1)
    time_ratio = project.total_months / max(recommended_months, 1)

    # 초과 투자는 무한정 효과가 커지지 않도록 상한을 둔다.
    budget_factor = max(0.35, min(1.25, budget_ratio))
    time_factor = max(0.35, min(1.20, time_ratio))
    tech_factor = 0.78 + min(max(company.technology, 0), 100) / 100 * 0.28

    # 동일 제품군 개발 경험이 쌓일수록 후속 프로젝트의 목표 달성률이 높아진다.
    # 효과는 누적되지만 10%p를 상한으로 둬 밸런스를 유지한다.
    knowhow_level = float(company.product_knowhow.get(project.category, 0.0))
    knowhow_factor = min(0.10, (knowhow_level ** 0.5) * 0.025)

    # 기본 달성률. 기간을 약간 더 중요하게 본다.
    expected_ratio = (
        0.47 * budget_factor
        + 0.38 * time_factor
        + 0.15 * tech_factor
        + knowhow_factor
    )

    # 목표가 지나치게 높을수록 추가 페널티가 발생한다.
    ambition_penalty = max(0.0, (avg_target - 82) / 100)
    expected_ratio -= ambition_penalty

    # 프로젝트 불확실성.
    # 저예산/단기일수록 분산이 더 커진다.
    risk = (
        max(0.0, 1.0 - budget_factor) * 0.10
        + max(0.0, 1.0 - time_factor) * 0.12
        + max(0.0, 0.90 - tech_factor) * 0.05
    )
    random_variation = random.gauss(0, 0.025 + risk)

    achievement_ratio = max(0.55, min(1.05, expected_ratio + random_variation))

    # 각 항목별로 소폭의 독립 변동을 줘서 모든 능력치가 동일 비율로 끝나지 않게 한다.
    actuals = []
    for target in targets:
        stat_noise = random.gauss(0, 0.015 + risk * 0.25)
        stat_ratio = max(0.50, min(1.05, achievement_ratio + stat_noise))
        actuals.append(max(1, min(100, target * stat_ratio)))

    return {
        "performance": actuals[0],
        "camera": actuals[1],
        "battery": actuals[2],
        "achievement_ratio": achievement_ratio,
        "recommended_cost": recommended_cost,
        "recommended_months": recommended_months,
        "budget_ratio": budget_ratio,
        "time_ratio": time_ratio,
        "knowhow_level": knowhow_level,
        "knowhow_factor": knowhow_factor,
    }


def progress_product_development(company):
    done=[]
    for p in list(company.product_projects):
        p.remaining_months -= 1
        if p.remaining_months <= 0:
            outcome = product_development_outcome(company, p)

            new_product = Product(
                p.name,
                p.category,
                round(outcome["performance"], 1),
                round(outcome["camera"], 1),
                round(outcome["battery"], 1),
                p.target_price,
                8_000_000,
                True
            )

            # UI와 메시지에서 개발 결과를 확인할 수 있도록 프로젝트 객체에 결과 저장
            p.actual_performance = new_product.performance
            p.actual_camera = new_product.camera
            p.actual_battery = new_product.battery
            p.achievement_ratio = outcome["achievement_ratio"]
            p.recommended_cost = outcome["recommended_cost"]
            p.recommended_months = outcome["recommended_months"]

            company.products.append(new_product)

            avg_target=(p.target_performance+p.target_camera+p.target_battery)/3
            knowhow_gain=1.0 + max(0.0,avg_target-75)/50
            company.product_knowhow[p.category]=(
                company.product_knowhow.get(p.category,0.0)+knowhow_gain
            )

            p.status="완료"
            company.product_projects.remove(p)
            done.append(p)
    return done

def start_market_entry(company,state,market):
    if market.opened:
        return False,"이미 진출한 시장이다."
    if any(x.project_type=="시장 진출" and x.city==market.city for x in company.expansion_projects):
        return False,"이미 진출 프로젝트가 진행 중이다."

    cost = 220_000_000 + market.base_demand*1_500 + market.regulation*120_000_000
    months = max(2,min(12,int(2+market.base_demand/100_000+market.regulation*4)))

    if company.cash < cost:
        return False,"현금이 부족하다."
    company.cash -= cost
    company.last_investing_cash_flow -= cost
    pid = state["next_expansion_id"]; state["next_expansion_id"] += 1
    company.expansion_projects.append(ExpansionProject(
        pid,"시장 진출",market.country,market.city,cost,months,months
    ))
    return True,(cost,months)

def start_facility_project(company,state,city,kind):
    if city not in {m.city for m in company.markets if m.opened}:
        return False,"진출이 완료된 시장에서만 시설 건설이 가능하다."
    if any(
        p.project_type=="시설 건설" and p.city==city and p.facility_type==kind
        for p in company.expansion_projects
    ):
        return False,"같은 도시의 같은 시설을 이미 건설 중이다."

    existing = next((f for f in company.facilities if f.city==city and f.facility_type==kind),None)
    next_level = existing.level+1 if existing else 1
    base_cost = {"판매 거점":350e6,"R&D 센터":750e6,"생산시설":1_300e6}[kind]
    cost = base_cost*(1+(next_level-1)*.70)
    months = {"판매 거점":2,"R&D 센터":4,"생산시설":6}[kind] + (next_level-1)*2

    if company.cash < cost:
        return False,"현금이 부족하다."
    company.cash -= cost
    company.last_investing_cash_flow -= cost
    pid = state["next_expansion_id"]; state["next_expansion_id"] += 1
    company.expansion_projects.append(ExpansionProject(
        pid,"시설 건설","",city,cost,int(months),int(months),kind,next_level
    ))
    return True,(cost,int(months),next_level)

def progress_expansion_projects(company):
    done=[]
    for p in list(company.expansion_projects):
        p.remaining_months -= 1
        if p.remaining_months > 0:
            continue
        if p.project_type=="시장 진출":
            m=next(x for x in company.markets if x.country==p.country and x.city==p.city)
            m.opened=True
            m.local_marketing=max(m.local_marketing,3_000_000)
        elif p.project_type=="시설 건설":
            f=next((x for x in company.facilities if x.city==p.city and x.facility_type==p.facility_type),None)
            if f:
                f.level += 1
            else:
                company.facilities.append(Facility(p.city,p.facility_type,1))
            company.property_value += p.total_cost
        p.status="완료"
        company.expansion_projects.remove(p)
        done.append(p)
    return done

def eligible_hq_cities(company):
    required={"판매 거점","R&D 센터","생산시설"}
    cities={f.city for f in company.facilities}
    return sorted(
        city for city in cities
        if required.issubset({f.facility_type for f in company.facilities if f.city==city})
    )

def move_headquarters(company,city):
    if city==company.headquarters:
        return False,"현재 본사와 동일한 도시다."
    if city not in eligible_hq_cities(company):
        return False,"3종 핵심 시설이 모두 완공된 도시만 본사로 선택할 수 있다."
    market=next((m for m in company.markets if m.city==city),None)
    cost=max(2_000_000_000,company.market_cap*.03+company.total_assets*.02)
    if company.cash<cost:
        return False,f"현금 부족: {money_usd(cost)} 필요"
    company.cash-=cost
    company.last_investing_cash_flow-=cost
    company.headquarters=city
    return True,(cost,market.currency)

def loan_rate(company,years):
    maturity={1:.012,3:.008,5:.005,10:.002}.get(years,.006)
    crisis={0:0,1:.002,2:.006,3:.014,4:.028}.get(company.stock_crisis_level,0)
    finance_bonus=min(executive_bonus(company)["finance"]*.0025,.004)
    return max(.005,.031+RATING_PREMIUM[company.credit_rating]+maturity+crisis-finance_bonus)

def bond_rate(company,years):
    maturity={1:.015,3:.010,5:.006,7:.004,10:.002}.get(years,.006)
    crisis={0:0,1:.003,2:.008,3:.018,4:.035}.get(company.stock_crisis_level,0)
    finance_bonus=min(executive_bonus(company)["finance"]*.0025,.004)
    return max(.005,.023+RATING_PREMIUM[company.credit_rating]+maturity+crisis-finance_bonus)

def raise_bank_loan(company,state,amount,years):
    rate=loan_rate(company,years)
    did=state["next_debt_id"]; state["next_debt_id"]+=1
    company.debts.append(Debt(
        did,"은행 대출",float(amount),rate,years*12,years*12,
        state["year"],state["month"]
    ))
    company.cash+=amount
    company.last_financing_cash_flow+=amount
    return rate

def issue_bond(company,state,amount,years):
    rate=bond_rate(company,years)
    did=state["next_debt_id"]; state["next_debt_id"]+=1
    company.debts.append(Debt(
        did,"회사채",float(amount),rate,years*12,years*12,
        state["year"],state["month"]
    ))
    company.cash+=amount
    company.last_financing_cash_flow+=amount
    return rate

def issue_equity(company,amount):
    amount=float(amount)
    old_price=max(company.stock_price,.5)
    old_shares=max(company.shares_outstanding,1)
    old_market_cap=old_price*old_shares

    shares=amount/old_price
    issuance_ratio=amount/max(old_market_cap,1)

    dilution_pressure=min(
        0.22,
        0.35*issuance_ratio + 0.06*(issuance_ratio**0.5)
    )
    confidence_offset=0.0
    if company.cash < company.last_operating_expense*2:
        dilution_pressure=min(0.25,dilution_pressure+0.025)
    elif company.last_net_income > 0:
        confidence_offset=min(0.025,issuance_ratio*0.04)

    price_change=max(-0.25,min(0.03,-dilution_pressure+confidence_offset))
    company.stock_price=max(.5,old_price*(1+price_change))

    company.shares_outstanding+=shares
    company.cash+=amount
    company.last_financing_cash_flow+=amount
    return shares,price_change,issuance_ratio

def pay_dividend(company,amount):
    amount=min(float(amount),max(company.cash,0))
    company.cash-=amount
    company.retained_earnings-=amount
    company.dividends_paid_ytd+=amount
    company.last_financing_cash_flow-=amount
    return amount

def repurchase_shares(company,amount):
    amount=min(float(amount),max(company.cash*.8,0))
    shares=min(amount/max(company.stock_price,.5),company.shares_outstanding*.15)
    cost=shares*company.stock_price
    company.cash-=cost
    company.shares_outstanding-=shares
    company.shares_reacquired+=shares
    company.last_financing_cash_flow-=cost
    return shares,cost

def repay_debt(company,debt_id,amount):
    debt=next((d for d in company.debts if d.debt_id==debt_id),None)
    if not debt:
        return 0.0
    paid=min(float(amount),debt.principal,max(company.cash,0))
    debt.principal-=paid
    company.cash-=paid
    company.last_financing_cash_flow-=paid
    if debt.principal<=1:
        company.debts.remove(debt)
    return paid


def workforce_requirements(company):
    active_products=max(1,sum(1 for p in company.products if p.active))
    opened_markets=max(1,sum(1 for m in company.markets if m.opened))
    production_levels=sum(f.level for f in company.facilities if f.facility_type=="생산시설")
    sales_levels=sum(f.level for f in company.facilities if f.facility_type=="판매 거점")
    rnd_levels=sum(f.level for f in company.facilities if f.facility_type=="R&D 센터")
    revenue=max(0.0,company.last_revenue)
    return {
        "R&D":int(900+active_products*450+rnd_levels*300+revenue/40_000_000),
        "생산":int(1800+active_products*700+production_levels*900+revenue/22_000_000),
        "마케팅":int(320+active_products*160+opened_markets*45+revenue/85_000_000),
        "영업":int(380+opened_markets*120+sales_levels*160+revenue/70_000_000),
        "관리":int(300+opened_markets*55+active_products*70+company.employee_count/18),
    }

def workforce_effects(company):
    req=workforce_requirements(company)
    result={}
    for dept,needed in req.items():
        actual=max(0,int(company.employees.get(dept,0)))
        ratio=actual/max(needed,1)
        if ratio>=1:
            effectiveness=min(1.12,1+(ratio-1)*.10)
            shortage=0.0
        else:
            effectiveness=max(.35,ratio**.72)
            shortage=min(1.0,1-ratio)
        result[dept]={"actual":actual,"required":needed,"ratio":ratio,
                      "effectiveness":effectiveness,"shortage":shortage}
    return result

def executive_bonus(company):
    bonus={"finance":0.0,"operations":0.0,"marketing":0.0,"rnd":0.0}
    for e in company.executives:
        if e.status!="재직":
            continue
        power=(e.skill/100)*(0.7+e.loyalty/333)
        if e.specialty=="재무": bonus["finance"]+=power
        elif e.specialty=="운영": bonus["operations"]+=power
        elif e.specialty=="마케팅": bonus["marketing"]+=power
        elif e.specialty in ["R&D","기술"]: bonus["rnd"]+=power
    return bonus

def stock_crisis_step(company,messages):
    if company.stock_peak<=0:
        company.stock_peak=company.stock_price
    company.stock_peak=max(company.stock_peak,company.stock_price)
    drawdown=max(0.0,1-company.stock_price/max(company.stock_peak,0.01))
    company.stock_drawdown=drawdown

    level=0
    if drawdown>=.70: level=4
    elif drawdown>=.50: level=3
    elif drawdown>=.35: level=2
    elif drawdown>=.20: level=1
    company.stock_crisis_level=level

    # Phase 6.4: 낙폭 자체를 연속 변수로 사용한다.
    # 하락폭이 커질수록 주주 압력과 이사회 신뢰 악화가 비선형적으로 가속된다.
    base_pressure={0:0,1:18,2:40,3:68,4:92}[level]
    drawdown_pressure=max(0.0,(drawdown-.15))*105
    crisis_pressure=min(100,base_pressure+drawdown_pressure)

    pressure_weight=.28 + min(.22,drawdown*.25)
    company.shareholder_pressure=max(
        0,min(100,
            company.shareholder_pressure*(1-pressure_weight)
            + crisis_pressure*pressure_weight
        )
    )

    company.takeover_risk=max(0,min(100,drawdown*100 + max(0,55-company.credit_score)*.55))
    if level:
        confidence_loss={
            1:.55 + drawdown*1.2,
            2:1.15 + drawdown*1.8,
            3:2.10 + drawdown*2.7,
            4:3.60 + drawdown*4.0,
        }[level]
        company.board_confidence=max(0,company.board_confidence-confidence_loss)
        company.reputation=max(5,company.reputation-{1:.05,2:.15,3:.30,4:.50}[level])
        for e in company.key_employees:
            e.morale=max(0,e.morale-{1:.2,2:.5,3:.9,4:1.5}[level])
            e.loyalty=max(0,e.loyalty-{1:.05,2:.15,3:.35,4:.60}[level])
        if level>=3 and company.credit_score>0:
            company.credit_score=max(0,company.credit_score-.5)
    else:
        company.board_confidence=min(100,company.board_confidence+.25)
        company.shareholder_pressure=max(0,company.shareholder_pressure-1.0)

def check_ceo_dismissal(company):
    if getattr(company,"ceo_dismissal_protection",False):
        return False
    normal_case=(company.stock_drawdown>=.50 and company.board_confidence<=38 and company.shareholder_pressure>=48 and company.stock_crisis_level>=3)
    severe_case=(company.stock_drawdown>=.60 and company.board_confidence<=45 and company.shareholder_pressure>=42)
    catastrophic_case=(company.stock_drawdown>=.70 and company.board_confidence<=55)
    return bool(normal_case or severe_case or catastrophic_case)

def key_talent_step(company,messages):
    rnd_effect=0.0
    marketing_effect=0.0
    operations_effect=0.0
    for e in list(company.key_employees):
        if e.status!="재직": continue
        e.tenure_months+=1
        e.morale=max(0,min(100,e.morale + (0.35 if company.last_net_income>0 else -0.25)))
        contribution=(e.skill/100)*(e.morale/100)*(0.7+e.loyalty/300)
        if e.specialty in ["R&D","반도체"]: rnd_effect+=contribution
        elif e.specialty=="제품": operations_effect+=contribution
        elif e.specialty=="마케팅": marketing_effect+=contribution

        leave_risk=max(0,(45-e.loyalty)/700 + (40-e.morale)/600)
        if company.stock_crisis_level>=3: leave_risk+=.012
        if random.random()<min(.08,leave_risk):
            e.status="퇴사"
            messages.append(f"{company.name}: 핵심 인재 {e.name} 퇴사")
    company.technology=min(100,company.technology+rnd_effect*.025)
    company.reputation=min(100,company.reputation+marketing_effect*.02)
    return operations_effect

def choose_long_term_strategy(company,state):
    options=[]
    if company.cash>2.0e9:
        options+=["기술 리더십","글로벌 확장","제품 포트폴리오"]
    if company.total_debt>company.cash*.8 or company.last_net_income<0:
        options+=["재무 안정"]
    options+=["균형 성장","시장점유율 확대"]
    company.strategic_plan=random.choice(options)
    company.strategy_months_left=random.randint(18,36)
    company.strategy_target=f"{state['year']}-{state['month']:02d}"
    company.strategy_score=0.0

def execute_long_term_strategy(company,state):
    if company.tier not in ["대기업","중견기업"]:
        return
    if company.strategy_months_left<=0:
        choose_long_term_strategy(company,state)
    company.strategy_months_left-=1

    plan=company.strategic_plan
    if plan=="기술 리더십":
        company.rnd_budget=min(100e6,max(company.rnd_budget,company.last_revenue*.05,18e6))
        company.strategy_score+=company.technology/100
    elif plan=="재무 안정":
        company.rnd_budget=max(5e6,company.rnd_budget*.98)
        for p in company.products: p.marketing_budget*=.985
        company.strategy_score+=max(0,company.cash)/1e9*.05
    elif plan=="시장점유율 확대":
        for p in company.products: p.marketing_budget=min(35e6,max(p.marketing_budget,10e6)*1.025)
        company.strategy_score+=company.market_share*3
    elif plan=="제품 포트폴리오":
        company.strategy_score+=len(company.products)*.08
    elif plan=="글로벌 확장":
        unopened=[m for m in company.markets if not m.opened]
        if unopened and company.cash>2.5e9 and not company.expansion_projects and random.random()<.10:
            target=max(unopened,key=lambda m:m.base_demand)
            start_market_entry(company,state,target)
        company.strategy_score+=sum(m.opened for m in company.markets)*.03
    else:
        company.strategy_score+=max(0,company.last_net_income)/1e9*.1

def management_step(company,messages):
    b=executive_bonus(company)
    # 경영진 능력은 극단적 버프가 아니라 소폭의 지속 효과로 반영
    company.reputation=min(100,company.reputation+b["marketing"]*.025)
    company.board_confidence=min(100,company.board_confidence+b["finance"]*.015+b["operations"]*.012)
    if company.last_net_income<0:
        company.board_confidence=max(0,company.board_confidence-.35)
    if company.board_confidence<25:
        company.shareholder_pressure=min(100,company.shareholder_pressure+2)

def competitor_ai(company,state):
    execute_long_term_strategy(company,state)
    # detailed major-company behavior
    if company.tier in ["대기업","중견기업"]:
        company.rnd_budget=max(4e6,min(80e6,company.rnd_budget*(1.04 if company.last_net_income>=0 else .97)))
        for p in company.products:
            if company.last_net_income<0:
                p.marketing_budget*=.96
            else:
                p.marketing_budget=min(30e6,p.marketing_budget*1.02)
        active_projects = len(company.product_projects)
        product_pipeline = len(company.products) + active_projects
        dev_probability = 0.16
        if company.last_net_income > 80e6:
            dev_probability += 0.04
        elif company.last_net_income < 0:
            dev_probability -= 0.04

        if (
            product_pipeline < 4
            and active_projects < 1
            and company.cash > 1.0e9
            and random.random() < max(0.08, min(dev_probability, 0.20))
        ):
            p=company.products[0]
            budget=min(max(500e6,company.cash*0.06),1_200e6)
            months=random.choice([9,10,11,12,13])
            start_product_development(
                company,state,f"{company.name} Next","스마트폰",
                budget,months,
                min(100,p.performance+random.choice([3,4,5])),
                min(100,p.camera+random.choice([3,4,5])),
                min(100,p.battery+random.choice([2,3,4])),
                max(299,p.price+random.choice([-50,0,50,100]))
            )
    else:
        # simple SME/startup rules
        for p in company.products:
            p.marketing_budget=max(.5e6,min(8e6,p.marketing_budget*(1.03 if company.cash>100e6 else .90)))

def create_startup(state):
    serial=state["startup_serial"]; state["startup_serial"]+=1
    base_names=["PULSE","NEXA","VERTEX","LUMEN","ARC","QUANT","HELIOS","ION"]
    name=f"{random.choice(base_names)} {serial}"
    q=random.randint(48,74)
    product=Product(
        "Core Device","스마트폰",q,max(40,q-4),min(90,q+3),
        random.choice([349,449,549,649]),random.uniform(.8e6,3e6),True
    )
    c=Company(
        name=name,cash=random.uniform(90e6,320e6),
        shares_outstanding=50e6,stock_price=random.uniform(4,16),
        fixed_cost=8e6,variable_cost_ratio=.55,reputation=random.uniform(22,48),
        employees={"R&D":120,"생산":220,"마케팅":40,"영업":35,"관리":25},
        products=[product],key_employees=[],
        rnd_budget=3e6,technology=random.uniform(35,58),
        retained_earnings=20e6,property_value=40e6,inventory_value=15e6,
        markets=create_markets(),tier="스타트업",is_startup=True
    )
    city=random.choice(["서울","뉴욕","도쿄","베를린","베이징"])
    c.headquarters=city
    for m in c.markets:
        if m.city==city:
            m.opened=True
            m.local_marketing=1e6
    return c

def ecosystem_step(state):
    messages=state["messages"]
    survivors=[]
    for c in state["competitors"]:
        if c.tier in ["스타트업","성장기업"]:
            # Organic growth / deterioration
            if c.last_net_income > 0:
                c.reputation=min(90,c.reputation+random.uniform(.2,1.3))
            else:
                c.reputation=max(5,c.reputation-random.uniform(.2,1.0))

            # bankruptcy
            if c.cash < -20e6 or (c.cash < 20e6 and c.last_net_income < -10e6):
                messages.append(f"{c.name}: 유동성 위기로 파산")
                continue

            # promotion
            if c.tier=="스타트업" and (c.last_revenue>120e6 or c.market_cap>600e6):
                c.tier="성장기업"
                c.is_startup=False
                messages.append(f"{c.name}: 성장기업으로 승격")
        survivors.append(c)

    state["competitors"]=survivors

    # New startup generation
    if random.random() < .24 and len(state["competitors"]) < 16:
        c=create_startup(state)
        state["competitors"].append(c)
        messages.append(f"신규 스타트업 등장: {c.name}")

def acquisition_candidates(state):
    return [c for c in state["competitors"] if c.tier in ["스타트업","성장기업"]]

def acquisition_price(company):
    premium = 1.30 if company.tier=="스타트업" else 1.55
    basis=max(company.market_cap,company.last_revenue*2,company.cash,50e6)
    return basis*premium

def acquire_company(player,state,target_name):
    target=next((c for c in acquisition_candidates(state) if c.name==target_name),None)
    if not target:
        return False,"인수 가능한 대상이 아니다."
    price=acquisition_price(target)
    if player.cash<price:
        return False,f"현금 부족: {money_usd(price)} 필요"

    player.cash-=price
    player.last_investing_cash_flow-=price
    for prod in target.products:
        copied=Product(
            f"{target.name} {prod.name}",prod.category,prod.performance,
            prod.camera,prod.battery,prod.price,prod.marketing_budget,prod.active
        )
        player.products.append(copied)
    player.technology=min(100,player.technology+target.technology*.07)
    player.reputation=min(100,player.reputation+target.reputation*.03)
    state["competitors"].remove(target)
    return True,price

def advance_month(state):
    messages=[]
    state["messages"]=messages
    companies=[state["player"]]+state["competitors"]

    # AI decisions before operations
    for c in state["competitors"]:
        competitor_ai(c,state)

    # project progression
    for c in companies:
        for p in progress_expansion_projects(c):
            messages.append(f"{c.name}: {p.project_type} 완료 · {p.city}")
        for p in progress_product_development(c):
            messages.append(
                f"{c.name}: 신제품 {p.name} 개발 완료 · "
                f"목표 달성률 {getattr(p,'achievement_ratio',1.0):.1%} · "
                f"성능 {getattr(p,'actual_performance',0):.1f} / "
                f"카메라 {getattr(p,'actual_camera',0):.1f} / "
                f"배터리 {getattr(p,'actual_battery',0):.1f}"
            )
        for p in progress_rnd(c):
            messages.append(f"{c.name}: R&D {p.name} 완료")

    # sales + finance
    simulate_global_sales(companies,state)
    total_units=sum(sum(m.last_units for m in c.markets) for c in companies)

    for c in companies:
        update_financials(c)
        service_debt(c,messages)
        update_credit_rating(c)
        update_stock(c,state)
        stock_crisis_step(c,messages)
        key_talent_step(c,messages)
        management_step(c,messages)

        units=sum(m.last_units for m in c.markets)
        c.market_share=units/max(total_units,1)

        if c is state["player"] and check_ceo_dismissal(c):
            state["game_over"]=True
            state["game_over_reason"]="주가 폭락과 이사회 신임 상실로 CEO에서 해임됐다."
            messages.append(f"{c.name}: 이사회가 CEO 해임을 의결했다.")

        c.history.append({
            "period":f"{state['year']}-{state['month']:02d}",
            "revenue":c.last_revenue,
            "operating_profit":c.last_operating_profit,
            "net_income":c.last_net_income,
            "cash":c.cash,
            "debt":c.total_debt,
            "stock_price":c.stock_price,
            "credit_score":c.credit_score,
            "markets":sum(m.opened for m in c.markets),
            "products":len(c.products),
            "global_market_share":c.market_share,
            "drawdown":c.stock_drawdown,
            "board_confidence":c.board_confidence,
            "shareholder_pressure":c.shareholder_pressure,
        })

        c.last_investing_cash_flow=0.0
        c.last_financing_cash_flow=0.0

    # ecosystem after results
    ecosystem_step(state)

    # time
    state["month"]+=1
    if state["month"]>12:
        state["month"]=1
        state["year"]+=1

    if state["player"].cash < -500_000_000:
        state["game_over"]=True
        state["game_over_reason"]="플레이어 기업이 지급불능 상태에 빠졌다."
        messages.append("플레이어 기업이 지급불능 상태에 빠졌다.")
    return state
