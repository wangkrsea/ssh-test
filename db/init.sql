-- Weekly Planner Database Schema

-- Portfolio State Table
CREATE TABLE IF NOT EXISTS portfolio_state (
    week_start DATE PRIMARY KEY,
    annual_budget DECIMAL(15, 2) NOT NULL,
    ytd_actual_spend DECIMAL(15, 2) NOT NULL,
    remaining_annual_budget DECIMAL(15, 2) NOT NULL,
    current_fiscal_week INTEGER NOT NULL,
    weeks_remaining INTEGER NOT NULL,
    pacing_target_monthly JSONB,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Campaign Planner State Table
CREATE TABLE IF NOT EXISTS campaign_planner_state (
    week_start DATE NOT NULL,
    campaign_id VARCHAR(255) NOT NULL,
    campaign_type VARCHAR(100) NOT NULL,
    objective VARCHAR(100) NOT NULL,
    last_week_budget DECIMAL(15, 2),
    last_week_spend DECIMAL(15, 2),
    current_budget DECIMAL(15, 2) NOT NULL,
    min_budget DECIMAL(15, 2) NOT NULL,
    max_budget DECIMAL(15, 2) NOT NULL,
    must_run_flag BOOLEAN DEFAULT FALSE,
    campaign_family VARCHAR(100),
    bid_strategy_type VARCHAR(100),
    target_roas DECIMAL(10, 2),
    target_cpa DECIMAL(10, 2),
    max_wow_increase_pct DECIMAL(5, 4) DEFAULT 0.5,
    max_wow_decrease_pct DECIMAL(5, 4) DEFAULT 0.3,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (week_start, campaign_id)
);

-- Campaign Week Predictions Table
CREATE TABLE IF NOT EXISTS campaign_week_predictions (
    week_start DATE NOT NULL,
    campaign_id VARCHAR(255) NOT NULL,
    spend_bucket DECIMAL(15, 2) NOT NULL,
    expected_incremental_revenue DECIMAL(15, 2) NOT NULL,
    p10_incremental_revenue DECIMAL(15, 2) NOT NULL,
    p50_incremental_revenue DECIMAL(15, 2) NOT NULL,
    p90_incremental_revenue DECIMAL(15, 2) NOT NULL,
    marginal_incremental_revenue DECIMAL(15, 4) NOT NULL,
    uncertainty DECIMAL(15, 2) NOT NULL,
    recommended_min_spend DECIMAL(15, 2),
    recommended_max_spend DECIMAL(15, 2),
    model_version VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (week_start, campaign_id, spend_bucket)
);

-- Weekly Budget Plan Table
CREATE TABLE IF NOT EXISTS weekly_budget_plan (
    run_id UUID PRIMARY KEY,
    week_start DATE NOT NULL,
    total_weekly_budget DECIMAL(15, 2) NOT NULL,
    exploit_budget DECIMAL(15, 2) NOT NULL,
    explore_budget DECIMAL(15, 2) NOT NULL,
    expected_total_incremental_revenue DECIMAL(15, 2) NOT NULL,
    downside_summary DECIMAL(15, 2),
    pacing_status VARCHAR(50) NOT NULL,
    planner_version VARCHAR(50) NOT NULL,
    constraint_set_version VARCHAR(50),
    execution_metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Campaign Allocations Table
CREATE TABLE IF NOT EXISTS campaign_allocations (
    run_id UUID NOT NULL REFERENCES weekly_budget_plan(run_id),
    campaign_id VARCHAR(255) NOT NULL,
    planned_budget DECIMAL(15, 2) NOT NULL,
    exploit_budget DECIMAL(15, 2) NOT NULL,
    explore_budget DECIMAL(15, 2) NOT NULL,
    expected_incremental_revenue DECIMAL(15, 2) NOT NULL,
    p10_incremental_revenue DECIMAL(15, 2),
    p90_incremental_revenue DECIMAL(15, 2),
    marginal_return DECIMAL(15, 4),
    reason_codes TEXT[],
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_id, campaign_id)
);

-- Week Context Table
CREATE TABLE IF NOT EXISTS week_context (
    week_start DATE PRIMARY KEY,
    promo_intensity DECIMAL(5, 4) DEFAULT 0,
    seasonality_index DECIMAL(10, 4) DEFAULT 1.0,
    inventory_readiness DECIMAL(5, 4) DEFAULT 1.0,
    is_holiday BOOLEAN DEFAULT FALSE,
    is_launch_week BOOLEAN DEFAULT FALSE,
    product_priority VARCHAR(50) DEFAULT 'normal',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for performance
CREATE INDEX idx_campaign_state_week ON campaign_planner_state(week_start);
CREATE INDEX idx_campaign_state_id ON campaign_planner_state(campaign_id);
CREATE INDEX idx_predictions_week ON campaign_week_predictions(week_start);
CREATE INDEX idx_predictions_campaign ON campaign_week_predictions(campaign_id);
CREATE INDEX idx_budget_plan_week ON weekly_budget_plan(week_start);
CREATE INDEX idx_allocations_run ON campaign_allocations(run_id);
CREATE INDEX idx_allocations_campaign ON campaign_allocations(campaign_id);

-- Insert sample data for development
INSERT INTO portfolio_state (week_start, annual_budget, ytd_actual_spend, remaining_annual_budget, current_fiscal_week, weeks_remaining)
VALUES (CURRENT_DATE, 10000000.00, 3500000.00, 6500000.00, 14, 38)
ON CONFLICT (week_start) DO NOTHING;

INSERT INTO week_context (week_start, promo_intensity, seasonality_index, inventory_readiness)
VALUES (CURRENT_DATE, 0.5, 1.1, 0.95)
ON CONFLICT (week_start) DO NOTHING;
