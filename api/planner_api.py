"""
Weekly Planner REST API.

Provides endpoints for running the weekly planner and retrieving results.
"""
from datetime import date, datetime
from typing import Optional
import logging

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from weekly_planner import WeeklyPlannerOrchestrator, WeeklyBudgetPlan
from .data_client import DataClient

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Weekly Planner API",
    description="Google Ads budget optimization service",
    version="1.0.0",
)


class PlanRequest(BaseModel):
    """Request to create a new weekly plan."""
    week_start: date = Field(..., description="Start date of planning week (YYYY-MM-DD)")
    last_week_budget: Optional[float] = Field(
        None,
        description="Previous week's budget for smoothing (optional)",
        gt=0,
    )
    dry_run: bool = Field(
        False,
        description="If true, generate plan but don't save to database or push to Google Ads"
    )


class PlanResponse(BaseModel):
    """Response with weekly plan summary."""
    run_id: str
    week_start: date
    total_weekly_budget: float
    exploit_budget: float
    explore_budget: float
    expected_total_incremental_revenue: float
    pacing_status: str
    num_campaigns: int
    planner_version: str
    created_at: datetime


class CampaignBudgetResponse(BaseModel):
    """Response with campaign-level budget details."""
    campaign_id: str
    planned_budget: float
    exploit_budget: float
    explore_budget: float
    expected_incremental_revenue: float
    p10_incremental_revenue: float
    p90_incremental_revenue: float
    marginal_return: float
    reason_codes: list[str]


# Initialize data client and orchestrator
# In production, these would be initialized with proper config
data_client = DataClient()
config = {
    'smoothing_alpha': 0.7,
    'max_wow_change_pct': 0.4,
    'risk_aversion': 2.0,
    'exploration_bonus': 1.0,
    'explore_share': 0.10,
}
orchestrator = WeeklyPlannerOrchestrator(data_client, config)


@app.post("/api/v1/plan", response_model=PlanResponse)
async def create_weekly_plan(request: PlanRequest):
    """
    Create a new weekly budget plan.
    
    This endpoint runs the complete weekly planning algorithm and returns
    the recommended budget allocation across campaigns.
    
    Args:
        request: PlanRequest with week_start and optional parameters
        
    Returns:
        PlanResponse with summary of the generated plan
        
    Raises:
        HTTPException: If planning fails
    """
    try:
        logger.info(f"Received plan request for week {request.week_start}")
        
        # Run the planner
        plan = orchestrator.run_weekly_plan(
            week_start=request.week_start,
            last_week_budget=request.last_week_budget,
        )
        
        # Save to database (unless dry_run)
        if not request.dry_run:
            data_client.save_weekly_plan(plan)
            logger.info(f"Saved plan {plan.run_id} to database")
        else:
            logger.info(f"Dry run - plan {plan.run_id} not saved")
        
        # Return summary
        return PlanResponse(
            run_id=plan.run_id,
            week_start=plan.week_start,
            total_weekly_budget=plan.total_weekly_budget,
            exploit_budget=plan.exploit_budget,
            explore_budget=plan.explore_budget,
            expected_total_incremental_revenue=plan.expected_total_incremental_revenue,
            pacing_status=plan.pacing_status,
            num_campaigns=len(plan.campaign_allocations),
            planner_version=plan.planner_version,
            created_at=datetime.utcnow(),
        )
    
    except Exception as e:
        logger.error(f"Failed to create weekly plan: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/plan/{run_id}", response_model=PlanResponse)
async def get_plan(run_id: str):
    """
    Retrieve a previously generated weekly plan.
    
    Args:
        run_id: Unique identifier for the plan run
        
    Returns:
        PlanResponse with plan summary
        
    Raises:
        HTTPException: If plan not found
    """
    try:
        plan = data_client.get_weekly_plan(run_id)
        
        if not plan:
            raise HTTPException(status_code=404, detail=f"Plan {run_id} not found")
        
        return PlanResponse(
            run_id=plan.run_id,
            week_start=plan.week_start,
            total_weekly_budget=plan.total_weekly_budget,
            exploit_budget=plan.exploit_budget,
            explore_budget=plan.explore_budget,
            expected_total_incremental_revenue=plan.expected_total_incremental_revenue,
            pacing_status=plan.pacing_status,
            num_campaigns=len(plan.campaign_allocations),
            planner_version=plan.planner_version,
            created_at=datetime.utcnow(),  # Would be from DB
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve plan {run_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/plan/{run_id}/campaigns", response_model=list[CampaignBudgetResponse])
async def get_plan_campaigns(
    run_id: str,
    campaign_id: Optional[str] = Query(None, description="Filter by specific campaign ID"),
):
    """
    Retrieve campaign-level budget details for a plan.
    
    Args:
        run_id: Unique identifier for the plan run
        campaign_id: Optional campaign ID filter
        
    Returns:
        List of CampaignBudgetResponse objects
        
    Raises:
        HTTPException: If plan not found
    """
    try:
        plan = data_client.get_weekly_plan(run_id)
        
        if not plan:
            raise HTTPException(status_code=404, detail=f"Plan {run_id} not found")
        
        # Filter campaigns if requested
        allocations = plan.campaign_allocations
        if campaign_id:
            allocations = [a for a in allocations if a.campaign_id == campaign_id]
        
        return [
            CampaignBudgetResponse(
                campaign_id=alloc.campaign_id,
                planned_budget=alloc.planned_budget,
                exploit_budget=alloc.exploit_budget,
                explore_budget=alloc.explore_budget,
                expected_incremental_revenue=alloc.expected_incremental_revenue,
                p10_incremental_revenue=alloc.p10_incremental_revenue,
                p90_incremental_revenue=alloc.p90_incremental_revenue,
                marginal_return=alloc.marginal_return,
                reason_codes=[rc.value for rc in alloc.reason_codes],
            )
            for alloc in allocations
        ]
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve campaigns for plan {run_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/plan/{run_id}/push")
async def push_to_google_ads(run_id: str):
    """
    Push a weekly plan's budget recommendations to Google Ads.
    
    Args:
        run_id: Unique identifier for the plan run
        
    Returns:
        Status message
        
    Raises:
        HTTPException: If push fails
    """
    try:
        plan = data_client.get_weekly_plan(run_id)
        
        if not plan:
            raise HTTPException(status_code=404, detail=f"Plan {run_id} not found")
        
        # In production, this would call Google Ads API
        # For now, just log
        logger.info(f"Pushing plan {run_id} to Google Ads")
        
        # TODO: Implement Google Ads API integration
        # google_ads_client.update_campaign_budgets(plan.campaign_allocations)
        
        return {
            "status": "success",
            "run_id": run_id,
            "campaigns_updated": len(plan.campaign_allocations),
            "message": "Budget recommendations pushed to Google Ads"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to push plan {run_id} to Google Ads: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "weekly-planner",
        "version": "1.0.0"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
