# Weekly Planner - Implementation Guide

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set Up Database

```bash
# Start PostgreSQL with Docker
docker-compose up -d postgres

# Or connect to existing PostgreSQL instance
export DB_HOST=localhost
export DB_PORT=5432
export DB_NAME=planner
export DB_USER=planner_user
export DB_PASSWORD=planner_pass
```

### 3. Run the API

```bash
# Development mode
uvicorn api.planner_api:app --reload --host 0.0.0.0 --port 8000

# Production mode
uvicorn api.planner_api:app --workers 4 --host 0.0.0.0 --port 8000
```

### 4. Test the API

```bash
# Health check
curl http://localhost:8000/health

# Create a weekly plan
curl -X POST http://localhost:8000/api/v1/plan \
  -H "Content-Type: application/json" \
  -d '{
    "week_start": "2024-04-01",
    "dry_run": true
  }'
```

## Project Structure

```
weekly-planner/
├── weekly_planner/           # Core planning engine
│   ├── __init__.py
│   ├── models.py            # Data models
│   ├── input_loader.py      # Loads planning inputs
│   ├── pacing_engine.py     # Weekly budget pacing
│   ├── candidate_builder.py # Spend bucket creation
│   ├── risk_engine.py       # Risk scoring
│   ├── scorers.py           # Exploit & explore scoring
│   ├── allocators.py        # Budget allocation
│   ├── merge_repair.py      # Constraint enforcement
│   ├── orchestrator.py      # Main coordinator
│   └── recommendation_writer.py  # Output generation
├── api/                     # REST API layer
│   ├── __init__.py
│   ├── planner_api.py       # FastAPI endpoints
│   └── data_client.py       # Data access layer
├── config/                  # Configuration
│   └── planner_config.yaml
├── db/                      # Database schema
│   └── init.sql
├── architecture-diagrams.md # System architecture
├── PROJECT_OVERVIEW.md      # High-level overview
├── requirements.txt         # Python dependencies
├── Dockerfile              # Container definition
└── docker-compose.yml      # Multi-service setup
```

## Module Overview

### Core Planning Engine

#### 1. Input Loader (`input_loader.py`)
Fetches and validates:
- Portfolio state (annual budget, YTD spend)
- Campaign states (current budgets, constraints)
- Model predictions (incremental revenue forecasts)
- Week context (seasonality, promos)

```python
from weekly_planner.input_loader import InputLoader

loader = InputLoader(data_client)
context = loader.load_planning_context(week_start=date(2024, 4, 1))
```

#### 2. Pacing Engine (`pacing_engine.py`)
Calculates total weekly budget using rolling pacing formula:

```python
from weekly_planner.pacing_engine import PacingEngine

engine = PacingEngine(smoothing_alpha=0.7)
pacing = engine.calculate_weekly_budget(context, last_week_budget=150000)
print(f"Total weekly budget: ${pacing.total_weekly_budget:,.0f}")
```

#### 3. Candidate Builder (`candidate_builder.py`)
Creates discrete spend buckets per campaign:

```python
from weekly_planner.candidate_builder import CandidateBuilder

builder = CandidateBuilder()
candidates = builder.build_candidates(context)
# Returns list of SpendCandidate objects with revenue predictions
```

#### 4. Risk Engine (`risk_engine.py`)
Transforms uncertainty into risk-adjusted scores:

```python
from weekly_planner.risk_engine import RiskEngine

risk_engine = RiskEngine(risk_aversion=2.0)
risk_scores = risk_engine.score_candidates(candidates)
# Applies utility function: U = μ - ρ×σ
```

#### 5. Scorers (`scorers.py`)
**Exploit Scorer** - Marginal performance gains:
```python
from weekly_planner.scorers import ExploitScorer

exploit = ExploitScorer(risk_aversion=2.0)
transitions = exploit.score_transitions(candidates, risk_scores, campaigns)
# Score = Δμ - ρ×Δσ
```

**Explore Scorer** - Information value:
```python
from weekly_planner.scorers import ExploreScorer

explore = ExploreScorer(exploration_bonus=1.0)
transitions = explore.score_transitions(transitions, candidates, campaigns)
# Score = Δσ × DecisionImpact
```

#### 6. Allocators (`allocators.py`)
**Budget Splitter** - Divides exploit/explore pools:
```python
from weekly_planner.allocators import BudgetSplitter

splitter = BudgetSplitter(default_explore_share=0.10)
exploit_budget, explore_budget = splitter.split_budget(total_budget)
# Default: 90% exploit, 10% explore
```

**Exploit Allocator** - Greedy marginal allocation:
```python
from weekly_planner.allocators import ExploitAllocator

allocator = ExploitAllocator()
allocations = allocator.allocate(exploit_budget, transitions, campaigns, candidates)
# Maximizes risk-adjusted incremental revenue
```

**Explore Allocator** - Safe exploration:
```python
from weekly_planner.allocators import ExploreAllocator

explorer = ExploreAllocator()
allocations = explorer.allocate(explore_budget, transitions, allocations, campaigns, candidates)
# Adds exploration budget to uncertain opportunities
```

#### 7. Merge & Repair (`merge_repair.py`)
Enforces all constraints:

```python
from weekly_planner.merge_repair import MergeRepair

merger = MergeRepair()
final_allocations = merger.merge_and_repair(
    allocations, campaigns, portfolio_constraints, total_budget
)
# Ensures all budgets satisfy min/max, WoW change limits, etc.
```

#### 8. Orchestrator (`orchestrator.py`)
Coordinates the complete pipeline:

