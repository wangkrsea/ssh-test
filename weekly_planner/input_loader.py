"""
Input Loader Module - Fetches and validates all planning inputs.
"""
from datetime import date
from typing import Dict, List, Optional
import logging

from .models import (
    CampaignPrediction,
    CampaignState,
    PlanningContext,
    PortfolioConstraints,
    PortfolioState,
    WeekContext,
)

logger = logging.getLogger(__name__)


class InputValidationError(Exception):
    """Raised when input validation fails."""
    pass


class InputLoader:
    """
    Loads and validates all inputs required for weekly planning.
    
    Responsibilities:
    - Fetch campaign states and constraints
    - Fetch model predictions
    - Fetch portfolio state
    - Validate completeness and freshness
    """
    
    def __init__(self, data_client):
        """
        Args:
            data_client: Client for accessing data storage
        """
        self.data_client = data_client
    
    def load_planning_context(
        self,
        week_start: date,
        validate: bool = True
    ) -> PlanningContext:
        """
        Load complete planning context for a given week.
        
        Args:
            week_start: Start date of the planning week
            validate: Whether to perform validation checks
            
        Returns:
            PlanningContext object with all required data
            
        Raises:
            InputValidationError: If validation fails
        """
        logger.info(f"Loading planning context for week {week_start}")
        
        # Load each component
        portfolio_state = self._load_portfolio_state(week_start)
        portfolio_constraints = self._load_portfolio_constraints()
        campaigns = self._load_campaign_states(week_start)
        predictions = self._load_predictions(week_start, campaigns)
        week_context = self._load_week_context(week_start)
        
        context = PlanningContext(
            week_start=week_start,
            remaining_annual_budget=portfolio_state.remaining_annual_budget,
            portfolio_state=portfolio_state,
            portfolio_constraints=portfolio_constraints,
            campaigns=campaigns,
            predictions=predictions,
            week_context=week_context,
        )
        
        if validate:
            self._validate_context(context)
        
        logger.info(f"Successfully loaded context: {len(campaigns)} campaigns, "
                   f"${portfolio_state.remaining_annual_budget:,.0f} remaining budget")
        
        return context
    
    def _load_portfolio_state(self, week_start: date) -> PortfolioState:
        """Load portfolio-level budget state."""
        data = self.data_client.fetch_portfolio_state(week_start)
        
        return PortfolioState(
            annual_budget=data['annual_budget'],
            ytd_actual_spend=data['ytd_actual_spend'],
            remaining_annual_budget=data['remaining_annual_budget'],
            current_fiscal_week=data['current_fiscal_week'],
            weeks_remaining=data['weeks_remaining'],
            pacing_target_monthly=data.get('pacing_target_monthly', {}),
        )
    
    def _load_portfolio_constraints(self) -> PortfolioConstraints:
        """Load portfolio-level constraints."""
        data = self.data_client.fetch_portfolio_constraints()
        
        return PortfolioConstraints(
            brand_min_share=data.get('brand_min_share', 0.2),
            acquisition_min_share=data.get('acquisition_min_share', 0.3),
            max_exploration_share=data.get('max_exploration_share', 0.15),
            market_caps=data.get('market_caps', {}),
            strategic_campaign_floors=data.get('strategic_campaign_floors', {}),
        )
    
    def _load_campaign_states(self, week_start: date) -> List[CampaignState]:
        """Load state for all active campaigns."""
        rows = self.data_client.fetch_campaign_states(week_start)
        
        campaigns = []
        for row in rows:
            campaign = CampaignState(
                campaign_id=row['campaign_id'],
                campaign_type=row['campaign_type'],
                objective=row['objective'],
                current_budget=row['current_budget'],
                last_week_spend=row['last_week_spend'],
                min_budget=row['min_budget'],
                max_budget=row['max_budget'],
                must_run_flag=row['must_run_flag'],
                campaign_family=row['campaign_family'],
                bid_strategy_type=row['bid_strategy_type'],
                target_roas=row.get('target_roas'),
                target_cpa=row.get('target_cpa'),
                max_wow_increase_pct=row.get('max_wow_increase_pct', 0.5),
                max_wow_decrease_pct=row.get('max_wow_decrease_pct', 0.3),
            )
            campaigns.append(campaign)
        
        return campaigns
    
    def _load_predictions(
        self,
        week_start: date,
        campaigns: List[CampaignState]
    ) -> Dict[str, List[CampaignPrediction]]:
        """Load model predictions for all campaigns."""
        campaign_ids = [c.campaign_id for c in campaigns]
        rows = self.data_client.fetch_predictions(week_start, campaign_ids)
        
        # Group by campaign
        predictions = {}
        for row in rows:
            campaign_id = row['campaign_id']
            
            pred = CampaignPrediction(
                campaign_id=campaign_id,
                spend_bucket=row['spend_bucket'],
                expected_incremental_revenue=row['expected_incremental_revenue'],
                p10_incremental_revenue=row['p10_incremental_revenue'],
                p50_incremental_revenue=row['p50_incremental_revenue'],
                p90_incremental_revenue=row['p90_incremental_revenue'],
                marginal_incremental_revenue=row['marginal_incremental_revenue'],
                uncertainty=row['uncertainty'],
                recommended_min_spend=row.get('recommended_min_spend'),
                recommended_max_spend=row.get('recommended_max_spend'),
                model_version=row.get('model_version', 'unknown'),
            )
            
            if campaign_id not in predictions:
                predictions[campaign_id] = []
            predictions[campaign_id].append(pred)
        
        # Sort by spend_bucket
        for campaign_id in predictions:
            predictions[campaign_id].sort(key=lambda p: p.spend_bucket)
        
        return predictions
    
    def _load_week_context(self, week_start: date) -> WeekContext:
        """Load business context for the week."""
        data = self.data_client.fetch_week_context(week_start)
        
        return WeekContext(
            week_start=week_start,
            promo_intensity=data.get('promo_intensity', 0.0),
            seasonality_index=data.get('seasonality_index', 1.0),
            inventory_readiness=data.get('inventory_readiness', 1.0),
            is_holiday=data.get('is_holiday', False),
            is_launch_week=data.get('is_launch_week', False),
            product_priority=data.get('product_priority', 'normal'),
        )
    
    def _validate_context(self, context: PlanningContext) -> None:
        """
        Validate the planning context.
        
        Raises:
            InputValidationError: If validation fails
        """
        errors = []
        
        # Check campaign count
        if len(context.campaigns) == 0:
            errors.append("No campaigns found")
        
        # Check for missing predictions
        campaigns_without_predictions = []
        for campaign in context.campaigns:
            if campaign.campaign_id not in context.predictions:
                campaigns_without_predictions.append(campaign.campaign_id)
        
        if len(campaigns_without_predictions) > 0:
            if len(campaigns_without_predictions) > len(context.campaigns) * 0.2:
                errors.append(
                    f"Too many campaigns missing predictions: "
                    f"{len(campaigns_without_predictions)}/{len(context.campaigns)}"
                )
            else:
                logger.warning(
                    f"Some campaigns missing predictions: "
                    f"{campaigns_without_predictions[:5]}"
                )
        
        # Check remaining budget
        if context.remaining_annual_budget <= 0:
            errors.append("Remaining annual budget is zero or negative")
        
        # Check for inconsistencies
        portfolio = context.portfolio_state
        if abs(
            portfolio.annual_budget - portfolio.ytd_actual_spend
            - portfolio.remaining_annual_budget
        ) > 1000:  # Allow $1k tolerance
            errors.append("Annual budget components don't add up")
        
        # Check that all campaigns have budgets within constraints
        for campaign in context.campaigns:
            if campaign.min_budget > campaign.max_budget:
                errors.append(
                    f"Campaign {campaign.campaign_id} has min > max budget"
                )
        
        if errors:
            raise InputValidationError(
                f"Input validation failed: {'; '.join(errors)}"
            )
        
        logger.info("Input validation passed")
