"""
Budget Allocators - Allocate exploit and explore budgets to campaigns.
"""
import logging
from typing import List, Dict, Set
from collections import defaultdict

from .models import (
    BucketTransition,
    CampaignAllocation,
    CampaignState,
    SpendCandidate,
    ReasonCode,
)

logger = logging.getLogger(__name__)


class BudgetSplitter:
    """
    Splits weekly budget into exploit and explore pools.
    """
    
    def __init__(
        self,
        default_explore_share: float = 0.10,
        min_explore_share: float = 0.05,
        max_explore_share: float = 0.20,
    ):
        """
        Args:
            default_explore_share: Default exploration share (e.g., 10%)
            min_explore_share: Minimum exploration share
            max_explore_share: Maximum exploration share
        """
        self.default_explore_share = default_explore_share
        self.min_explore_share = min_explore_share
        self.max_explore_share = max_explore_share
    
    def split_budget(
        self,
        total_budget: float,
        portfolio_uncertainty: float = None,
    ) -> tuple[float, float]:
        """
        Split budget into exploit and explore pools.
        
        MVP: Fixed split (e.g., 90/10)
        Advanced: Dynamic based on portfolio uncertainty
        
        Args:
            total_budget: Total weekly budget
            portfolio_uncertainty: Optional uncertainty measure for dynamic split
            
        Returns:
            (exploit_budget, explore_budget)
        """
        # For MVP, use fixed split
        explore_share = self.default_explore_share
        
        # TODO: In advanced version, adjust based on portfolio_uncertainty
        # if portfolio_uncertainty is not None:
        #     explore_share = self._calculate_dynamic_share(portfolio_uncertainty)
        
        explore_share = max(
            self.min_explore_share,
            min(self.max_explore_share, explore_share)
        )
        
        explore_budget = total_budget * explore_share
        exploit_budget = total_budget - explore_budget
        
        logger.info(
            f"Split budget: ${exploit_budget:,.0f} exploit ({(1-explore_share)*100:.1f}%), "
            f"${explore_budget:,.0f} explore ({explore_share*100:.1f}%)"
        )
        
        return exploit_budget, explore_budget


