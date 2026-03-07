# Weekly Planner - Google Ads Budget Optimization System

A production-ready service that optimizes Google Ads campaign budgets weekly using risk-adjusted incremental revenue forecasts.

## Overview

The Weekly Planner is a complete system implementation based on the detailed design specification. It runs every week to:
- Calculate optimal total weekly budget from remaining annual budget
- Allocate budgets across campaigns using exploit/explore strategy
- Apply risk-aware adjustments and business constraints
- Generate actionable recommendations with full audit trails

## Quick Start

```bash
# 1. Start all services with Docker
docker-compose up -d

# 2. Create a weekly plan
curl -X POST http://localhost:8000/api/v1/plan \
  -H "Content-Type: application/json" \
  -d '{"week_start": "2024-04-01", "dry_run": true}'

# 3. View Grafana dashboards
open http://localhost:3000  # admin/admin
```

## What's Implemented

✅ **Complete Core Engine** (`weekly_planner/`)
- 12-module planning pipeline
- Risk-adjusted optimization
- Constraint enforcement
- Full audit trails

✅ **Production API** (`api/`)
- FastAPI REST endpoints
- Health checks
- Prometheus metrics

✅ **Database Schema** (`db/`)
- PostgreSQL with proper indexes
- Input/output tables
- Sample data

✅ **Deployment Ready**
- Docker Compose
- Configuration management
- Monitoring stack (Prometheus + Grafana)

✅ **Documentation**
- System architecture diagrams
- Implementation guide
- API documentation

## Architecture

See `architecture-diagrams.md` for visual system diagrams.

**High-Level Flow:**
```
Data Sources → Input Loader → Pacing Engine → Candidate Builder → Risk Scoring
    → Exploit/Explore Allocation → Constraint Repair → Output Generation
```

**12 Core Modules:**
1. Input Loader
2. Pacing Engine  
3. Constraint Engine (embedded)
4. Candidate Builder
5. Risk Engine
6. Exploit Scorer
7. Explore Scorer
8. Budget Splitter
9. Exploit Allocator
10. Explore Allocator
11. Merge + Repair
12. Recommendation Writer

## Key Features

### Pacing Algorithm
```python
# Seasonality-adjusted rolling pacing
B_t = (R_t × s_t) / Σ(s_j)  # Base weekly budget
B_t = α × B_t + (1-α) × B_{t-1}  # Smoothed
```

### Risk-Adjusted Utility
```python
# Penalize uncertainty
U(c,b) = μ(c,b) - ρ × σ(c,b)
```

### Exploit/Explore Strategy
- 90% budget to proven high-performers (exploit)
- 10% budget to uncertain opportunities (explore)
- Greedy marginal allocation with safety constraints

## Project Structure

```
.
├── weekly_planner/          # Core planning engine (12 modules)
├── api/                     # REST API (FastAPI)
├── config/                  # Configuration files
├── db/                      # Database schema
├── architecture-diagrams.md # System design visuals
├── PROJECT_OVERVIEW.md      # Detailed overview
├── IMPLEMENTATION.md        # Developer guide
├── requirements.txt         # Python dependencies
├── Dockerfile              # Container image
└── docker-compose.yml      # Multi-service orchestration
```

## Documentation

- **`architecture-diagrams.md`** - System architecture with ASCII diagrams
- **`PROJECT_OVERVIEW.md`** - High-level system description, algorithms, deployment
- **`IMPLEMENTATION.md`** - Detailed implementation guide with code examples
- **This README (below)** - Original design specification

## API Endpoints

```bash
POST   /api/v1/plan                    # Create weekly plan
GET    /api/v1/plan/{run_id}           # Get plan summary
GET    /api/v1/plan/{run_id}/campaigns # Get campaign details
POST   /api/v1/plan/{run_id}/push      # Push to Google Ads
GET    /health                         # Health check
```

## Configuration

Edit `config/planner_config.yaml`:

```yaml
planner:
  smoothing_alpha: 0.7           # Pacing smoothness
  risk_aversion: 2.0             # Risk penalty strength
  default_explore_share: 0.10    # 10% exploration
  max_wow_change_pct: 0.4        # Max 40% WoW change
```

## Monitoring

- **Prometheus**: http://localhost:9091
- **Grafana**: http://localhost:3000
- **Metrics**: Execution time, budget allocated, campaign count, errors

## Next Steps

