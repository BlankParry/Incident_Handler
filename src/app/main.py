"""
FastAPI application for On-Call Incident Management System.
Provides API endpoints for incident lifecycle management, metrics, and on-call status.
"""
import logging
import threading
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError
from .database import SessionLocal, init_db
from . import schemas, models
from .services.incident_service import IncidentService
from .services.rotation_service import RotationService
from .services.escalation_worker import run_escalation_monitor, stop_escalation_timer
import os

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="On-Call Incident Manager",
    description="PagerDuty clone for managing on-call incidents and escalations"
)

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Start the background escalation monitor on application startup
@app.on_event("startup")
def startup_event():
    """Initialize database and start background escalation worker."""
    try:
        init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Database initialization error: {str(e)}")
    
    thread = threading.Thread(target=run_escalation_monitor, daemon=True)
    thread.start()
    logger.info("Escalation Background Worker started")

# Dependency to get DB session with error handling
def get_db():
    """
    Provides database session with automatic cleanup and error handling.
    Handles database lock errors gracefully.
    """
    db = SessionLocal()
    try:
        yield db
    except OperationalError as e:
        logger.error(f"Database operational error: {str(e)}")
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database temporarily unavailable. Please retry."
        )
    except Exception as e:
        logger.error(f"Database error: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal database error")
    finally:
        db.close()

@app.post("/incidents/trigger", response_model=schemas.IncidentResponse)
def trigger_incident(payload: schemas.IncidentCreate, db: Session = Depends(get_db)):
    """
    Receives external signals to create and route incidents.
    Implements deduplication: returns existing active incident if title matches.
    """
    try:
        service = IncidentService(db)
        incident = service.trigger_incident(title=payload.title, policy_id=payload.policy_id)
        logger.info(f"Incident {incident.id} triggered: '{payload.title}'")
        return incident
    except ValueError as e:
        logger.warning(f"Validation error triggering incident: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error triggering incident: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to trigger incident")

@app.patch("/incidents/{incident_id}/acknowledge", response_model=schemas.IncidentResponse)
def acknowledge_incident(incident_id: int, db: Session = Depends(get_db)):
    """
    Updates incident state to 'acknowledged' and records timestamp.
    Time Complexity: O(1) for indexed lookup
    Space Complexity: O(1)
    """
    try:
        incident = db.query(models.Incident).filter(models.Incident.id == incident_id).first()
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")
        
        if incident.status == models.IncidentStatus.RESOLVED:
            raise HTTPException(status_code=400, detail="Cannot acknowledge a resolved incident")
        
        incident.status = models.IncidentStatus.ACKNOWLEDGED
        incident.acknowledged_at = datetime.utcnow()
        db.commit()
        db.refresh(incident)
        
        logger.info(f"Incident {incident_id} acknowledged at {incident.acknowledged_at}")
        return incident
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error acknowledging incident {incident_id}: {str(e)}", exc_info=True)
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to acknowledge incident")

@app.patch("/incidents/{incident_id}/resolve", response_model=schemas.IncidentResponse)
def resolve_incident(incident_id: int, db: Session = Depends(get_db)):
    """
    Updates incident state to 'resolved', records timestamp, and stops escalation timer.
    Time Complexity: O(1) for indexed lookup
    Space Complexity: O(1)
    """
    try:
        incident = db.query(models.Incident).filter(models.Incident.id == incident_id).first()
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")
        
        if incident.status == models.IncidentStatus.RESOLVED:
            raise HTTPException(status_code=400, detail="Incident is already resolved")
        
        incident.status = models.IncidentStatus.RESOLVED
        incident.resolved_at = datetime.utcnow()
        db.commit()
        db.refresh(incident)
        
        # Stop escalation timer for this incident
        stop_escalation_timer(incident_id)
        
        logger.info(f"Incident {incident_id} resolved at {incident.resolved_at}")
        return incident
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resolving incident {incident_id}: {str(e)}", exc_info=True)
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to resolve incident")

@app.get("/incidents", response_model=list[schemas.IncidentResponse])
def list_incidents(db: Session = Depends(get_db)):
    """
    Returns all incidents ordered by creation time (newest first).
    Time Complexity: O(N) where N is total incidents
    Space Complexity: O(N) for returning all incidents
    """
    try:
        incidents = db.query(models.Incident).order_by(models.Incident.created_at.desc()).all()
        return incidents
    except Exception as e:
        logger.error(f"Error listing incidents: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to list incidents")

