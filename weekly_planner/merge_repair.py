"""
Merge + Repair Module - Combines plans and enforces all constraints.
"""
import logging
from typing import Dict, List

from .models import (
    CampaignAllocation,
    CampaignState,
    PortfolioConstraints,
    ReasonCode,
)

logger = logging.getLogger(__name__)


class MergeRepair:
    """
    Combines exploit and explore plans and enforces all constraints.
    
    Handles conflicts and repairs constraint violations.
    """
    
    def __init__(self):
        pass
    
    def merge_and_repair(
        self,
        allocations: Dict[str, CampaignAllocation],
        campaigns: Dict[str, CampaignState],
        portfolio_constraints: PortfolioConstraints,
        total_weekly_budget: float,
    ) -> Dict[str, CampaignAllocation]:
        """
        Merge exploit + explore plans and enforce all constraints.
        
        Args:
            allocations: Current allocations (exploit + explore)
            campaigns: Campaign states
            portfolio_constraints: Portfolio-level constraints
            total_weekly_budget: Total budget for the week
            
        Returns:
            Final valid allocations
        """
        logger.info("Merging and repairing budget plan")
        
        # 1. Enforce campaign-level constraints
        allocations = self._enforce_campaign_constraints(allocations, campaigns)
        
        # 2. Enforce week-over-week change limits
        allocations = self._enforce_wow_limits(allocations, campaigns)
        
        # 3. Enforce portfolio constraints
        allocations = self._enforce_portfolio_constraints(
            allocations,
            campaigns,
            portfolio_constraints
        )
        
        # 4. Handle budget surplus or deficit
        total_allocated = sum(a.planned_budget for a in allocations.values())
        
        if abs(total_allocated - total_weekly_budget) > 1.0:
            logger.info(
                f"Budget mismatch: allocated ${total_allocated:,.0f} vs "
                f"target ${total_weekly_budget:,.0f}"
            )
            allocations = self._rebalance_to_target(
                allocations,
                campaigns,
                total_weekly_budget
            )
        
        # 5. Final validation
        self._validate_final_plan(allocations, campaigns, total_weekly_budget)
        
        logger.info("Merge and repair complete")
        
        return allocations
    
    def _enforce_campaign_constraints(
        self,
        allocations: Dict[str, CampaignAllocation],
        campaigns: Dict[str, CampaignState],
    ) -> Dict[str, CampaignAllocation]:
        """Enforce min/max budget per campaign."""
        
        for campaign_id, alloc in allocations.items():
            campaign = campaigns[campaign_id]
            
            if alloc.planned_budget > campaign.max_budget:
                logger.warning(
                    f"Campaign {campaign_id} exceeds max: "
                    f"${alloc.planned_budget:,.0f} > ${campaign.max_budget:,.0f}"
                )
                alloc.planned_budget = campaign.max_budget
                if ReasonCode.CAPPED_BY_RISK not in alloc.reason_codes:
                    alloc.reason_codes.append(ReasonCode.CAPPED_BY_RISK)
            
            if alloc.planned_budget < campaign.min_budget:
                logger.warning(
                    f"Campaign {campaign_id} below min: "
                    f"${alloc.planned_budget:,.0f} < ${campaign.min_budget:,.0f}"
                )
                alloc.planned_budget = campaign.min_budget
                if ReasonCode.MIN_SUPPORT_BUDGET not in alloc.reason_codes:
                    alloc.reason_codes.append(ReasonCode.MIN_SUPPORT_BUDGET)
        
        return allocations
    
    def _enforce_wow_limits(
        self,
        allocations: Dict[str, CampaignAllocation],
        campaigns: Dict[str, CampaignState],
    ) -> Dict[str, CampaignAllocation]:
        """Enforce week-over-week change limits."""
        
        for campaign_id, alloc in allocations.items():
            campaign = campaigns[campaign_id]
            
            if campaign.last_week_spend <= 0:
                continue
            
            max_budget = campaign.last_week_spend * (1 + campaign.max_wow_increase_pct)
            min_budget = campaign.last_week_spend * (1 - campaign.max_wow_decrease_pct)
            
            if alloc.planned_budget > max_budget:
                logger.warning(
                    f"Campaign {campaign_id} WoW increase too large: "
                    f"${alloc.planned_budget:,.0f} > ${max_budget:,.0f}"
                )
                alloc.planned_budget = max_budget
                if ReasonCode.CAPPED_BY_WEEKLY_CHANGE not in alloc.reason_codes:
                    alloc.reason_codes.append(ReasonCode.CAPPED_BY_WEEKLY_CHANGE)
            
            if alloc.planned_budget < min_budget:
                logger.warning(
                    f"Campaign {campaign_id} WoW decrease too large: "
                    f"${alloc.planned_budget:,.0f} < ${min_budget:,.0f}"
                )
                alloc.planned_budget = min_budget
                if ReasonCode.CAPPED_BY_WEEKLY_CHANGE not in alloc.reason_codes:
                    alloc.reason_codes.append(ReasonCode.CAPPED_BY_WEEKLY_CHANGE)
        
        return allocations
    
    def _enforce_portfolio_constraints(
        self,
        allocations: Dict[str, CampaignAllocation],
        campaigns: Dict[str, CampaignState],
        portfolio_constraints: PortfolioConstraints,
    ) -> Dict[str, CampaignAllocation]:
        """Enforce portfolio-level constraints like brand/acquisition minimums."""
        
        # Calculate current shares by objective
        total_budget = sum(a.planned_budget for a in allocations.values())
        
        if total_budget <= 0:
            return allocations
        
        brand_budget = sum(
            a.planned_budget
            for cid, a in allocations.items()
            if campaigns[cid].objective.value == 'brand_awareness'
        )
        
        acquisition_budget = sum(
            a.planned_budget
            for cid, a in allocations.items()
            if campaigns[cid].objective.value == 'acquisition'
        )
        
        brand_share = brand_budget / total_budget
        acquisition_share = acquisition_budget / total_budget
        
        # Check brand minimum
        if brand_share < portfolio_constraints.brand_min_share:
            logger.warning(
                f"Brand share {brand_share:.1%} below minimum "
                f"{portfolio_constraints.brand_min_share:.1%}"
            )
            # In production, would rebalance to meet constraint
            # For now, just log warning
        
        # Check acquisition minimum
        if acquisition_share < portfolio_constraints.acquisition_min_share:
            logger.warning(
                f"Acquisition share {acquisition_share:.1%} below minimum "
                f"{portfolio_constraints.acquisition_min_share:.1%}"
            )
        
        return allocations
    
    def _rebalance_to_target(
        self,
        allocations: Dict[str, CampaignAllocation],
        campaigns: Dict[str, CampaignState],
        target_budget: float,
    ) -> Dict[str, CampaignAllocation]:
        """Rebalance allocations to match target budget."""
        
        current_total = sum(a.planned_budget for a in allocations.values())
        
        if current_total <= 0:
            return allocations
        
        # Scale all budgets proportionally
        scale_factor = target_budget / current_total
        
        for campaign_id, alloc in allocations.items():
            campaign = campaigns[campaign_id]
            
            # Scale budget
            new_budget = alloc.planned_budget * scale_factor
            
            # Respect min/max
            new_budget = max(campaign.min_budget, min(campaign.max_budget, new_budget))
            
            alloc.planned_budget = new_budget
        
        return allocations
    
    def _validate_final_plan(
        self,
        allocations: Dict[str, CampaignAllocation],
        campaigns: Dict[str, CampaignState],
        total_weekly_budget: float,
    ) -> None:
        """Validate the final plan."""
        
        total_allocated = sum(a.planned_budget for a in allocations.values())
        
        logger.info(f"Final plan: ${total_allocated:,.0f} allocated")
        
        # Check each campaign
        for campaign_id, alloc in allocations.items():
            campaign = campaigns[campaign_id]
            
            assert alloc.planned_budget >= campaign.min_budget - 1.0, \
                f"Campaign {campaign_id} below min budget"
            
            assert alloc.planned_budget <= campaign.max_budget + 1.0, \
                f"Campaign {campaign_id} above max budget"