1. Integrate Google Ads API (replace mock data client)
2. Add scheduled weekly runs
3. Implement alerts and notifications
4. Add authentication
5. Load test with large portfolios (1000+ campaigns)

## Support

- See `IMPLEMENTATION.md` for detailed setup instructions
- Check `PROJECT_OVERVIEW.md` for system design details
- Review `architecture-diagrams.md` for visual architecture

---

# Original Design Specification

Here is a detailed system design for the Weekly Planner only — the service that runs every week, consumes model outputs, and produces campaign budgets.

1. Purpose

The weekly planner decides, for week t:
	•	total Google Ads budget to deploy this week
	•	campaign-level budget allocation
	•	exploit vs explore split
	•	risk-aware adjustments
	•	safe pacing against the annual remaining budget

It sits above Google Ads. Google Ads still handles campaign delivery and auction-time bidding. In the API, campaign budgets are separate resources attached to campaigns, and budgets can be shared or non-shared; some campaign types like Performance Max have specific budget constraints.  

⸻

2. Planner responsibilities

The weekly planner should own:
	1.	Weekly pacing
	•	decide how much to spend this week out of the annual remaining budget
	2.	Campaign allocation
	•	assign weekly budget across campaigns
	3.	Explore / exploit
	•	keep most spend on proven campaigns
	•	reserve some spend for uncertain but potentially high-upside campaigns or spend regions
	4.	Risk management
	•	use uncertainty from the prediction subsystem
	•	prevent overly aggressive reallocations
	5.	Operational safety
	•	respect min/max budgets, campaign floors, caps, and week-over-week change limits

It should not own:
	•	impression-level bidding
	•	keyword or asset optimization
	•	creative selection
	•	incrementality experiments themselves

⸻

3. External assumptions

The planner assumes these upstream pieces already exist:

3.1 Curve-fitting subsystem

Returns spend-response curves by campaign.

3.2 Incremental revenue prediction subsystem

For each campaign and candidate spend level, returns:
	•	expected incremental revenue
	•	uncertainty / quantiles
	•	marginal gain

3.3 Data layer

Provides historical spend, performance, campaign settings, and business context from Google Ads API and internal systems. Google Ads provides reporting APIs for campaign performance, budget resources, and planning helpers like Performance Planner and simulators that estimate performance under alternative budget or target settings.  

⸻

4. High-level planner architecture
Infer the system diagram

⸻

5. Input

5.1 Required runtime inputs

Portfolio state
	•	annual budget
	•	YTD actual spend
	•	remaining annual budget
	•	current fiscal week
	•	pacing targets by month / quarter

Campaign state
	•	campaign id
	•	campaign type
	•	objective
	•	current budget
	•	last week spend
	•	min budget
	•	max budget
	•	must-run flag
	•	campaign family
	•	bid strategy type
	•	target ROAS / target CPA if relevant

Week context
	•	promo intensity
	•	seasonality index
	•	inventory readiness
	•	product or market priority
	•	holiday / launch flags

Model outputs

For each (campaign, spend_bucket, week):
	•	expected incremental revenue mu
	•	uncertainty sigma or quantiles
	•	p10 / p50 / p90
	•	marginal incremental revenue
	•	recommended stable min/max spend

Optional platform hints
	•	Performance Planner outputs
	•	budget / target simulator outputs
	•	recommended budgets
	•	“limited by budget” signals

These are useful as priors or diagnostics, not the final objective. Google says Performance Planner forecasts are refreshed daily, based on recent history, adjusted for seasonality, and recommends weekly planning when markets are unstable. Google also provides bid, budget, and target simulators to estimate alternative outcomes.  

⸻

6. Outputs

For each weekly run:

Portfolio output
	•	week_start
	•	total weekly budget
	•	exploit budget amount
	•	explore budget amount
	•	expected total incremental revenue
	•	downside summary
	•	pacing status

Campaign output
	•	campaign id
	•	planned weekly budget
	•	exploit budget share
	•	explore budget share
	•	expected incremental revenue
	•	p10 and p90
	•	marginal next-dollar return
	•	reason codes

Reason codes

Examples:
	•	HIGH_CONFIDENCE_WINNER
	•	EXPLORE_UNCERTAIN_UPSIDE
	•	MIN_SUPPORT_BUDGET
	•	CAPPED_BY_RISK
	•	CAPPED_BY_WEEKLY_CHANGE
	•	PACING_REDUCTION
	•	STRATEGIC_MUST_RUN

⸻

7. Internal modules of the planner
Infer the system diagram

