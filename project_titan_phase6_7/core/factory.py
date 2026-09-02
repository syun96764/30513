from .models import Company, Product, KeyEmployee, Executive, Facility
from .simulation import create_markets

def make_company(name, product, cash, shares, stock, rep, tech, tier="중견기업"):
    c=Company(
        name=name,cash=cash,shares_outstanding=shares,stock_price=stock,
        fixed_cost=45_000_000,variable_cost_ratio=.48,reputation=rep,
        employees={"R&D":1800,"생산":4000,"마케팅":600,"영업":700,"관리":500},
        products=[product],
        key_employees=[
            KeyEmployee("Alex Kim","CTO","R&D",88,180000,70,74,78),
            KeyEmployee("Jordan Lee","Product Director","제품",82,130000,72,76,66),
            KeyEmployee("Mina Park","Chief Engineer","반도체",86,145000,68,72,70),
        ],
        executives=[
            Executive("Daniel Han","CFO","재무",85,210000,72,74,42),
            Executive("Sophia Choi","COO","운영",82,195000,75,70,48),
            Executive("Ethan Jung","CMO","마케팅",79,175000,68,65,62),
        ],
        rnd_budget=15_000_000,technology=tech,
        property_value=2_200_000_000,inventory_value=600_000_000,
        retained_earnings=3_000_000_000,markets=create_markets(),tier=tier
    )
    c.stock_peak=c.stock_price
    c.product_knowhow[product.category]=1.0
    return c

def open_initial_market(company, city):
    company.headquarters=city
    for m in company.markets:
        if m.city==city:
            m.opened=True
            m.local_marketing=12_000_000
            break

def create_game():
    player=make_company(
        "TITAN Technologies",
        Product("TITAN One","스마트폰",78,75,82,699,12_000_000,True),
        5e9,500e6,50,65,68,"플레이어"
    )
    open_initial_market(player,"서울")
    player.facilities.extend([
        Facility("서울","R&D 센터",1),
        Facility("서울","생산시설",1),
        Facility("서울","판매 거점",1),
    ])

    nova=make_company(
        "NOVA Systems",
        Product("NOVA X","스마트폰",84,80,76,799,14_000_000,True),
        6e9,450e6,62,72,74,"대기업"
    )
    open_initial_market(nova,"뉴욕")

    orbit=make_company(
        "ORBIT Mobile",
        Product("ORBIT Pro","스마트폰",70,68,88,549,9_000_000,True),
        3.5e9,400e6,38,55,60,"중견기업"
    )
    open_initial_market(orbit,"도쿄")

    return {
        "version":"phase5_complete",
        "year":2010,"month":1,
        "player":player,
        "competitors":[nova,orbit],
        "market_catalog":create_markets(),
        "messages":[],
        "game_over":False,
        "next_debt_id":1,
        "next_expansion_id":1,
        "next_product_id":1,
        "next_rnd_id":1,
        "startup_serial":1,
    }
