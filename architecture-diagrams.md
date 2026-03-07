# Weekly Planner System Architecture

## 1. High-Level System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    UPSTREAM SYSTEMS                                         │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐  │
│  │ Curve-Fitting    │  │  Incremental Rev │  │   Google Ads     │  │  Business Data   │  │
│  │   Subsystem      │  │ Prediction Model │  │      API         │  │     Systems      │  │
│  │                  │  │                  │  │                  │  │                  │  │
│  │ • Spend curves   │  │ • Expected μ     │  │ • Campaign state │  │ • Promo calendar │  │
│  │ • Response funcs │  │ • Uncertainty σ  │  │ • Actual spend   │  │ • Seasonality    │  │
│  │ • Marginal gains │  │ • Quantiles      │  │ • Performance    │  │ • Inventory      │  │
│  └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘  │
│           │                     │                     │                     │             │
└───────────┼─────────────────────┼─────────────────────┼─────────────────────┼─────────────┘
            │                     │                     │                     │
            └─────────────────────┴──────────┬──────────┴─────────────────────┘
                                             │
                                             ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                   DATA LAYER                                                │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────────────────────┐  │
│  │                           campaign_week_predictions                                  │  │
│  │  week_start | campaign_id | spend_bucket | expected_rev | p10/p50/p90 | uncertainty │  │
│  └──────────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────────────────────┐  │
│  │                           campaign_planner_state                                     │  │
│  │  week_start | campaign_id | last_week_budget | min/max | must_run | campaign_family │  │
│  └──────────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────────────────────┐  │
│  │                           portfolio_state                                            │  │
│  │  annual_budget | ytd_spend | remaining | current_week | pacing_targets               │  │
│  └──────────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                             │
└─────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                              │
                                              ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                               WEEKLY PLANNER SERVICE                                        │
│                                  (Core Service)                                             │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│                          ┌────────────────────────────────┐                                │
│                          │   Planner Orchestrator         │                                │
│                          │   - Coordinate weekly runs     │                                │
│                          │   - Manage execution flow      │                                │
│                          └──────────────┬─────────────────┘                                │
│                                         │                                                   │
│                                         ▼                                                   │
│              ┌──────────────────────────────────────────────────────┐                      │
│              │          Internal Modules (see detailed diagram)     │                      │
│              │   1. Input Loader      6. Exploit Scorer             │                      │
│              │   2. Pacing Engine     7. Explore Scorer             │                      │
│              │   3. Constraint Engine 8. Budget Splitter            │                      │
│              │   4. Candidate Builder 9. Exploit Allocator          │                      │
│              │   5. Risk Engine      10. Explore Allocator          │                      │
│              │                       11. Merge + Repair             │                      │
│              │                       12. Recommendation Writer      │                      │
│              └──────────────────────────┬───────────────────────────┘                      │
│                                         │                                                   │
└─────────────────────────────────────────┼───────────────────────────────────────────────────┘
                                          │
                                          ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                      OUTPUTS                                                │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────────────────────┐  │
│  │                           weekly_budget_plan                                         │  │
│  │  run_id | week | campaign_id | planned_budget | exploit/explore | reason_codes      │  │
│  └──────────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                             │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐      │
│  │  Google Ads API │  │  Dashboard API  │  │  Audit Logs     │  │  Alerts         │      │
│  │  Budget Updates │  │  Visualizations │  │  Traceability   │  │  Notifications  │      │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  └─────────────────┘      │
│                                                                                             │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

## 2. Internal Module Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                          WEEKLY PLANNER INTERNAL FLOW                                       │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    ┌────────────────────────────────────────────────────────────────────┐
    │  1. INPUT LOADER                                                   │
    │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
    │  • Fetch campaign state                                            │
    │  • Fetch model predictions                                         │
    │  • Fetch portfolio state                                           │
    │  • Validate completeness                                           │
    │                                                                    │
    │  Output: PlanningContext object                                    │
    └──────────────────────────────┬─────────────────────────────────────┘
                                   │
                                   ▼
    ┌────────────────────────────────────────────────────────────────────┐
    │  2. PACING ENGINE                                                  │
    │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
    │  • Calculate weekly budget from remaining annual budget            │
    │  • Apply seasonality weights                                       │
    │  • Smooth week-over-week                                           │
    │  • Apply pacing constraints                                        │
    │                                                                    │
    │  Formula: B_t = (R_t × s_t) / Σ(s_j)                              │
    │  Output: total_weekly_budget                                       │
    └──────────────────────────────┬─────────────────────────────────────┘
                                   │
                    ┌──────────────┴──────────────┐
                    │                             │
                    ▼                             ▼
    ┌───────────────────────────┐  ┌──────────────────────────────────┐
    │  3. CONSTRAINT ENGINE     │  │  4. CANDIDATE SPEND BUILDER      │
    │  ━━━━━━━━━━━━━━━━━━━━━━━  │  │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
    │  • Campaign min/max       │  │  • Build spend buckets           │
    │  • Must-run floors        │  │  • Create spend grid per         │
    │  • WoW change limits      │  │    campaign                      │
    │  • Portfolio constraints  │  │  • Calculate deltas              │
    │  • Platform rules         │  │                                  │
    │                           │  │  Output: SpendCandidates[]       │
    │  Output: Constraints      │  └──────────────┬───────────────────┘
    └─────────────┬─────────────┘                 │
                  │                               │
                  └───────────┬───────────────────┘
                              │
                              ▼
              ┌───────────────────────────────────────┐
              │  5. RISK ENGINE                       │
              │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
              │  • Transform uncertainty to risk      │
              │  • Calculate risk-adjusted utility    │
              │  • Compute downside scores            │
              │  • Apply safety flags                 │
              │                                       │
              │  Formula: Utility = μ - ρ×σ           │
              │  Output: RiskScores[]                 │
              └─────────────────┬─────────────────────┘
                                │
                ┌───────────────┴───────────────┐
                │                               │
                ▼                               ▼
