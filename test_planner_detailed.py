#!/usr/bin/env python3
"""
Detailed diagnostic test for the Weekly Planner.

Shows step-by-step execution with intermediate results.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from weekly_planner.input_loader import InputLoader
from weekly_planner.pacing_engine import PacingEngine
from weekly_planner.candidate_builder import CandidateBuilder
from weekly_planner.risk_engine import RiskEngine
from weekly_planner.scorers import ExploitScorer, ExploreScorer
from weekly_planner.allocators import BudgetSplitter, ExploitAllocator, ExploreAllocator
from api.data_client import DataClient


def main():
    print("\n" + "=" * 80)
    print("WEEKLY PLANNER DETAILED DIAGNOSTIC TEST")
    print("=" * 80 + "\n")
    
    data_client = DataClient()
    week_start = date(2024, 4, 1)
    
    # Step 1: Input Loader
    print("STEP 1: Input Loader")
    print("-" * 80)
    loader = InputLoader(data_client)
    context = loader.load_planning_context(week_start)
    print(f"  Campaigns loaded: {len(context.campaigns)}")
    print(f"  Remaining budget: ${context.remaining_annual_budget:,.2f}")
    print(f"  Weeks remaining: {context.portfolio_state.weeks_remaining}")
    
    for campaign in context.campaigns:
        print(f"\n  Campaign: {campaign.campaign_id}")
        print(f"    Current budget: ${campaign.current_budget:,.2f}")
        print(f"    Last week spend: ${campaign.last_week_spend:,.2f}")
        print(f"    Min/Max: ${campaign.min_budget:,.2f} - ${campaign.max_budget:,.2f}")
        print(f"    Must run: {campaign.must_run_flag}")
        
        if campaign.campaign_id in context.predictions:
            preds = context.predictions[campaign.campaign_id]
            print(f"    Predictions: {len(preds)} spend buckets")
            for pred in preds[:3]:  # Show first 3
                print(f"      ${pred.spend_bucket:>8,.0f} → ${pred.expected_incremental_revenue:>10,.0f} revenue")
    
    # Step 2: Pacing Engine
    print("\n\nSTEP 2: Pacing Engine")
    print("-" * 80)
    pacing = PacingEngine(smoothing_alpha=0.7)
    decision = pacing.calculate_weekly_budget(context, last_week_budget=150000)
    print(f"  Base weekly budget: ${decision.base_weekly_budget:,.2f}")
    print(f"  Smoothed budget: ${decision.total_weekly_budget:,.2f}")
    print(f"  Pacing status: {decision.pacing_status}")
    print(f"  Seasonality weight: {decision.seasonality_weight}")
    
    # Step 3: Candidate Builder
    print("\n\nSTEP 3: Candidate Builder")
    print("-" * 80)
    builder = CandidateBuilder()
    candidates = builder.build_candidates(context)
    print(f"  Total candidates: {len(candidates)}")
    
    by_campaign = {}
    for cand in candidates:
        if cand.campaign_id not in by_campaign:
            by_campaign[cand.campaign_id] = []
        by_campaign[cand.campaign_id].append(cand)
    
    for campaign_id, cands in by_campaign.items():
        print(f"\n  Campaign {campaign_id}: {len(cands)} candidates")
        for cand in cands[:3]:
            print(f"    Bucket {cand.bucket_index}: ${cand.spend_amount:>8,.0f} → "
                  f"${cand.expected_incremental_revenue:>10,.0f} revenue, "
                  f"σ=${cand.uncertainty:>8,.0f}")
    
    # Step 4: Risk Engine
    print("\n\nSTEP 4: Risk Engine")
    print("-" * 80)
    risk_engine = RiskEngine(risk_aversion=2.0)
    risk_scores = risk_engine.score_candidates(candidates)
    print(f"  Risk scores calculated: {len(risk_scores)}")
    
    # Show top 5 by risk-adjusted utility
    top_risk = sorted(risk_scores, key=lambda r: r.risk_adjusted_utility, reverse=True)[:5]
    print("\n  Top 5 by risk-adjusted utility:")
    for rs in top_risk:
        print(f"    Campaign {rs.campaign_id}, bucket {rs.bucket_index}: "
              f"utility=${rs.risk_adjusted_utility:>10,.0f}, "
              f"safe={rs.is_safe}")
    
    # Step 5: Scorers
    print("\n\nSTEP 5: Exploit & Explore Scorers")
    print("-" * 80)
    campaign_map = {c.campaign_id: c for c in context.campaigns}
    candidate_map = builder.get_candidate_map(candidates)
    risk_map = risk_engine.get_risk_score_map(risk_scores)
    
    exploit_scorer = ExploitScorer(risk_aversion=2.0)
    transitions = exploit_scorer.score_transitions(candidates, risk_map, campaign_map)
    print(f"  Exploit transitions: {len(transitions)}")
    
    explore_scorer = ExploreScorer(exploration_bonus=1.0)
    transitions = explore_scorer.score_transitions(transitions, candidate_map, campaign_map)
    print(f"  Explore transitions: {len(transitions)}")
    
    # Show top transitions
    top_exploit = sorted(transitions, key=lambda t: t.exploit_score, reverse=True)[:5]
    print("\n  Top 5 exploit transitions:")
    for t in top_exploit:
        print(f"    Campaign {t.campaign_id}: ${t.from_spend:,.0f} → ${t.to_spend:,.0f}, "
              f"score={t.exploit_score:>10,.0f}")
    
    top_explore = sorted(transitions, key=lambda t: t.explore_score, reverse=True)[:5]
    print("\n  Top 5 explore transitions:")
    for t in top_explore:
        print(f"    Campaign {t.campaign_id}: ${t.from_spend:,.0f} → ${t.to_spend:,.0f}, "
              f"score={t.explore_score:>10,.2f}")
    
    # Step 6: Budget Split
    print("\n\nSTEP 6: Budget Splitter")
    print("-" * 80)
    splitter = BudgetSplitter(default_explore_share=0.10)
    exploit_budget, explore_budget = splitter.split_budget(decision.total_weekly_budget)
    print(f"  Total: ${decision.total_weekly_budget:,.2f}")
    print(f"  Exploit: ${exploit_budget:,.2f} ({exploit_budget/decision.total_weekly_budget*100:.1f}%)")
    print(f"  Explore: ${explore_budget:,.2f} ({explore_budget/decision.total_weekly_budget*100:.1f}%)")
    
    # Step 7: Exploit Allocator
    print("\n\nSTEP 7: Exploit Allocator")
    print("-" * 80)
    exploit_allocator = ExploitAllocator()
    allocations = exploit_allocator.allocate(
        exploit_budget, transitions, campaign_map, candidate_map
    )
    
    total_exploit_allocated = sum(a.exploit_budget for a in allocations.values())
    print(f"  Exploit budget allocated: ${total_exploit_allocated:,.2f} / ${exploit_budget:,.2f}")
    print(f"  Utilization: {total_exploit_allocated/exploit_budget*100:.1f}%")
    
    for campaign_id, alloc in allocations.items():
        print(f"\n  Campaign {campaign_id}:")
        print(f"    Exploit budget: ${alloc.exploit_budget:,.2f}")
        print(f"    Reason codes: {[rc.value for rc in alloc.reason_codes]}")
    
    # Step 8: Explore Allocator
    print("\n\nSTEP 8: Explore Allocator")
    print("-" * 80)
    explore_allocator = ExploreAllocator()
    allocations = explore_allocator.allocate(
        explore_budget, transitions, allocations, campaign_map, candidate_map
    )
    
    total_explore_allocated = sum(a.explore_budget for a in allocations.values())
    print(f"  Explore budget allocated: ${total_explore_allocated:,.2f} / ${explore_budget:,.2f}")
    print(f"  Utilization: {total_explore_allocated/explore_budget*100:.1f}%")
    
    print("\n\nFINAL ALLOCATIONS:")
    print("-" * 80)
    total_allocated = sum(a.planned_budget for a in allocations.values())
    print(f"Total allocated: ${total_allocated:,.2f} / ${decision.total_weekly_budget:,.2f}")
    print(f"Utilization: {total_allocated/decision.total_weekly_budget*100:.1f}%")
    
    for campaign_id, alloc in allocations.items():
        print(f"\n  {campaign_id}:")
        print(f"    Planned: ${alloc.planned_budget:,.2f}")
        print(f"    Exploit: ${alloc.exploit_budget:,.2f}")
        print(f"    Explore: ${alloc.explore_budget:,.2f}")
    
    print("\n" + "=" * 80)
    print("DIAGNOSTIC TEST COMPLETE")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
