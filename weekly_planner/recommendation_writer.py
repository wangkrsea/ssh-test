"""
Recommendation Writer - Produces final outputs and audit logs.
"""
import logging
from datetime import date
from typing import Dict

from .models import (
    CampaignAllocation,
    PacingDecision,
    PlanningContext,
    WeeklyBudgetPlan,
)

logger = logging.getLogger(__name__)


class RecommendationWriter:
    """
    Produces final campaign budgets, expected revenues, risk summaries,
    reason codes, and audit metadata.
    """
    
    def __init__(self):
        pass
    
    def write_plan(
        self,
        run_id: str,
        week_start: date,
        allocations: Dict[str, CampaignAllocation],
        pacing_decision: PacingDecision,
        context: PlanningContext,
        planner_version: str,
    ) -> WeeklyBudgetPlan:
        """
        Generate final weekly budget plan with all metadata.
        
        Args:
            run_id: Unique run identifier
            week_start: Planning week start date
            allocations: Final campaign allocations
            pacing_decision: Pacing engine output
            context: Planning context
            planner_version: Version of planner software
            
        Returns:
            Complete WeeklyBudgetPlan
        """
        logger.info("Writing final recommendations")
        
        # Calculate totals
        total_weekly_budget = pacing_decision.total_weekly_budget
        total_exploit = sum(a.exploit_budget for a in allocations.values())
        total_explore = sum(a.explore_budget for a in allocations.values())
        
        total_expected_revenue = sum(
            a.expected_incremental_revenue for a in allocations.values()
        )
        
        # Calculate downside summary (weighted average of p10)
        if allocations:
            downside_summary = sum(
                a.p10_incremental_revenue for a in allocations.values()
            ) / len(allocations)
        else:
            downside_summary = 0.0
        
        # Collect model versions
        model_versions = {}
        for campaign_id, predictions in context.predictions.items():
            if predictions:
                model_versions[campaign_id] = predictions[0].model_version
        
        # Create plan
        plan = WeeklyBudgetPlan(
            run_id=run_id,
            week_start=week_start,
            total_weekly_budget=total_weekly_budget,
            exploit_budget=total_exploit,
            explore_budget=total_explore,
            expected_total_incremental_revenue=total_expected_revenue,
            downside_summary=downside_summary,
            pacing_status=pacing_decision.pacing_status,
            campaign_allocations=list(allocations.values()),
            planner_version=planner_version,
            model_versions=model_versions,
            constraint_set_version="1.0",
            execution_metadata={
                'total_campaigns': len(allocations),
                'weeks_remaining': context.portfolio_state.weeks_remaining,
                'seasonality_index': context.week_context.seasonality_index,
            },
        )
        
        logger.info(
            f"Plan summary: ${total_weekly_budget:,.0f} total "
            f"(${total_exploit:,.0f} exploit, ${total_explore:,.0f} explore), "
            f"expected revenue: ${total_expected_revenue:,.0f}"
        )
        
        return plan
    
    def format_reason_codes(self, allocations: Dict[str, CampaignAllocation]) -> Dict[str, list]:
        """Format reason codes for export."""
        return {
            campaign_id: [rc.value for rc in alloc.reason_codes]
            for campaign_id, alloc in allocations.items()
        }