┌───────────────────────────┐    ┌──────────────────────────────┐
│  6. EXPLOIT SCORER        │    │  7. EXPLORE SCORER           │
│  ━━━━━━━━━━━━━━━━━━━━━━━  │    │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
│  • Score marginal gains   │    │  • Score information value   │
│  • Apply risk penalty     │    │  • Identify high-uncertainty │
│  • Rank opportunities     │    │  • Assess decision impact    │
│                           │    │                              │
│  Score = Δμ - ρ×Δσ        │    │  Score = Δσ × Impact         │
│  Output: ExploitScores[]  │    │  Output: ExploreScores[]     │
└─────────────┬─────────────┘    └──────────────┬───────────────┘
              │                                  │
              └──────────────┬───────────────────┘
                             │
                             ▼
              ┌───────────────────────────────────────┐
              │  8. BUDGET SPLITTER                   │
              │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
              │  • Split total budget                 │
              │  • Determine exploit vs explore       │
              │  • Apply policy (e.g., 90/10)         │
              │                                       │
              │  Output: exploit_pool, explore_pool   │
              └─────────────────┬─────────────────────┘
                                │
                ┌───────────────┴───────────────┐
                │                               │
                ▼                               ▼
┌───────────────────────────┐    ┌──────────────────────────────┐
│  9. EXPLOIT ALLOCATOR     │    │  10. EXPLORE ALLOCATOR       │
│  ━━━━━━━━━━━━━━━━━━━━━━━  │    │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
│  • Greedy marginal        │    │  • Safe exploration          │
│  • Maximize risk-adj rev  │    │  • Cap per campaign          │
│  • Respect constraints    │    │  • Diversify learning        │
│                           │    │                              │
│  Output: ExploitPlan[]    │    │  Output: ExplorePlan[]       │
└─────────────┬─────────────┘    └──────────────┬───────────────┘
              │                                  │
              └──────────────┬───────────────────┘
                             │
                             ▼
              ┌───────────────────────────────────────┐
              │  11. MERGE + REPAIR                   │
              │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
              │  • Combine exploit + explore          │
              │  • Enforce all constraints            │
              │  • Handle conflicts                   │
              │  • Smooth large changes               │
              │  • Redistribute leftover budget       │
              │                                       │
              │  Output: FinalPlan                    │
              └─────────────────┬─────────────────────┘
                                │
                                ▼
              ┌───────────────────────────────────────┐
              │  12. RECOMMENDATION WRITER            │
              │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
              │  • Generate final budgets             │
              │  • Compute reason codes               │
              │  • Write audit metadata               │
              │  • Prepare API responses              │
              │  • Log execution details              │
              │                                       │
              │  Output: WeeklyBudgetPlan             │
              └───────────────────────────────────────┘
```

## 3. Data Flow Diagram

```
External Data Sources
         │
         ├──► Model Predictions ──────────┐
         │                                 │
         ├──► Campaign State ──────────────┤
         │                                 │
         ├──► Portfolio State ─────────────┼──► Input Loader ──► PlanningContext
         │                                 │                            │
         └──► Business Context ────────────┘                            │
                                                                        │
                                                                        ▼
                                                            ┌───────────────────┐
                                                            │  Core Processing  │
                                                            │    Pipeline       │
                                                            └─────────┬─────────┘
                                                                      │
                                                                      ▼
                                            ┌─────────────────────────────────────┐
                                            │     Budget Allocation Decision      │
                                            │  • Total weekly: $X                 │
                                            │  • Exploit: $Y                      │
                                            │  • Explore: $Z                      │
                                            └─────────────┬───────────────────────┘
                                                          │
                    ┌─────────────────────────────────────┼─────────────────────────────────────┐
                    │                                     │                                     │
                    ▼                                     ▼                                     ▼
         ┌──────────────────┐              ┌──────────────────────┐              ┌──────────────────┐
         │  Database        │              │  Google Ads API      │              │  Dashboard       │
         │  • Budget Plan   │              │  • Update Budgets    │              │  • Visualization │
         │  • Audit Logs    │              │  • Push Changes      │              │  • Alerts        │
         └──────────────────┘              └──────────────────────┘              └──────────────────┘
```

## 4. Component Dependencies

```
┌─────────────────────────────────────────────────────────────────┐
│                        Component Layer                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌────────────────┐                                            │
│  │  Orchestrator  │                                            │
│  └────────┬───────┘                                            │
│           │                                                    │
│           ├──► InputLoader                                     │
│           ├──► PacingEngine                                    │
│           ├──► ConstraintEngine                                │
│           ├──► CandidateBuilder ──► SpendBucketizer            │
│           ├──► RiskEngine ──► UncertaintyTransformer           │
│           ├──► ExploitScorer ──► MarginalGainCalculator        │
│           ├──► ExploreScorer ──► InformationValueCalculator    │
│           ├──► BudgetSplitter                                  │
│           ├──► ExploitAllocator ──► GreedyOptimizer            │
│           ├──► ExploreAllocator ──► SafeExplorer               │
│           ├──► MergeRepair ──► ConstraintValidator             │
│           └──► RecommendationWriter ──► AuditLogger            │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```
