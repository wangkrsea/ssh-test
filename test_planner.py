#!/usr/bin/env python3
"""
Local test script for the Weekly Planner.

Runs the complete planning pipeline with mock data.
"""
import sys
from datetime import date
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from weekly_planner import WeeklyPlannerOrchestrator
from api.data_client import DataClient


def main():
    print("=" * 80)
    print("WEEKLY PLANNER LOCAL TEST")
    print("=" * 80)
    print()
    
    # Initialize components
    print("1. Initializing data client and orchestrator...")
    data_client = DataClient()
    
    config = {
        'smoothing_alpha': 0.7,
        'max_wow_change_pct': 0.4,
        'risk_aversion': 2.0,
        'exploration_bonus': 1.0,
        'explore_share': 0.10,
    }
    
    orchestrator = WeeklyPlannerOrchestrator(data_client, config)
    print("   ✓ Orchestrator initialized")
    print()
    
    # Run weekly plan
    week_start = date(2024, 4, 1)
    print(f"2. Running weekly plan for week starting {week_start}...")
    print()
    
    try:
        plan = orchestrator.run_weekly_plan(
            week_start=week_start,
            last_week_budget=150000.0,
        )
        
        print("   ✓ Plan generation successful!")
        print()
        
        # Display results
        print("=" * 80)
        print("PLAN RESULTS")
        print("=" * 80)
        print()
        
        print(f"Run ID: {plan.run_id}")
        print(f"Week Start: {plan.week_start}")
        print(f"Planner Version: {plan.planner_version}")
        print()
        
        print("BUDGET ALLOCATION")
        print("-" * 80)
        print(f"Total Weekly Budget:    ${plan.total_weekly_budget:>12,.2f}")
        print(f"  Exploit Budget:       ${plan.exploit_budget:>12,.2f}  ({plan.exploit_budget/plan.total_weekly_budget*100:>5.1f}%)")
        print(f"  Explore Budget:       ${plan.explore_budget:>12,.2f}  ({plan.explore_budget/plan.total_weekly_budget*100:>5.1f}%)")
        print()
        
        print("PERFORMANCE FORECAST")
        print("-" * 80)
        print(f"Expected Incremental Revenue: ${plan.expected_total_incremental_revenue:>12,.2f}")
        print(f"Downside Summary (avg p10):   ${plan.downside_summary:>12,.2f}")
        print(f"Pacing Status: {plan.pacing_status.upper()}")
        print()
        
        print("CAMPAIGN ALLOCATIONS")
        print("-" * 80)
        print(f"Total Campaigns: {len(plan.campaign_allocations)}")
        print()
        
        for i, alloc in enumerate(plan.campaign_allocations, 1):
            print(f"{i}. Campaign {alloc.campaign_id}")
            print(f"   Planned Budget:  ${alloc.planned_budget:>10,.2f}")
            print(f"     - Exploit:     ${alloc.exploit_budget:>10,.2f}")
            print(f"     - Explore:     ${alloc.explore_budget:>10,.2f}")
            print(f"   Expected Revenue: ${alloc.expected_incremental_revenue:>10,.2f}")
            print(f"   ROAS: {alloc.expected_incremental_revenue/alloc.planned_budget:.2f}x")
            print(f"   Confidence Range: ${alloc.p10_incremental_revenue:>10,.2f} - ${alloc.p90_incremental_revenue:>10,.2f}")
            
            if alloc.reason_codes:
                reasons = [rc.value for rc in alloc.reason_codes]
                print(f"   Reason Codes: {', '.join(reasons)}")
            print()
        
        print("=" * 80)
        print("METADATA")
        print("=" * 80)
        print(f"Model Versions: {plan.model_versions}")
        print(f"Constraint Set Version: {plan.constraint_set_version}")
        print(f"Execution Metadata: {plan.execution_metadata}")
        print()
        
        print("=" * 80)
        print("TEST PASSED ✓")
        print("=" * 80)
        
        return 0
        
    except Exception as e:
        print(f"   ✗ Plan generation failed!")
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
