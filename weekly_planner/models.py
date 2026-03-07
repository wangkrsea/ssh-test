"""
Data models for the Weekly Planner system.
"""
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional
from enum import Enum


class CampaignObjective(Enum):
    BRAND_AWARENESS = "brand_awareness"
    ACQUISITION = "acquisition"
    RETENTION = "retention"
    CONVERSION = "conversion"


class BidStrategyType(Enum):
    TARGET_ROAS = "target_roas"
    TARGET_CPA = "target_cpa"
    MAXIMIZE_CONVERSIONS = "maximize_conversions"
    MANUAL_CPC = "manual_cpc"


class ReasonCode(Enum):
    HIGH_CONFIDENCE_WINNER = "HIGH_CONFIDENCE_WINNER"
    EXPLORE_UNCERTAIN_UPSIDE = "EXPLORE_UNCERTAIN_UPSIDE"
    MIN_SUPPORT_BUDGET = "MIN_SUPPORT_BUDGET"
    CAPPED_BY_RISK = "CAPPED_BY_RISK"
    CAPPED_BY_WEEKLY_CHANGE = "CAPPED_BY_WEEKLY_CHANGE"
    PACING_REDUCTION = "PACING_REDUCTION"
    STRATEGIC_MUST_RUN = "STRATEGIC_MUST_RUN"


@dataclass
class CampaignPrediction:
    """Model prediction for a specific campaign and spend bucket."""
    campaign_id: str
    spend_bucket: float
    expected_incremental_revenue: float
    p10_incremental_revenue: float
    p50_incremental_revenue: float
    p90_incremental_revenue: float
    marginal_incremental_revenue: float
    uncertainty: float
    recommended_min_spend: Optional[float] = None
    recommended_max_spend: Optional[float] = None
    model_version: str = ""


@dataclass
class CampaignState:
    """Current state and constraints for a campaign."""
    campaign_id: str
    campaign_type: str
    objective: CampaignObjective
    current_budget: float
    last_week_spend: float
    min_budget: float
    max_budget: float
    must_run_flag: bool
    campaign_family: str
    bid_strategy_type: BidStrategyType
    target_roas: Optional[float] = None
    target_cpa: Optional[float] = None
    max_wow_increase_pct: float = 0.5  # 50% max increase
    max_wow_decrease_pct: float = 0.3  # 30% max decrease


@dataclass
class WeekContext:
    """Business context for the planning week."""
    week_start: date
    promo_intensity: float  # 0-1 scale
    seasonality_index: float  # multiplicative factor
    inventory_readiness: float  # 0-1 scale
    is_holiday: bool = False
    is_launch_week: bool = False
    product_priority: str = "normal"


@dataclass
class PortfolioState:
    """Overall portfolio budget state."""
    annual_budget: float
    ytd_actual_spend: float
    remaining_annual_budget: float
    current_fiscal_week: int
    weeks_remaining: int
    pacing_target_monthly: Dict[int, float] = field(default_factory=dict)


@dataclass
class PortfolioConstraints:
    """Portfolio-level allocation constraints."""
    brand_min_share: float = 0.2  # At least 20% to brand
    acquisition_min_share: float = 0.3  # At least 30% to acquisition
    max_exploration_share: float = 0.15  # Max 15% explore
    market_caps: Dict[str, float] = field(default_factory=dict)
    strategic_campaign_floors: Dict[str, float] = field(default_factory=dict)


@dataclass
class PlanningContext:
    """Complete context for a planning run."""
    week_start: date
    remaining_annual_budget: float
    portfolio_state: PortfolioState
    portfolio_constraints: PortfolioConstraints
    campaigns: List[CampaignState]
    predictions: Dict[str, List[CampaignPrediction]]  # campaign_id -> predictions
    week_context: WeekContext


@dataclass
class SpendCandidate:
    """A candidate spend bucket for a campaign."""
    campaign_id: str
    spend_amount: float
    bucket_index: int
    expected_incremental_revenue: float
    uncertainty: float
    p10: float
    p90: float
    marginal_gain: float


@dataclass
class RiskScore:
    """Risk-adjusted scoring for a spend candidate."""
    campaign_id: str
    bucket_index: int
    spend_amount: float
    risk_adjusted_utility: float
    downside_score: float
    is_safe: bool
    raw_expected_revenue: float
    uncertainty_penalty: float


@dataclass
class BucketTransition:
    """Represents moving from one spend bucket to the next."""
    campaign_id: str
    from_bucket_index: int
    to_bucket_index: int
    from_spend: float
    to_spend: float
    delta_spend: float
    delta_revenue: float
    delta_risk: float
    exploit_score: float
    explore_score: float


@dataclass
class CampaignAllocation:
    """Final budget allocation for a campaign."""
    campaign_id: str
    planned_budget: float
    exploit_budget: float
    explore_budget: float
    expected_incremental_revenue: float
    p10_incremental_revenue: float
    p90_incremental_revenue: float
    marginal_return: float
    reason_codes: List[ReasonCode]


@dataclass
class WeeklyBudgetPlan:
    """Complete weekly budget plan output."""
    run_id: str
    week_start: date
    total_weekly_budget: float
    exploit_budget: float
    explore_budget: float
    expected_total_incremental_revenue: float
    downside_summary: float
    pacing_status: str
    campaign_allocations: List[CampaignAllocation]
    planner_version: str
    model_versions: Dict[str, str]
    constraint_set_version: str
    execution_metadata: Dict[str, any] = field(default_factory=dict)


@dataclass
class PacingDecision:
    """Output from the pacing engine."""
    total_weekly_budget: float
    base_weekly_budget: float
    smoothed_adjustment: float
    pacing_status: str  # "ahead", "on_pace", "behind"
    weeks_remaining: int
    seasonality_weight: float