@app.get("/incidents/{incident_id}", response_model=schemas.IncidentResponse)
def get_incident(incident_id: int, db: Session = Depends(get_db)):
    """Returns a specific incident by ID."""
    try:
        incident = db.query(models.Incident).filter(models.Incident.id == incident_id).first()
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")
        return incident
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching incident {incident_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch incident")

@app.get("/on-call/{policy_id}")
def get_current_on_call(policy_id: int, db: Session = Depends(get_db)):
    """
    Determines who is currently on call for a given policy.
    Returns level 1 responder by default.
    """
    try:
        policy = db.query(models.EscalationPolicy).filter(
            models.EscalationPolicy.id == policy_id
        ).first()
        
        if not policy:
            raise HTTPException(status_code=404, detail="Policy not found")
        
        if not policy.levels:
            raise HTTPException(
                status_code=400,
                detail=f"Policy {policy_id} has no users assigned"
            )
        
        user = RotationService.get_responder_for_level(policy, level=1, db=db)
        
        if not user:
            logger.warning(f"No responder found for policy {policy_id} level 1")
            return {
                "policy": policy.name,
                "policy_id": policy_id,
                "on_call_now": None,
                "message": "No responder assigned"
            }
        
        return {
            "policy": policy.name,
            "policy_id": policy_id,
            "on_call_now": user.name,
            "email": user.email,
            "user_id": user.id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting on-call for policy {policy_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get on-call status")

@app.get("/on-call")
def list_all_on_call(db: Session = Depends(get_db)):
    """
    Returns on-call status for all policies.
    Time Complexity: O(P * L) where P is policies, L is levels per policy
    Space Complexity: O(P) for returning all policies
    """
    try:
        policies = db.query(models.EscalationPolicy).all()
        result = []
        
        for policy in policies:
            user = RotationService.get_responder_for_level(policy, level=1, db=db)
            result.append({
                "policy_id": policy.id,
                "policy_name": policy.name,
                "on_call_now": user.name if user else None,
                "email": user.email if user else None
            })
        
        return result
    except Exception as e:
        logger.error(f"Error listing on-call: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to list on-call status")

@app.get("/analytics/metrics", response_model=schemas.MetricsResponse)
def get_metrics(db: Session = Depends(get_db)):
    """
    Calculates MTTA (Mean Time to Acknowledge) and MTTR (Mean Time to Resolve).
    Only includes incidents that have been acknowledged/resolved.
    
    Time Complexity: O(N) where N is total incidents
    Space Complexity: O(1) for calculations
    """
    try:
        all_incidents = db.query(models.Incident).all()
        
        acknowledged_times = []
        resolved_times = []
        
        for incident in all_incidents:
            if incident.acknowledged_at and incident.created_at:
                delta = (incident.acknowledged_at - incident.created_at).total_seconds()
                acknowledged_times.append(delta)
            
            if incident.resolved_at and incident.created_at:
                delta = (incident.resolved_at - incident.created_at).total_seconds()
                resolved_times.append(delta)
        
        # Calculate MTTA
        mtta_seconds = sum(acknowledged_times) / len(acknowledged_times) if acknowledged_times else None
        mttr_seconds = sum(resolved_times) / len(resolved_times) if resolved_times else None
        
        # Format as human-readable
        def format_duration(seconds):
            if seconds is None:
                return None
            delta = timedelta(seconds=int(seconds))
            days = delta.days
            hours, remainder = divmod(delta.seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            if days > 0:
                return f"{days}d {hours}h {minutes}m"
            elif hours > 0:
                return f"{hours}h {minutes}m {seconds}s"
            elif minutes > 0:
                return f"{minutes}m {seconds}s"
            else:
                return f"{seconds}s"
        
        return {
            "mtta_seconds": mtta_seconds,
            "mttr_seconds": mttr_seconds,
            "mtta_formatted": format_duration(mtta_seconds),
            "mttr_formatted": format_duration(mttr_seconds),
            "total_acknowledged": len(acknowledged_times),
            "total_resolved": len(resolved_times)
        }
    except Exception as e:
        logger.error(f"Error calculating metrics: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to calculate metrics")

@app.get("/policies")
def list_policies(db: Session = Depends(get_db)):
    """Returns all escalation policies."""
    try:
        policies = db.query(models.EscalationPolicy).all()
        return [
            {
                "id": p.id,
                "name": p.name,
                "levels_count": len(p.levels)
            }
            for p in policies
        ]
    except Exception as e:
        logger.error(f"Error listing policies: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to list policies")

# Serve static files (frontend dashboard)
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    
    @app.get("/")
    def serve_dashboard():
        """Serve the main dashboard page."""
        index_path = os.path.join(static_dir, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        return {"message": "Dashboard not found"}

# Test Cases:
# Input: POST /incidents/trigger {"title": "DB Error", "policy_id": 1}
# Output: IncidentResponse with status=TRIGGERED
#
# Input: PATCH /incidents/1/acknowledge
# Output: IncidentResponse with status=ACKNOWLEDGED, acknowledged_at set
#
# Input: PATCH /incidents/1/resolve
# Output: IncidentResponse with status=RESOLVED, resolved_at set, timer stopped
#
# Input: GET /analytics/metrics
# Output: MetricsResponse with MTTA and MTTR calculations
