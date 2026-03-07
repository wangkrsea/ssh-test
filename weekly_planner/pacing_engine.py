"""
Pacing Engine - Determines total weekly budget from remaining annual budget.
"""
import logging
from typing import Dict, Optional
from datetime import date

from .models import PacingDecision, PlanningContext

logger = logging.getLogger(__name__)


class PacingEngine:
    """
    Decides total spend for the week before campaign allocation.
    
    Uses a rolling pacing rule with seasonality adjustment and smoothing.
    """
    
    def __init__(
        self,
        smoothing_alpha: float = 0.7,
        min_weekly_pace_multiplier: float = 0.5,
        max_weekly_pace_multiplier: float = 2.0,
        max_wow_change_pct: float = 0.4,
    ):
        """
        Args:
            smoothing_alpha: Smoothing factor (0-1). Higher = more responsive to changes
            min_weekly_pace_multiplier: Minimum pace as multiple of average
            max_weekly_pace_multiplier: Maximum pace as multiple of average
            max_wow_change_pct: Maximum week-over-week change percentage
        """
        self.smoothing_alpha = smoothing_alpha
        self.min_weekly_pace_multiplier = min_weekly_pace_multiplier
        self.max_weekly_pace_multiplier = max_weekly_pace_multiplier
        self.max_wow_change_pct = max_wow_change_pct
    
    def calculate_weekly_budget(
        self,
        context: PlanningContext,
        last_week_budget: Optional[float] = None,
    ) -> PacingDecision:
        """
        Calculate total weekly budget from remaining annual budget.
        
        Formula:
            B_t^base = (R_t × s_t) / Σ(s_j) for j=t to T
            B_t = α × B_t^base + (1-α) × B_{t-1}
            
        Where:
            R_t = remaining annual budget
            s_t = seasonality weight for week t
            α = smoothing factor
            
        Args:
            context: Planning context
            last_week_budget: Budget from previous week (for smoothing)
            
        Returns:
            PacingDecision with total weekly budget
        """
        logger.info("Calculating weekly budget pacing")
        
        portfolio = context.portfolio_state
        week_context = context.week_context
        
        # Get seasonality weight for current week
        current_seasonality = week_context.seasonality_index
        
        # Estimate future seasonality weights
        # For now, use simple assumption; in production, use forecast
        future_seasonality_weights = self._estimate_future_seasonality(
            current_seasonality,
            portfolio.weeks_remaining
        )
        
        # Calculate base weekly budget using rolling pacing formula
        base_weekly_budget = self._calculate_base_pacing(
            remaining_budget=portfolio.remaining_annual_budget,
            current_seasonality=current_seasonality,
            future_seasonality_weights=future_seasonality_weights,
        )
        
        # Apply smoothing if we have last week's budget
        if last_week_budget is not None:
            smoothed_budget = (
                self.smoothing_alpha * base_weekly_budget
                + (1 - self.smoothing_alpha) * last_week_budget
            )
        else:
            smoothed_budget = base_weekly_budget
        
        # Apply constraints
        average_weekly_remaining = (
            portfolio.remaining_annual_budget / max(portfolio.weeks_remaining, 1)
        )
        
        min_weekly = average_weekly_remaining * self.min_weekly_pace_multiplier
        max_weekly = average_weekly_remaining * self.max_weekly_pace_multiplier
        
        constrained_budget = max(min_weekly, min(max_weekly, smoothed_budget))
        
        # Apply week-over-week change limit
        if last_week_budget is not None and last_week_budget > 0:
            max_increase = last_week_budget * (1 + self.max_wow_change_pct)
            min_decrease = last_week_budget * (1 - self.max_wow_change_pct)
            constrained_budget = max(
                min_decrease,
                min(max_increase, constrained_budget)
            )
        
        # Determine pacing status
        ideal_ytd_spend = portfolio.annual_budget * (
            portfolio.current_fiscal_week / (portfolio.current_fiscal_week + portfolio.weeks_remaining)
        )
        
        if portfolio.ytd_actual_spend > ideal_ytd_spend * 1.05:
            pacing_status = "ahead"
        elif portfolio.ytd_actual_spend < ideal_ytd_spend * 0.95:
            pacing_status = "behind"
        else:
            pacing_status = "on_pace"
        
        decision = PacingDecision(
            total_weekly_budget=constrained_budget,
            base_weekly_budget=base_weekly_budget,
            smoothed_adjustment=smoothed_budget - base_weekly_budget,
            pacing_status=pacing_status,
            weeks_remaining=portfolio.weeks_remaining,
            seasonality_weight=current_seasonality,
        )
        
        logger.info(
            f"Weekly budget decision: ${constrained_budget:,.0f} "
            f"(base: ${base_weekly_budget:,.0f}, status: {pacing_status})"
        )
        
        return decision
    
    def _calculate_base_pacing(
        self,
        remaining_budget: float,
        current_seasonality: float,
        future_seasonality_weights: Dict[int, float],
    ) -> float:
        """
        Calculate base weekly budget using rolling pacing formula.
        
        B_t = (R_t × s_t) / Σ(s_j)
        """
        # Sum of seasonality weights including current week
        total_seasonality = current_seasonality + sum(future_seasonality_weights.values())
        
        if total_seasonality <= 0:
            total_seasonality = 1.0
        
        base_budget = (remaining_budget * current_seasonality) / total_seasonality
        
        return base_budget
    
    def _estimate_future_seasonality(
        self,
        current_seasonality: float,
        weeks_remaining: int,
    ) -> Dict[int, float]:
        """
        Estimate seasonality weights for future weeks.
        
        In production, this would use actual forecast data.
        For now, use simple assumption based on current.
        """
        future_weights = {}
        
        # Simple approach: use current seasonality as baseline
        # In reality, would use historical patterns, promo calendar, etc.
        for week_offset in range(1, weeks_remaining + 1):
            # Decay slightly towards neutral (1.0)
            decay_factor = 0.9 ** week_offset
            estimated_weight = (
                current_seasonality * decay_factor
                + 1.0 * (1 - decay_factor)
            )
            future_weights[week_offset] = estimated_weight
        
        return future_weights
