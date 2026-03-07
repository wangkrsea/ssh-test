"""
Data Client - Abstracts data access for the Weekly Planner.

In production, this would connect to actual databases and APIs.
For now, provides mock implementations.
"""
import logging
from datetime import date
from typing import List, Dict, Optional

from weekly_planner.models import WeeklyBudgetPlan

logger = logging.getLogger(__name__)


class DataClient:
    """
    Client for accessing planning data.
    
    Provides methods to fetch campaign states, predictions, portfolio state,
    and to save/retrieve weekly plans.
    """
    
    def __init__(self, connection_config: dict = None):
        """
        Args:
            connection_config: Database/API connection configuration
        """
        self.connection_config = connection_config or {}
        self.plans_cache = {}  # In-memory cache for demo
    
    def fetch_portfolio_state(self, week_start: date) -> Dict:
        """
        Fetch portfolio-level budget state.
        
        In production, would query portfolio_state table.
        """
        logger.info(f"Fetching portfolio state for {week_start}")
        
        # Mock data
        return {
            'annual_budget': 10_000_000.0,
            'ytd_actual_spend': 3_500_000.0,
            'remaining_annual_budget': 6_500_000.0,
            'current_fiscal_week': 14,
            'weeks_remaining': 38,
            'pacing_target_monthly': {},
        }
    
    def fetch_portfolio_constraints(self) -> Dict:
        """Fetch portfolio-level constraints."""
        logger.info("Fetching portfolio constraints")
        
        return {
            'brand_min_share': 0.2,
            'acquisition_min_share': 0.3,
            'max_exploration_share': 0.15,
            'market_caps': {},
            'strategic_campaign_floors': {},
        }
    
    def fetch_campaign_states(self, week_start: date) -> List[Dict]:
        """
        Fetch state for all active campaigns.
        
        In production, would query campaign_planner_state table.
        """
        logger.info(f"Fetching campaign states for {week_start}")
        
        # Mock data - return sample campaigns
        from weekly_planner.models import CampaignObjective, BidStrategyType
        
        return [
            {
                'campaign_id': 'campaign_001',
                'campaign_type': 'search',
                'objective': CampaignObjective.ACQUISITION,
                'current_budget': 50000.0,
                'last_week_spend': 48000.0,
                'min_budget': 30000.0,
                'max_budget': 100000.0,
                'must_run_flag': True,
                'campaign_family': 'brand_search',
                'bid_strategy_type': BidStrategyType.TARGET_ROAS,
                'target_roas': 4.0,
            },
            {
                'campaign_id': 'campaign_002',
                'campaign_type': 'display',
                'objective': CampaignObjective.BRAND_AWARENESS,
                'current_budget': 30000.0,
                'last_week_spend': 29000.0,
                'min_budget': 10000.0,
                'max_budget': 60000.0,
                'must_run_flag': False,
                'campaign_family': 'brand_display',
                'bid_strategy_type': BidStrategyType.MAXIMIZE_CONVERSIONS,
            },
        ]
    
    def fetch_predictions(
        self,
        week_start: date,
        campaign_ids: List[str]
    ) -> List[Dict]:
        """
        Fetch model predictions for campaigns.
        
        In production, would query campaign_week_predictions table.
        """
        logger.info(f"Fetching predictions for {len(campaign_ids)} campaigns")
        
        # Mock data - generate sample predictions
        predictions = []
        
        for campaign_id in campaign_ids:
            # Create spend buckets
            for spend in [25000, 50000, 75000, 100000, 125000]:
                # Simple mock: revenue increases with spend, but with diminishing returns
                base_revenue = spend * 3.0  # 3x ROAS baseline
                uncertainty = spend * 0.2
                
                predictions.append({
                    'campaign_id': campaign_id,
                    'spend_bucket': float(spend),
                    'expected_incremental_revenue': base_revenue,
                    'p10_incremental_revenue': base_revenue * 0.8,
                    'p50_incremental_revenue': base_revenue,
                    'p90_incremental_revenue': base_revenue * 1.2,
                    'marginal_incremental_revenue': base_revenue / spend,
                    'uncertainty': uncertainty,
                    'recommended_min_spend': 25000.0,
                    'recommended_max_spend': 125000.0,
                    'model_version': 'v1.0.0',
                })
        
        return predictions
    
    def fetch_week_context(self, week_start: date) -> Dict:
        """Fetch business context for the week."""
        logger.info(f"Fetching week context for {week_start}")
        
        return {
            'promo_intensity': 0.5,
            'seasonality_index': 1.1,
            'inventory_readiness': 0.95,
            'is_holiday': False,
            'is_launch_week': False,
            'product_priority': 'normal',
        }
    
    def save_weekly_plan(self, plan: WeeklyBudgetPlan) -> None:
        """
        Save weekly plan to database.
        
        In production, would write to weekly_budget_plan table.
        """
        logger.info(f"Saving plan {plan.run_id}")
        
        # For demo, store in memory
        self.plans_cache[plan.run_id] = plan
        
        # In production:
        # self.db.execute(
        #     "INSERT INTO weekly_budget_plan VALUES (...)",
        #     plan.to_dict()
        # )
    
    def get_weekly_plan(self, run_id: str) -> Optional[WeeklyBudgetPlan]:
        """Retrieve a weekly plan by run ID."""
        logger.info(f"Retrieving plan {run_id}")
        
        return self.plans_cache.get(run_id)
