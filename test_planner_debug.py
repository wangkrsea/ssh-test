#!/usr/bin/env python3
"""
Debug test with logging enabled.
"""
import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# Enable debug logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(levelname)s - %(name)s - %(message)s'
)

# Run the planner
from datetime import date
from weekly_planner import WeeklyPlannerOrchestrator
from api.data_client import DataClient

data_client = DataClient()
config = {
    'smoothing_alpha': 0.7,
    'max_wow_change_pct': 0.4,
    'risk_aversion': 2.0,
    'exploration_bonus': 1.0,
    'explore_share': 0.10,
}

orchestrator = WeeklyPlannerOrchestrator(data_client, config)
plan = orchestrator.run_weekly_plan(week_start=date(2024, 4, 1), last_week_budget=150000)

print("\n" + "=" * 80)
print("RESULTS")
print("=" * 80)
print(f"Total budget: ${plan.total_weekly_budget:,.2f}")
print(f"Allocated: ${sum(a.planned_budget for a in plan.campaign_allocations):,.2f}")
print(f"Utilization: {sum(a.planned_budget for a in plan.campaign_allocations)/plan.total_weekly_budget*100:.1f}%")
