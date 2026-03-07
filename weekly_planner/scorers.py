"""
Exploit and Explore Scorers - Score candidate spend increments.
"""
import logging
from typing import List, Dict
import numpy as np

from .models import (
    BucketTransition,
    CampaignState,
    SpendCandidate,
    RiskScore,
    PlanningContext,
)

logger = logging.getLogger(__name__)


class ExploitScorer:
    """
    Scores candidate spend increments for pure performance.
    
    Allocates next dollars where risk-adjusted marginal incremental revenue is highest.
    """
    
    def __init__(self, risk_aversion: float = 2.0):
        """
        Args:
            risk_aversion: Risk aversion parameter for exploit scoring
        """
        self.risk_aversion = risk_aversion
    
    def score_transitions(
        self,
        candidates: List[SpendCandidate],
        risk_scores: Dict[tuple, RiskScore],
        campaigns: Dict[str, CampaignState],
    ) -> List[BucketTransition]:
        """
        Score all possible bucket transitions for exploit allocation.
        
        For adjacent buckets b_{j-1} → b_j:
            Δμ = μ(b_j) - μ(b_{j-1})
            Δrisk = risk(b_j) - risk(b_{j-1})
            Score = Δμ - ρ × Δrisk
            
        Args:
            candidates: All spend candidates
            risk_scores: Risk scores by (campaign_id, bucket_index)
            campaigns: Campaign states by campaign_id
            
        Returns:
            List of scored BucketTransition objects
        """
        logger.info("Scoring exploit transitions")
        
        # Group candidates by campaign
        by_campaign = {}
        for candidate in candidates:
            if candidate.campaign_id not in by_campaign:
                by_campaign[candidate.campaign_id] = []
            by_campaign[candidate.campaign_id].append(candidate)
        
        # Sort each campaign's candidates by spend
        for campaign_id in by_campaign:
            by_campaign[campaign_id].sort(key=lambda c: c.spend_amount)
        
        transitions = []
        
        for campaign_id, campaign_candidates in by_campaign.items():
            for i in range(len(campaign_candidates) - 1):
                from_candidate = campaign_candidates[i]
                to_candidate = campaign_candidates[i + 1]
                
                # Calculate deltas
                delta_spend = to_candidate.spend_amount - from_candidate.spend_amount
                delta_revenue = (
                    to_candidate.expected_incremental_revenue
                    - from_candidate.expected_incremental_revenue
                )
                delta_uncertainty = (
                    to_candidate.uncertainty - from_candidate.uncertainty
                )
                
                # Risk-adjusted exploit score
                exploit_score = delta_revenue - self.risk_aversion * delta_uncertainty
                
                transition = BucketTransition(
                    campaign_id=campaign_id,
                    from_bucket_index=from_candidate.bucket_index,
                    to_bucket_index=to_candidate.bucket_index,
                    from_spend=from_candidate.spend_amount,
                    to_spend=to_candidate.spend_amount,
                    delta_spend=delta_spend,
                    delta_revenue=delta_revenue,
                    delta_risk=delta_uncertainty,
                    exploit_score=exploit_score,
                    explore_score=0.0,  # Set by ExploreScorer
                )
                
                transitions.append(transition)
        
        logger.info(f"Scored {len(transitions)} exploit transitions")
        
        return transitions


class ExploreScorer:
    """
    Scores candidate spend increments for exploration/information value.
    
    Intentionally buys information for next week where:
    - Uncertainty is high
    - Scalable upside exists
    - Learning would likely change future allocation
    """
    
    def __init__(
        self,
        exploration_bonus: float = 1.0,
        min_uncertainty_threshold: float = 100.0,
    ):
        """
        Args:
            exploration_bonus: Bonus parameter β for uncertainty
            min_uncertainty_threshold: Minimum uncertainty to consider exploring
        """
        self.exploration_bonus = exploration_bonus
        self.min_uncertainty_threshold = min_uncertainty_threshold
    
    def score_transitions(
        self,
        transitions: List[BucketTransition],
        candidates: Dict[tuple, SpendCandidate],
        campaigns: Dict[str, CampaignState],
    ) -> List[BucketTransition]:
        """
        Add exploration scores to transitions.
        
        Score = Δσ × DecisionImpact
        
        Where DecisionImpact is high when:
        - Campaign could absorb more budget later
        - Uncertainty is near a likely future operating point
        - Campaign is strategically important
        
        Args:
            transitions: Transitions with exploit scores
            candidates: Candidate lookup by (campaign_id, bucket_index)
            campaigns: Campaign states
            
        Returns:
            Transitions with explore_score populated
        """
        logger.info("Scoring explore transitions")
        
        for transition in transitions:
            campaign = campaigns.get(transition.campaign_id)
            if not campaign:
                continue
            
            # Get to_candidate for this transition
            to_key = (transition.campaign_id, transition.to_bucket_index)
            to_candidate = candidates.get(to_key)
            
            if not to_candidate:
                continue
            
            # Only explore where uncertainty is meaningful
            if to_candidate.uncertainty < self.min_uncertainty_threshold:
                transition.explore_score = 0.0
                continue
            
            # Calculate decision impact
            # Higher if campaign has headroom and strategic value
            headroom_ratio = (
                (campaign.max_budget - transition.to_spend)
                / max(campaign.max_budget, 1)
            )
            
            strategic_multiplier = 2.0 if campaign.must_run_flag else 1.0
            
            decision_impact = (
                0.5  # Base impact
                + 0.3 * headroom_ratio  # More headroom = higher impact
                + 0.2 * strategic_multiplier  # Strategic campaigns matter more
            )
            
            # Exploration score
            explore_score = (
                transition.delta_risk * self.exploration_bonus * decision_impact
            )
            
            transition.explore_score = explore_score
        
        return transitions
    
    def get_top_exploration_opportunities(
        self,
        transitions: List[BucketTransition],
        top_k: int = 20,
    ) -> List[BucketTransition]:
        """Get top exploration opportunities by explore_score."""
        sorted_transitions = sorted(
            transitions,
            key=lambda t: t.explore_score,
            reverse=True
        )
        return sorted_transitions[:top_k]
