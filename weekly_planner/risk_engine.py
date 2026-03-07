"""
Risk Engine - Transforms uncertainty into optimizer-usable risk measures.
"""
import logging
from typing import List, Dict

from .models import CampaignPrediction, RiskScore, SpendCandidate

logger = logging.getLogger(__name__)


class RiskEngine:
    """
    Transforms raw uncertainty into risk-adjusted utility scores.
    
    Uses mean-variance utility with optional downside constraints.
    """
    
    def __init__(
        self,
        risk_aversion: float = 2.0,
        downside_threshold_multiplier: float = 0.8,
    ):
        """
        Args:
            risk_aversion: Risk aversion parameter ρ (higher = more conservative)
            downside_threshold_multiplier: Multiplier for p10 downside checks
        """
        self.risk_aversion = risk_aversion
        self.downside_threshold_multiplier = downside_threshold_multiplier
    
    def score_candidates(
        self,
        candidates: List[SpendCandidate],
    ) -> List[RiskScore]:
        """
        Calculate risk-adjusted scores for spend candidates.
        
        Uses utility function:
            U(c,b) = μ(c,b) - ρ × σ(c,b)
            
        Where:
            μ = expected incremental revenue
            σ = uncertainty (std dev)
            ρ = risk aversion parameter
            
        Args:
            candidates: List of spend candidates to score
            
        Returns:
            List of RiskScore objects
        """
        logger.info(f"Scoring {len(candidates)} candidates with risk adjustment")
        
        risk_scores = []
        
        for candidate in candidates:
            # Calculate risk-adjusted utility
            uncertainty_penalty = self.risk_aversion * candidate.uncertainty
            risk_adjusted_utility = (
                candidate.expected_incremental_revenue - uncertainty_penalty
            )
            
            # Calculate downside score
            # Lower p10 relative to mean = higher downside risk
            expected = candidate.expected_incremental_revenue
            if expected > 0:
                downside_ratio = candidate.p10 / expected
                downside_score = 1.0 - downside_ratio  # Higher score = more downside
            else:
                downside_score = 1.0
            
            # Determine if this candidate is "safe"
            # Safe if p10 is at least X% of expected value
            is_safe = (
                candidate.p10 >= expected * self.downside_threshold_multiplier
                if expected > 0
                else True
            )
            
            risk_score = RiskScore(
                campaign_id=candidate.campaign_id,
                bucket_index=candidate.bucket_index,
                spend_amount=candidate.spend_amount,
                risk_adjusted_utility=risk_adjusted_utility,
                downside_score=downside_score,
                is_safe=is_safe,
                raw_expected_revenue=candidate.expected_incremental_revenue,
                uncertainty_penalty=uncertainty_penalty,
            )
            
            risk_scores.append(risk_score)
        
        return risk_scores
    
    def get_risk_score_map(
        self,
        risk_scores: List[RiskScore],
    ) -> Dict[tuple, RiskScore]:
        """
        Create a lookup map from (campaign_id, bucket_index) to RiskScore.
        """
        return {
            (rs.campaign_id, rs.bucket_index): rs
            for rs in risk_scores
        }
