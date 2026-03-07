"""
Weekly Planner - Budget optimization service for Google Ads campaigns.

Main entry point for the weekly planning system.
"""

from .orchestrator import WeeklyPlannerOrchestrator
from .models import (
    WeeklyBudgetPlan,
    CampaignAllocation,
    PlanningContext,
    ReasonCode,
)

__version__ = "1.0.0"

__all__ = [
    "WeeklyPlannerOrchestrator",
    "WeeklyBudgetPlan",
    "CampaignAllocation",
    "PlanningContext",
    "ReasonCode",
]
