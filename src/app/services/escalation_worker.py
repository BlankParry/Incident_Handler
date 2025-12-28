"""
Background worker that monitors incidents and escalates them based on delay_minutes.
Stops escalation when incidents are resolved.
"""
import time
import logging
from datetime import datetime
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Incident, IncidentStatus, EscalationPolicy, EscalationLevel
from app.services.rotation_service import RotationService

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global dictionary to track active escalation timers
# Key: incident_id, Value: (created_at, current_level, policy_id)
active_incidents = {}

def run_escalation_monitor():
    """
    Background worker that continuously monitors active incidents and escalates them.
    Runs every 5 seconds to check for incidents that need escalation.
    
    Time Complexity: O(N * L) per iteration where N is active incidents, L is levels
    Space Complexity: O(N) for tracking active incidents
    """
    logger.info("Escalation monitor started")
    
    while True:
        try:
            db = SessionLocal()
            try:
                # Get all active (non-resolved) incidents
                active = db.query(Incident).filter(
                    Incident.status != IncidentStatus.RESOLVED
                ).all()
                
                for incident in active:
                    # Skip if incident is resolved (safety check)
                    if incident.status == IncidentStatus.RESOLVED:
                        if incident.id in active_incidents:
                            del active_incidents[incident.id]
                        continue
                    
                    # Initialize tracking if not present
                    if incident.id not in active_incidents:
                        active_incidents[incident.id] = (
                            incident.created_at,
                            incident.current_level or 1,
                            incident.policy_id
                        )
                    
                    created_at, current_level, policy_id = active_incidents[incident.id]
                    
                    # Get the policy and current level delay
                    policy = db.query(EscalationPolicy).filter(
                        EscalationPolicy.id == policy_id
                    ).first()
                    
                    if not policy:
                        logger.warning(f"Policy {policy_id} not found for incident {incident.id}")
                        continue
                    
                    # Find current escalation level
                    current_esc_level = None
                    for esc_level in policy.levels:
                        if esc_level.level_number == current_level:
                            current_esc_level = esc_level
                            break
                    
                    if not current_esc_level:
                        logger.warning(
                            f"No escalation level {current_level} found for policy {policy_id}"
                        )
                        continue
                    
                    # Calculate time since incident creation or last escalation
                    time_elapsed = datetime.utcnow() - created_at
                    delay_seconds = current_esc_level.delay_minutes * 60
                    
                    # Check if escalation is needed
                    if time_elapsed.total_seconds() >= delay_seconds:
                        # Find next level
                        next_level = current_level + 1
                        
                        next_responder = RotationService.get_responder_for_level(policy, level=next_level, db=db)
                        
                        if next_responder:
                            # Escalate to next level
                            incident.current_level = next_level
                            incident.current_assignee_id = next_responder.id
                            db.commit()
                            
                            # Update tracking
                            active_incidents[incident.id] = (
                                datetime.utcnow(),  # Reset timer for next escalation
                                next_level,
                                policy_id
                            )
                            
                            logger.info(
                                f"ESCALATED: Incident {incident.id} '{incident.title}' "
                                f"escalated to level {next_level}, assigned to {next_responder.name}"
                            )
                            print(f"ESCALATION: Incident {incident.id} -> {next_responder.name} ({next_responder.email})")
                        else:
                            # No more levels, log and stop tracking
                            logger.warning(
                                f"Incident {incident.id} reached max escalation level {current_level}"
                            )
                            if incident.id in active_incidents:
                                del active_incidents[incident.id]
                
                db.close()
            except Exception as e:
                logger.error(f"Error in escalation monitor: {str(e)}", exc_info=True)
                db.rollback()
                db.close()
            
            # Sleep for 5 seconds before next check
            time.sleep(5)
            
        except Exception as e:
            logger.error(f"Critical error in escalation monitor: {str(e)}", exc_info=True)
            time.sleep(5)

def stop_escalation_timer(incident_id: int):
    """
    Stops the escalation timer for a resolved incident.
    
    Time Complexity: O(1)
    Space Complexity: O(1)
    """
    if incident_id in active_incidents:
        del active_incidents[incident_id]
        logger.info(f"Stopped escalation timer for incident {incident_id}")

# Test Cases:
# Input: Incident created with level=1, delay_minutes=1, wait 70 seconds
# Output: Incident escalated to level=2, assigned to secondary responder
#
# Input: stop_escalation_timer(incident_id=1) for resolved incident
# Output: Incident removed from active_incidents tracking