8. Detailed module design

8.1 Input Loader

Responsibilities
	•	fetch latest actuals through week t-1
	•	fetch remaining annual budget
	•	fetch campaign states and constraints
	•	fetch model scores for week t
	•	validate completeness and freshness

Validation

Fail the run or degrade safely if:
	•	prediction table missing for too many campaigns
	•	annual remaining budget inconsistent
	•	campaign metadata missing
	•	all budgets zeroed unintentionally

Output contract

A single normalized in-memory planning object:

PlanningContext {
  week_start,
  remaining_annual_budget,
  portfolio_constraints,
  campaigns[],
  predictions[campaign_id][spend_bucket],
  week_context
}


⸻

8.2 Pacing Engine

Goal

Choose the total spend this week before campaign allocation.

Inputs
	•	remaining annual budget
	•	weeks remaining
	•	seasonality weights
	•	promo expectations
	•	historical pacing target
	•	finance constraints

Logic

Use a rolling pacing rule such as:

B_t^{base} = \frac{R_t \cdot s_t}{\sum_{j=t}^{T} s_j}

Where:
	•	R_t = remaining annual budget
	•	s_t = opportunity / seasonality weight for week t
	•	T = last week of year

Then smooth:

B_t = \alpha B_t^{base} + (1-\alpha) B_{t-1}^{adj}

And clamp:
	•	min weekly pace
	•	max weekly pace
	•	max week-over-week change

Notes

This aligns with Google’s own recommendation to plan weekly when conditions change and with forecast tools that adjust for seasonality and recent trends.  

Output
	•	total weekly budget
	•	pacing diagnostics:
	•	ahead of pace
	•	on pace
	•	behind pace

⸻

8.3 Constraint Engine

Responsibilities

Translate business rules into machine-checkable constraints.

Constraint categories

Budget constraints
	•	total weekly budget must equal pacing decision
	•	cannot exceed remaining annual budget

Campaign constraints
	•	min_budget_c
	•	max_budget_c
	•	must_run_floor_c
	•	max_wow_increase_pct_c
	•	max_wow_decrease_pct_c

Portfolio constraints
	•	brand minimum share
	•	acquisition minimum share
	•	market or region caps
	•	strategic campaign floors
	•	max exploration concentration

Platform constraints
	•	campaign types requiring non-shared budgets
	•	budget resource limitations
	•	recommended minimums for stable ramping

For example, Google’s Performance Max guidance says it requires a non-shared budget and recommends average daily budget at least three times target CPA or cost per conversion for stable ramp-up.  

Output

A constraint object consumed by the optimizer.

⸻

8.4 Candidate Spend Builder

Goal

Convert each campaign into discrete candidate budgets for the week.

Why buckets

Buckets make:
	•	optimization simpler
	•	explanations easier
	•	risk scoring clearer
	•	exploration by spend region possible

Example bucket construction

For campaign c:
	•	include current budget neighborhood
	•	include model-recommended min/max stable spend
	•	include strategic bounds

Example:

[0, 25k, 50k, 75k, 100k, 125k, 150k]

Or dynamic:

[0.5x last_week, 0.75x, 1.0x, 1.25x, 1.5x, 2.0x]

Output

For each campaign:
	•	ordered spend grid
	•	incremental deltas between adjacent buckets

⸻

8.5 Risk Engine

Goal

Transform raw uncertainty into optimizer-usable risk measures.

Inputs
	•	mean mu
	•	stddev sigma or quantiles
	•	p10 / p50 / p90
	•	downside probability
	•	campaign class risk multipliers

Example risk measures
	•	variance penalty
	•	lower confidence bound
	•	p10 shortfall
	•	probability marginal return < hurdle

Recommended MVP metric

Use:
Utility^{safe}_{c,b} = \mu_{c,b} - \rho \sigma_{c,b}

For large budget jumps, optionally require:
p10_{c,b} \ge \text{threshold}

Output

For each candidate bucket:
	•	risk-adjusted mean
	•	downside score
	•	safety flags

⸻

8.6 Exploit Scorer

Goal

Score candidate spend increments for pure performance.

Instead of scoring total budget, score delta buckets.

For adjacent buckets b_{j-1} \to b_j:

\Delta \mu_{c,j} = \mu_c(b_j) - \mu_c(b_{j-1})

\Delta risk_{c,j} = risk_c(b_j) - risk_c(b_{j-1})

Exploit score:

