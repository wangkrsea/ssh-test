"""
Candidate Spend Builder - Creates discrete candidate budgets for each campaign.
"""
import logging
from typing import List, Dict
import numpy as np

from .models import CampaignState, CampaignPrediction, SpendCandidate, PlanningContext

logger = logging.getLogger(__name__)


class CandidateBuilder:
    """
    Converts campaigns into discrete candidate spend buckets.
    
    Makes optimization simpler, explanations easier, and risk scoring clearer.
    """
    
    def __init__(
        self,
        use_dynamic_buckets: bool = False,
        dynamic_bucket_multiples: List[float] = None,
    ):
        """
        Args:
            use_dynamic_buckets: If True, create buckets relative to last week spend
            dynamic_bucket_multiples: Multiples of last week spend for buckets
        """
        self.use_dynamic_buckets = use_dynamic_buckets
        self.dynamic_bucket_multiples = dynamic_bucket_multiples or [
            0.5, 0.75, 1.0, 1.25, 1.5, 2.0
        ]
    
    def build_candidates(
        self,
        context: PlanningContext,
    ) -> List[SpendCandidate]:
        """
        Build spend candidates for all campaigns.
        
        Args:
            context: Planning context with campaigns and predictions
            
        Returns:
            List of SpendCandidate objects
        """
        logger.info(f"Building spend candidates for {len(context.campaigns)} campaigns")
        
        all_candidates = []
        
        for campaign in context.campaigns:
            campaign_candidates = self._build_campaign_candidates(
                campaign,
                context.predictions.get(campaign.campaign_id, [])
            )
            all_candidates.extend(campaign_candidates)
        
        logger.info(f"Built {len(all_candidates)} total spend candidates")
        
        return all_candidates
    
    def _build_campaign_candidates(
        self,
        campaign: CampaignState,
        predictions: List[CampaignPrediction],
    ) -> List[SpendCandidate]:
        """Build candidates for a single campaign."""
        
        if not predictions:
            logger.warning(f"No predictions for campaign {campaign.campaign_id}")
            return []
        
        candidates = []
        
        for idx, pred in enumerate(predictions):
            # Filter out buckets outside campaign constraints
            if pred.spend_bucket < campaign.min_budget:
                continue
            if pred.spend_bucket > campaign.max_budget:
                continue
            
            candidate = SpendCandidate(
                campaign_id=campaign.campaign_id,
                spend_amount=pred.spend_bucket,
                bucket_index=idx,
                expected_incremental_revenue=pred.expected_incremental_revenue,
                uncertainty=pred.uncertainty,
                p10=pred.p10_incremental_revenue,
                p90=pred.p90_incremental_revenue,
                marginal_gain=pred.marginal_incremental_revenue,
            )
            
            candidates.append(candidate)
        
        return candidates
    
    def get_candidate_map(
        self,
        candidates: List[SpendCandidate],
    ) -> Dict[tuple, SpendCandidate]:
        """
        Create lookup map from (campaign_id, bucket_index) to SpendCandidate.
        """
        return {
            (c.campaign_id, c.bucket_index): c
            for c in candidates
        }