class ExploitAllocator:
    """
    Allocates exploit budget to maximize risk-adjusted incremental revenue.
    
    Uses greedy marginal allocation algorithm.
    """
    
    def __init__(self):
        pass
    
    def allocate(
        self,
        exploit_budget: float,
        transitions: List[BucketTransition],
        campaigns: Dict[str, CampaignState],
        candidates: Dict[tuple, SpendCandidate],
    ) -> Dict[str, CampaignAllocation]:
        """
        Allocate exploit budget greedily by highest exploit score.
        
        Algorithm:
        1. Start all campaigns at required minimums or lowest available bucket
        2. Repeatedly assign next budget to highest-scoring transition
        3. Stop when budget exhausted or no valid transitions remain
        
        Args:
            exploit_budget: Budget available for exploitation
            transitions: All possible bucket transitions with scores
            campaigns: Campaign states
            candidates: Spend candidates lookup
            
        Returns:
            Dict of campaign_id -> CampaignAllocation
        """
        logger.info(f"Allocating ${exploit_budget:,.0f} exploit budget")
        
        # Track current bucket for each campaign
        current_buckets = {}  # campaign_id -> bucket_index
        spent = 0.0
        
        # Initialize with minimum budgets or lowest available bucket
        allocations = {}
        for campaign_id, campaign in campaigns.items():
            # Find lowest bucket that satisfies min budget
            campaign_candidates = [
                (idx, cand) for (cid, idx), cand in candidates.items()
                if cid == campaign_id and cand.spend_amount >= campaign.min_budget
            ]
            
            if campaign_candidates:
                # Sort by spend amount and take the lowest
                campaign_candidates.sort(key=lambda x: x[1].spend_amount)
                bucket_idx, start_candidate = campaign_candidates[0]
                
                current_buckets[campaign_id] = bucket_idx
                spent += start_candidate.spend_amount
                
                allocations[campaign_id] = CampaignAllocation(
                    campaign_id=campaign_id,
                    planned_budget=start_candidate.spend_amount,
                    exploit_budget=start_candidate.spend_amount,
                    explore_budget=0.0,
                    expected_incremental_revenue=start_candidate.expected_incremental_revenue,
                    p10_incremental_revenue=start_candidate.p10,
                    p90_incremental_revenue=start_candidate.p90,
                    marginal_return=start_candidate.marginal_gain,
                    reason_codes=[ReasonCode.MIN_SUPPORT_BUDGET]
                    if campaign.must_run_flag
                    else [],
                )
        
        # Sort transitions by exploit score
        sorted_transitions = sorted(
            transitions,
            key=lambda t: t.exploit_score,
            reverse=True
        )
        
        # Greedy allocation
        applied_count = 0
        for transition in sorted_transitions:
            # Check if this transition is valid given current state
            campaign_id = transition.campaign_id
            
            if campaign_id not in current_buckets:
                logger.debug(f"Skipping transition for {campaign_id}: not in current_buckets")
                continue
            
            if current_buckets[campaign_id] != transition.from_bucket_index:
                # Not at the right starting bucket
                logger.debug(
                    f"Skipping transition for {campaign_id}: "
                    f"at bucket {current_buckets[campaign_id]}, need {transition.from_bucket_index}"
                )
                continue
            
            # Check if we have budget
            if spent + transition.delta_spend > exploit_budget:
                logger.debug(
                    f"Skipping transition for {campaign_id}: "
                    f"would exceed budget (${spent + transition.delta_spend:,.0f} > ${exploit_budget:,.0f})"
                )
                continue
            
            # Check campaign constraints
            campaign = campaigns[campaign_id]
            new_spend = transition.to_spend
            
            # Check max budget
            if new_spend > campaign.max_budget:
                logger.debug(f"Skipping transition for {campaign_id}: exceeds max budget")
                continue
            
            # Check week-over-week change
            if campaign.last_week_spend > 0:
                wow_change = (new_spend - campaign.last_week_spend) / campaign.last_week_spend
                if wow_change > campaign.max_wow_increase_pct:
                    logger.debug(
                        f"Skipping transition for {campaign_id}: "
                        f"WoW increase too large ({wow_change:.1%} > {campaign.max_wow_increase_pct:.1%})"
                    )
                    continue
                if wow_change < -campaign.max_wow_decrease_pct:
                    logger.debug(
                        f"Skipping transition for {campaign_id}: "
                        f"WoW decrease too large ({wow_change:.1%} < -{campaign.max_wow_decrease_pct:.1%})"
                    )
                    continue
            
            # Allocate this transition
            spent += transition.delta_spend
            current_buckets[campaign_id] = transition.to_bucket_index
            applied_count += 1
            
            logger.debug(
                f"Applied transition for {campaign_id}: "
                f"${transition.from_spend:,.0f} → ${transition.to_spend:,.0f}, "
                f"score={transition.exploit_score:,.0f}"
            )
            
            # Update allocation
            alloc = allocations[campaign_id]
            alloc.planned_budget = new_spend
            alloc.exploit_budget = new_spend
            
            # Get candidate for revenue estimate
            to_key = (campaign_id, transition.to_bucket_index)
            to_candidate = candidates.get(to_key)
            if to_candidate:
                alloc.expected_incremental_revenue = to_candidate.expected_incremental_revenue
                alloc.p10_incremental_revenue = to_candidate.p10
                alloc.p90_incremental_revenue = to_candidate.p90
                alloc.marginal_return = to_candidate.marginal_gain
            
            if ReasonCode.HIGH_CONFIDENCE_WINNER not in alloc.reason_codes:
                alloc.reason_codes.append(ReasonCode.HIGH_CONFIDENCE_WINNER)
        
        logger.info(
            f"Allocated ${spent:,.0f} of ${exploit_budget:,.0f} exploit budget "
            f"({applied_count} transitions applied)"
        )
        
        return allocations
    
    def _find_bucket_for_spend(
        self,
        campaign_id: str,
        target_spend: float,
        candidates: Dict[tuple, SpendCandidate],
    ) -> int:
        """Find the bucket index closest to target spend."""
        campaign_candidates = [
            (idx, cand) for (cid, idx), cand in candidates.items()
            if cid == campaign_id
        ]
        
        if not campaign_candidates:
            return None
        
        # Find closest bucket
        best_idx = None
        best_diff = float('inf')
        for idx, cand in campaign_candidates:
            diff = abs(cand.spend_amount - target_spend)
            if diff < best_diff:
                best_diff = diff
                best_idx = idx
        
        return best_idx


