"""
Weekly Planner Orchestrator - Main coordination logic.
"""
import logging
import uuid
from datetime import date
from typing import Optional

from .models import WeeklyBudgetPlan, PlanningContext
from .input_loader import InputLoader
from .pacing_engine import PacingEngine
from .candidate_builder import CandidateBuilder
from .risk_engine import RiskEngine
from .scorers import ExploitScorer, ExploreScorer
from .allocators import BudgetSplitter, ExploitAllocator, ExploreAllocator
from .merge_repair import MergeRepair
from .recommendation_writer import RecommendationWriter

logger = logging.getLogger(__name__)


class WeeklyPlannerOrchestrator:
    """
    Orchestrates the end-to-end weekly planning process.
    
    Coordinates all modules to produce a complete weekly budget plan.
    """
    
    def __init__(
        self,
        data_client,
        config: dict = None,
    ):
        """
        Args:
            data_client: Client for data access
            config: Configuration dictionary
        """
        self.data_client = data_client
        self.config = config or {}
        
        # Initialize modules
        self.input_loader = InputLoader(data_client)
        self.pacing_engine = PacingEngine(
            smoothing_alpha=self.config.get('smoothing_alpha', 0.7),
            max_wow_change_pct=self.config.get('max_wow_change_pct', 0.4),
        )
        self.candidate_builder = CandidateBuilder()
        self.risk_engine = RiskEngine(
            risk_aversion=self.config.get('risk_aversion', 2.0),
        )
        self.exploit_scorer = ExploitScorer(
            risk_aversion=self.config.get('risk_aversion', 2.0),
        )
        self.explore_scorer = ExploreScorer(
            exploration_bonus=self.config.get('exploration_bonus', 1.0),
        )
        self.budget_splitter = BudgetSplitter(
            default_explore_share=self.config.get('explore_share', 0.10),
        )
        self.exploit_allocator = ExploitAllocator()
        self.explore_allocator = ExploreAllocator()
        self.merge_repair = MergeRepair()
        self.recommendation_writer = RecommendationWriter()
        
        self.planner_version = "1.0.0"
    
    def run_weekly_plan(
        self,
        week_start: date,
        last_week_budget: Optional[float] = None,
    ) -> WeeklyBudgetPlan:
        """
        Execute the complete weekly planning algorithm.
        
        Steps:
        1. Load planning inputs
        2. Compute total weekly budget from pacing engine
        3. Build candidate spend buckets per campaign
        4. Score each bucket transition for exploit and explore
        5. Reserve min budgets / must-run budgets
        6. Split weekly budget into exploit and explore pools
        7. Allocate exploit pool greedily by highest exploit score
        8. Allocate explore pool greedily by highest explore score
        9. Merge results
        10. Repair plan to satisfy all constraints
        11. Write outputs, explanations, audit logs
        
        Args:
            week_start: Start date of planning week
            last_week_budget: Previous week's budget for smoothing
            
        Returns:
            WeeklyBudgetPlan with complete allocations and metadata
        """
        run_id = str(uuid.uuid4())
        
        logger.info(f"Starting weekly plan run {run_id} for week {week_start}")
        
        try:
            # Step 1: Load inputs
            context = self.input_loader.load_planning_context(week_start)
            
            # Step 2: Calculate total weekly budget
            pacing_decision = self.pacing_engine.calculate_weekly_budget(
                context,
                last_week_budget
            )
            total_weekly_budget = pacing_decision.total_weekly_budget
            
            # Step 3: Build spend candidates
            candidates = self.candidate_builder.build_candidates(context)
            candidate_map = self.candidate_builder.get_candidate_map(candidates)
            
            # Step 4a: Calculate risk scores
            risk_scores = self.risk_engine.score_candidates(candidates)
            risk_score_map = self.risk_engine.get_risk_score_map(risk_scores)
            
            # Step 4b: Score exploit transitions
            campaign_map = {c.campaign_id: c for c in context.campaigns}
            exploit_transitions = self.exploit_scorer.score_transitions(
                candidates,
                risk_score_map,
                campaign_map,
            )
            
            # Step 4c: Score explore transitions
            explore_transitions = self.explore_scorer.score_transitions(
                exploit_transitions,
                candidate_map,
                campaign_map,
            )
            
            # Step 6: Split budget
            exploit_budget, explore_budget = self.budget_splitter.split_budget(
                total_weekly_budget
            )
            
            # Step 7: Allocate exploit budget
            allocations = self.exploit_allocator.allocate(
                exploit_budget,
                exploit_transitions,
                campaign_map,
                candidate_map,
            )
            
            # Step 8: Allocate explore budget
            allocations = self.explore_allocator.allocate(
                explore_budget,
                explore_transitions,
                allocations,
                campaign_map,
                candidate_map,
            )
            
            # Step 9-10: Merge and repair
            allocations = self.merge_repair.merge_and_repair(
                allocations,
                campaign_map,
                context.portfolio_constraints,
                total_weekly_budget,
            )
            
            # Step 11: Write recommendations
            plan = self.recommendation_writer.write_plan(
                run_id=run_id,
                week_start=week_start,
                allocations=allocations,
                pacing_decision=pacing_decision,
                context=context,
                planner_version=self.planner_version,
            )
            
            logger.info(
                f"Weekly plan complete: ${plan.total_weekly_budget:,.0f} allocated "
                f"to {len(plan.campaign_allocations)} campaigns"
            )
            
            return plan
        
        except Exception as e:
            logger.error(f"Weekly plan failed: {e}", exc_info=True)
            raise