Score^{exploit}_{c,j} = \Delta \mu_{c,j} - \rho \Delta risk_{c,j}

This means the planner allocates the next dollars where risk-adjusted marginal incremental revenue is highest.

Output

A ranked list of marginal budget opportunities.

⸻

8.7 Explore Scorer

Goal

Intentionally buy information for next week.

Core principle

Explore where:
	•	uncertainty is high
	•	scalable upside exists
	•	learning would likely change future allocation

Simple UCB-style score

Score^{explore}_{c,j} = \Delta \mu_{c,j} + \beta \Delta \sigma_{c,j}

Better score

Score^{explore}_{c,j} = \Delta \sigma_{c,j} \times DecisionImpact_{c,j}

Where DecisionImpact is high when:
	•	campaign could absorb more budget later
	•	uncertainty is near a likely future operating point
	•	campaign is strategically important

Output

A ranked exploration list of campaign spend increments.

⸻

8.8 Budget Splitter

Goal

Split weekly budget into:
	•	exploit pool
	•	explore pool

Policy

MVP:
	•	fixed split, e.g. 90% exploit / 10% explore

Advanced:
	•	dynamic split based on portfolio uncertainty:
	•	if many campaigns are well known → reduce explore
	•	if new season / promo / new campaigns → increase explore

Example rule

ExploreShare_t = clip(e_{min}, e_{max}, a + b \cdot PortfolioUncertainty_t)

Output
	•	exploit_budget
	•	explore_budget

⸻

8.9 Exploit Allocator

Goal

Allocate exploit budget to maximize risk-adjusted incremental revenue.

Simple algorithm

Greedy marginal allocation:
	1.	start all campaigns at required minimums
	2.	repeatedly assign the next budget bucket to the campaign with highest exploit score
	3.	stop when exploit budget exhausted or constraints block more allocation

Why this works

It is simple, interpretable, and effective when response curves are monotone and diminishing.

Alternative

Use dynamic programming or nonlinear optimization if:
	•	many portfolio constraints
	•	non-convex rules
	•	integer budget granularity matters

Output

Exploit allocation by campaign.

⸻

8.10 Explore Allocator

Goal

Allocate exploration budget safely.

Policy
	•	exclude obvious losers
	•	prioritize uncertain but scalable campaigns
	•	cap exploration per campaign
	•	avoid excessive concentration

Algorithm

Greedy over exploration scores with safety filters:
	•	max_explore_share_per_campaign
	•	max_total_risky_budget
	•	only one or two uncertain jumps per campaign

Output

Explore allocation by campaign.

⸻

8.11 Merge + Repair

Goal

Combine exploit and explore plans and enforce all constraints.

Common repairs
	•	if merged budget exceeds campaign max → trim
	•	if portfolio share constraints violated → rebalance
	•	if week-over-week change too high → smooth
	•	if leftover budget remains after trims → redistribute among eligible campaigns

Output

Final valid weekly plan.

⸻

8.12 Recommendation Writer

Responsibilities

Produce:
	•	final campaign budgets
	•	expected incremental revenue
	•	risk summary
	•	reason codes
	•	audit metadata

Audit fields
	•	run id
	•	model version ids
	•	constraint set version
	•	optimization policy version
	•	input snapshot references

⸻

9. Planner API design

9.1 Main planning API


⸻


⸻

10. Data schema for the planner

10.1 Input table: campaign_week_predictions

column	type	notes
week_start	date	planning week
campaign_id	string	campaign
spend_bucket	float	candidate weekly spend
expected_incremental_revenue	float	mean
p10_incremental_revenue	float	downside
p50_incremental_revenue	float	median
p90_incremental_revenue	float	upside
marginal_incremental_revenue	float	next-dollar estimate
uncertainty	float	std or similar
recommended_min_spend	float	optional
recommended_max_spend	float	optional
model_version	string	traceability

10.2 State table: campaign_planner_state

column	type
week_start	date
campaign_id	string
last_week_budget	float
last_week_spend	float
current_budget	float
min_budget	float
max_budget	float
must_run_flag	bool
campaign_family	string
objective_type	string

10.3 Output table: weekly_budget_plan

column	type
run_id	string
week_start	date
campaign_id	string
planned_budget	float
exploit_budget	float
explore_budget	float
expected_incremental_revenue	float
p10_incremental_revenue	float
reason_codes	array
planner_version	string


⸻

11. Core algorithm

11.1 End-to-end algorithm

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
12. Optionally push budgets to Google Ads


