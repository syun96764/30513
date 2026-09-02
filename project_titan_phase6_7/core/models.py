from dataclasses import dataclass, field

@dataclass
class Product:
    name: str
    category: str
    performance: float
    camera: float
    battery: float
    price: float
    marketing_budget: float = 0.0
    active: bool = True

@dataclass
class ProductDevelopment:
    project_id: int
    name: str
    category: str
    total_cost: float
    remaining_months: int
    total_months: int
    target_performance: float
    target_camera: float
    target_battery: float
    target_price: float
    status: str = "개발 중"

@dataclass
class KeyEmployee:
    name: str
    role: str
    specialty: str
    skill: float
    salary: float
    loyalty: float
    morale: float = 70.0
    influence: float = 50.0
    tenure_months: int = 0
    status: str = "재직"

@dataclass
class Executive:
    name: str
    role: str
    specialty: str
    skill: float
    salary: float
    loyalty: float
    reputation: float = 60.0
    risk_tolerance: float = 50.0
    status: str = "재직"

@dataclass
class RnDProject:
    project_id: int
    name: str
    target: str
    total_cost: float
    progress: float = 0.0
    status: str = "진행 중"

@dataclass
class Debt:
    debt_id: int
    debt_type: str
    principal: float
    interest_rate: float
    remaining_months: int
    original_months: int
    issued_year: int
    issued_month: int

@dataclass
class Market:
    country: str
    city: str
    currency: str
    fx_per_usd: float
    base_demand: float
    premium_share: float
    mass_share: float
    budget_share: float
    tax_rate: float
    regulation: float
    opened: bool = False
    local_marketing: float = 0.0
    last_revenue_usd: float = 0.0
    last_units: float = 0.0
    last_share: float = 0.0

@dataclass
class Facility:
    city: str
    facility_type: str
    level: int = 1

@dataclass
class ExpansionProject:
    project_id: int
    project_type: str
    country: str
    city: str
    total_cost: float
    remaining_months: int
    total_months: int
    facility_type: str = ""
    target_level: int = 1
    status: str = "진행 중"

@dataclass
class Company:
    name: str
    cash: float
    shares_outstanding: float
    stock_price: float
    fixed_cost: float
    variable_cost_ratio: float
    reputation: float
    employees: dict
    products: list = field(default_factory=list)
    key_employees: list = field(default_factory=list)
    rnd_budget: float = 0.0
    rnd_projects: list = field(default_factory=list)
    product_projects: list = field(default_factory=list)
    technology: float = 50.0
    debts: list = field(default_factory=list)
    retained_earnings: float = 0.0
    property_value: float = 0.0
    inventory_value: float = 0.0
    dividends_paid_ytd: float = 0.0
    shares_reacquired: float = 0.0
    markets: list = field(default_factory=list)
    facilities: list = field(default_factory=list)
    expansion_projects: list = field(default_factory=list)
    headquarters: str = "서울"
    tier: str = "주요 경쟁사"
    is_startup: bool = False
    last_revenue: float = 0.0
    last_cogs: float = 0.0
    last_operating_expense: float = 0.0
    last_operating_profit: float = 0.0
    last_interest_expense: float = 0.0
    last_tax: float = 0.0
    last_net_income: float = 0.0
    last_operating_cash_flow: float = 0.0
    last_investing_cash_flow: float = 0.0
    last_financing_cash_flow: float = 0.0
    market_share: float = 0.0
    credit_rating: str = "A"
    credit_score: float = 75.0
    history: list = field(default_factory=list)
    executives: list = field(default_factory=list)
    board_confidence: float = 70.0
    shareholder_pressure: float = 0.0
    stock_peak: float = 0.0
    stock_drawdown: float = 0.0
    stock_crisis_level: int = 0
    takeover_risk: float = 0.0
    ceo_dismissal_protection: bool = False
    strategic_plan: str = "균형 성장"
    strategy_months_left: int = 0
    strategy_target: str = ""
    strategy_score: float = 0.0
    product_knowhow: dict = field(default_factory=dict)

    @property
    def market_cap(self):
        return self.stock_price * self.shares_outstanding

    @property
    def total_debt(self):
        return sum(d.principal for d in self.debts)

    @property
    def total_assets(self):
        return self.cash + self.inventory_value + self.property_value

    @property
    def total_equity(self):
        return self.total_assets - self.total_debt

    @property
    def enterprise_value(self):
        return self.market_cap + self.total_debt - self.cash

    @property
    def employee_count(self):
        return sum(self.employees.values())

    @property
    def employee_cost(self):
        rates = {"R&D": 3000, "생산": 1700, "마케팅": 2300, "영업": 2100, "관리": 1900}
        general = sum(self.employees.get(d, 0) * rates.get(d, 2000) for d in self.employees)
        key = sum(e.salary for e in self.key_employees)
        return general + key