```python
from weekly_planner import WeeklyPlannerOrchestrator

orchestrator = WeeklyPlannerOrchestrator(data_client, config)
plan = orchestrator.run_weekly_plan(week_start=date(2024, 4, 1))

print(f"Run ID: {plan.run_id}")
print(f"Total Budget: ${plan.total_weekly_budget:,.0f}")
print(f"Campaigns: {len(plan.campaign_allocations)}")
```

### API Layer

The API wraps the orchestrator in REST endpoints:

```python
# api/planner_api.py
from fastapi import FastAPI
from weekly_planner import WeeklyPlannerOrchestrator

app = FastAPI()
orchestrator = WeeklyPlannerOrchestrator(data_client, config)

@app.post("/api/v1/plan")
async def create_weekly_plan(request: PlanRequest):
    plan = orchestrator.run_weekly_plan(request.week_start)
    return PlanResponse.from_plan(plan)
```

## Configuration

Edit `config/planner_config.yaml`:

```yaml
planner:
  # Pacing
  smoothing_alpha: 0.7              # Higher = more responsive
  max_wow_change_pct: 0.4           # Max 40% WoW change
  
  # Risk
  risk_aversion: 2.0                # Higher = more conservative
  
  # Explore/Exploit
  default_explore_share: 0.10       # 10% exploration
  
  # Allocators
  max_explore_per_campaign_pct: 0.3 # Max 30% per campaign
```

## Data Schema

### Input Tables

**portfolio_state**
```sql
week_start DATE PRIMARY KEY
annual_budget DECIMAL(15,2)
ytd_actual_spend DECIMAL(15,2)
remaining_annual_budget DECIMAL(15,2)
current_fiscal_week INTEGER
weeks_remaining INTEGER
```

**campaign_planner_state**
```sql
week_start DATE
campaign_id VARCHAR(255)
current_budget DECIMAL(15,2)
min_budget DECIMAL(15,2)
max_budget DECIMAL(15,2)
must_run_flag BOOLEAN
```

**campaign_week_predictions**
```sql
week_start DATE
campaign_id VARCHAR(255)
spend_bucket DECIMAL(15,2)
expected_incremental_revenue DECIMAL(15,2)
p10/p50/p90_incremental_revenue DECIMAL(15,2)
uncertainty DECIMAL(15,2)
```

### Output Tables

**weekly_budget_plan**
```sql
run_id UUID PRIMARY KEY
week_start DATE
total_weekly_budget DECIMAL(15,2)
exploit_budget DECIMAL(15,2)
explore_budget DECIMAL(15,2)
```

**campaign_allocations**
```sql
run_id UUID
campaign_id VARCHAR(255)
planned_budget DECIMAL(15,2)
exploit_budget DECIMAL(15,2)
explore_budget DECIMAL(15,2)
reason_codes TEXT[]
```

## Deployment

### Docker Compose (Recommended)

```bash
# Start all services
docker-compose up -d

# Check logs
docker-compose logs -f planner-api

# Stop services
docker-compose down
```

Services started:
- `planner-api` - Main API (port 8000)
- `postgres` - Database (port 5432)
- `prometheus` - Metrics (port 9091)
- `grafana` - Dashboards (port 3000)

### Kubernetes

```bash
# Apply k8s manifests (TODO: create these)
kubectl apply -f k8s/

# Check deployment
kubectl get pods -l app=weekly-planner
```

## Testing

### Unit Tests

```bash
pytest tests/unit/ -v
```

### Integration Tests

```bash
# Start test database
docker-compose -f docker-compose.test.yml up -d

# Run integration tests
pytest tests/integration/ -v

# Cleanup
docker-compose -f docker-compose.test.yml down
```

### End-to-End Test

```bash
# Start full stack
docker-compose up -d

# Run E2E test
python tests/e2e/test_full_flow.py

# Check results
curl http://localhost:8000/api/v1/plan/latest
```

## Monitoring

### Prometheus Metrics

Available at `http://localhost:9091/metrics`:

- `planner_run_duration_seconds` - Execution time histogram
- `planner_budget_allocated_total` - Total budget allocated
- `planner_campaigns_processed` - Campaign count gauge
- `planner_errors_total` - Error counter

### Grafana Dashboards

Access at `http://localhost:3000` (admin/admin):

1. **Planning Overview** - Weekly budget trends, pacing status
2. **Campaign Performance** - Exploit/explore split, top campaigns
3. **System Health** - API latency, error rates, database connections

## Troubleshooting

### API won't start
```bash
# Check logs
docker-compose logs planner-api

# Common issues:
# - Database not ready: wait 30s for postgres init
# - Port conflict: change port in docker-compose.yml
# - Missing env vars: check .env file
```

### Plan generation fails
```bash
# Check input data
psql -h localhost -U planner_user -d planner -c "
  SELECT COUNT(*) FROM campaign_week_predictions 
  WHERE week_start = '2024-04-01'
"

# Should return > 0 rows
```

### Budget allocations look wrong
```bash
# Check configuration
cat config/planner_config.yaml | grep risk_aversion

# Enable debug logging
export LOG_LEVEL=DEBUG
docker-compose restart planner-api
```

## Next Steps

1. **Integrate with Google Ads API** - Replace mock data client with real API calls
2. **Add scheduled jobs** - Set up cron to run planner weekly
3. **Implement monitoring** - Set up alerts for plan failures
4. **Add authentication** - Secure API endpoints
5. **Performance tuning** - Optimize for large campaign portfolios (1000+)

## Support

For questions or issues:
- See `PROJECT_OVERVIEW.md` for system design
- See `architecture-diagrams.md` for visual diagrams
- Check logs: `docker-compose logs -f planner-api`
