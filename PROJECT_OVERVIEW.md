# Weekly Planner System - Project Overview

## Purpose

The Weekly Planner is a budget optimization service for Google Ads campaigns. It decides:
- Total Google Ads budget to deploy each week
- Campaign-level budget allocation
- Exploit vs explore split
- Risk-aware adjustments
- Safe pacing against annual remaining budget

## Architecture

The system consists of three main layers:

### 1. Data Layer
- **PostgreSQL database** with campaign states, predictions, and historical data
- **Google Ads API integration** for campaign metadata and performance data
- **Model prediction inputs** from upstream ML systems

### 2. Core Planning Engine (`weekly_planner/`)

The planning engine follows a 12-step pipeline:

1. **Input Loader** - Fetches and validates all planning inputs
2. **Pacing Engine** - Determines total weekly budget using seasonality-adjusted rolling pace
3. **Constraint Engine** - Translates business rules into machine-checkable constraints
4. **Candidate Builder** - Creates discrete spend buckets for each campaign
5. **Risk Engine** - Transforms uncertainty into risk-adjusted utility scores
6. **Exploit Scorer** - Scores marginal gains for performance optimization
7. **Explore Scorer** - Scores information value for learning opportunities
8. **Budget Splitter** - Divides budget into exploit (90%) and explore (10%) pools
9. **Exploit Allocator** - Greedy allocation to maximize risk-adjusted incremental revenue
10. **Explore Allocator** - Safe allocation for high-uncertainty, high-potential opportunities
11. **Merge + Repair** - Combines plans and enforces all constraints
12. **Recommendation Writer** - Produces final budgets with reason codes and audit logs

### 3. API Layer (`api/`)

RESTful API built with FastAPI:
- `POST /api/v1/plan` - Create new weekly plan
- `GET /api/v1/plan/{run_id}` - Retrieve plan summary
- `GET /api/v1/plan/{run_id}/campaigns` - Get campaign-level details
- `POST /api/v1/plan/{run_id}/push` - Push budgets to Google Ads
- `GET /health` - Health check

## Key Algorithms

### Pacing Formula
```
B_t^base = (R_t × s_t) / Σ(s_j) for j=t to T
B_t = α × B_t^base + (1-α) × B_{t-1}
```
Where:
- R_t = remaining annual budget
- s_t = seasonality weight for week t
- α = smoothing factor (default 0.7)

### Risk-Adjusted Utility
```
U(c,b) = μ(c,b) - ρ × σ(c,b)
```
Where:
- μ = expected incremental revenue
- σ = uncertainty (std dev)
- ρ = risk aversion parameter (default 2.0)

### Exploit Score (Marginal Allocation)
```
Score_exploit = Δμ - ρ × Δσ
```

### Explore Score (Information Value)
```
Score_explore = Δσ × DecisionImpact
```

## Data Models

### Input Tables
- `portfolio_state` - Annual budget, YTD spend, remaining budget
- `campaign_planner_state` - Campaign configs, min/max budgets, must-run flags
- `campaign_week_predictions` - Model outputs: μ, σ, quantiles, marginal gains
- `week_context` - Seasonality, promo intensity, inventory readiness

### Output Tables
- `weekly_budget_plan` - Plan summary with total budgets and pacing status
- `campaign_allocations` - Per-campaign budgets with reason codes

## Configuration

Key configuration parameters in `config/planner_config.yaml`:
- `smoothing_alpha: 0.7` - Pacing smoothness
- `risk_aversion: 2.0` - Risk penalty strength
- `default_explore_share: 0.10` - 10% exploration budget
- `max_wow_change_pct: 0.4` - Max 40% week-over-week change

## Deployment

### Local Development
```bash
# Install dependencies
pip install -r requirements.txt

# Run API locally
uvicorn api.planner_api:app --reload

# Access at http://localhost:8000
```

### Docker Deployment
```bash
# Start all services
docker-compose up -d

# Services:
# - planner-api: Port 8000 (API)
# - postgres: Port 5432 (Database)
# - prometheus: Port 9091 (Metrics)
# - grafana: Port 3000 (Dashboards)
```

## Usage Example

### Create a Weekly Plan
```bash
curl -X POST http://localhost:8000/api/v1/plan \
  -H "Content-Type: application/json" \
  -d '{
    "week_start": "2024-04-01",
    "last_week_budget": 150000,
    "dry_run": false
  }'
```

### Response
```json
{
  "run_id": "550e8400-e29b-41d4-a716-446655440000",
  "week_start": "2024-04-01",
  "total_weekly_budget": 155000.0,
  "exploit_budget": 139500.0,
  "explore_budget": 15500.0,
  "expected_total_incremental_revenue": 465000.0,
  "pacing_status": "on_pace",
  "num_campaigns": 25,
  "planner_version": "1.0.0"
}
```

## Monitoring

The system exports Prometheus metrics:
- `planner_run_duration_seconds` - Planning execution time
- `planner_budget_allocated_total` - Total budget allocated
- `planner_campaigns_processed` - Number of campaigns
- `planner_exploit_explore_ratio` - Exploit/explore split

Grafana dashboards available at http://localhost:3000

## Testing

```bash
# Run unit tests
pytest tests/

# Run with coverage
pytest --cov=weekly_planner --cov-report=html tests/

# Run integration tests
pytest tests/integration/
```

## Google Ads Integration

The planner can push budget recommendations to Google Ads via the Google Ads API:

1. Set environment variables for authentication
2. Run weekly plan
3. Call `/api/v1/plan/{run_id}/push` to update campaign budgets

Budget updates respect:
- Campaign daily budget limits
- Shared budget resources
- Campaign-type specific constraints (e.g., Performance Max)

## Reason Codes

Each campaign allocation includes reason codes explaining the decision:
- `HIGH_CONFIDENCE_WINNER` - Strong performance, low risk
- `EXPLORE_UNCERTAIN_UPSIDE` - High uncertainty, potential upside
- `MIN_SUPPORT_BUDGET` - Must-run campaign at minimum
- `CAPPED_BY_RISK` - Risk constraint limited allocation
- `CAPPED_BY_WEEKLY_CHANGE` - WoW change limit applied
- `PACING_REDUCTION` - Pacing constraint reduced budget
- `STRATEGIC_MUST_RUN` - Strategic priority campaign

## Future Enhancements

Potential improvements:
1. Dynamic explore/exploit ratio based on portfolio uncertainty
2. Multi-objective optimization (revenue, profit, market share)
3. Campaign interaction modeling (cannibalization, synergies)
4. Real-time budget reallocation within the week
5. A/B testing framework for planner policies
6. Integration with Performance Planner and bid simulators
7. Automated anomaly detection and alerting