class ExploreAllocator:
    """
    Allocates exploration budget safely.
    
    Prioritizes uncertain but scalable campaigns with safety filters.
    """
    
    def __init__(
        self,
        max_explore_per_campaign_pct: float = 0.3,
        max_risky_budget_pct: float = 0.5,
    ):
        """
        Args:
            max_explore_per_campaign_pct: Max explore budget per campaign as % of explore pool
            max_risky_budget_pct: Max % of explore budget on risky opportunities
        """
        self.max_explore_per_campaign_pct = max_explore_per_campaign_pct
        self.max_risky_budget_pct = max_risky_budget_pct
    
    def allocate(
        self,
        explore_budget: float,
        transitions: List[BucketTransition],
        current_allocations: Dict[str, CampaignAllocation],
        campaigns: Dict[str, CampaignState],
        candidates: Dict[tuple, SpendCandidate],
    ) -> Dict[str, CampaignAllocation]:
        """
        Allocate exploration budget safely.
        
        Args:
            explore_budget: Budget available for exploration
            transitions: All transitions with explore scores
            current_allocations: Current exploit allocations
            campaigns: Campaign states
            candidates: Spend candidates lookup
            
        Returns:
            Updated allocations with explore budget added
        """
        logger.info(f"Allocating ${explore_budget:,.0f} explore budget")
        
        # Sort by explore score
        sorted_transitions = sorted(
            transitions,
            key=lambda t: t.explore_score,
            reverse=True
        )
        
        spent = 0.0
        explore_per_campaign = defaultdict(float)
        max_per_campaign = explore_budget * self.max_explore_per_campaign_pct
        
        for transition in sorted_transitions:
            campaign_id = transition.campaign_id
            
            # Check if we already allocated explore budget to this campaign
            if explore_per_campaign[campaign_id] >= max_per_campaign:
                continue
            
            # Check if current allocation is at from_bucket
            alloc = current_allocations.get(campaign_id)
            if not alloc:
                continue
            
            # Get current bucket index
            from_key = (campaign_id, transition.from_bucket_index)
            from_candidate = candidates.get(from_key)
            
            if not from_candidate:
                continue
            
            # Check if current planned budget matches from_spend
            if abs(alloc.planned_budget - transition.from_spend) > 1.0:
                continue
            
            # Check budget availability
            if spent + transition.delta_spend > explore_budget:
                continue
            
            # Check campaign constraints
            campaign = campaigns[campaign_id]
            new_spend = alloc.planned_budget + transition.delta_spend
            
            if new_spend > campaign.max_budget:
                continue
            
            # Allocate explore budget
            spent += transition.delta_spend
            explore_per_campaign[campaign_id] += transition.delta_spend
            
            # Update allocation
            alloc.planned_budget = new_spend
            alloc.explore_budget += transition.delta_spend
            
            # Update revenue estimates
            to_key = (campaign_id, transition.to_bucket_index)
            to_candidate = candidates.get(to_key)
            if to_candidate:
                alloc.expected_incremental_revenue = to_candidate.expected_incremental_revenue
                alloc.p10_incremental_revenue = to_candidate.p10
                alloc.p90_incremental_revenue = to_candidate.p90
            
            if ReasonCode.EXPLORE_UNCERTAIN_UPSIDE not in alloc.reason_codes:
                alloc.reason_codes.append(ReasonCode.EXPLORE_UNCERTAIN_UPSIDE)
        
        logger.info(f"Allocated ${spent:,.0f} of ${explore_budget:,.0f} explore budget")
        
        return current_allocations
