import logging
from sqlalchemy.orm import Session
from app.models import Incident, IncidentStatus, EscalationPolicy
from app.services.rotation_service import RotationService

logger = logging.getLogger(__name__)

class IncidentService:
    """Manages the creation, notification, and state changes of incidents."""

    def __init__(self, db: Session):
        self.db = db

    def trigger_incident(self, title: str, policy_id: int) -> Incident:
        """
        Creates a new incident and assigns it to the primary on-call user.
        Implements deduplication: if an active incident with the same title exists,
        returns the existing incident instead of creating a duplicate.
        
        Time Complexity: O(1) for indexed title lookup + O(L) for policy lookup
        Space Complexity: O(1) for creating/returning a single incident record
        """
        # Check for deduplication: find active (non-resolved) incident with same title
        existing_incident = self.db.query(Incident).filter(
            Incident.title == title,
            Incident.status != IncidentStatus.RESOLVED
        ).first()
        
        if existing_incident:
            logger.info(
                f"DEDUPLICATED: Signal for '{title}' appended to existing incident {existing_incident.id}"
            )
            return existing_incident
        
        # Validate policy exists
        policy = self.db.query(EscalationPolicy).filter(EscalationPolicy.id == policy_id).first()
        if not policy:
            raise ValueError(f"Escalation policy {policy_id} not found")
        
        # Check if policy has users assigned
        if not policy.levels:
            raise ValueError(f"Escalation policy {policy_id} has no users assigned")
        
        # Get primary on-call responder
        primary_on_call = RotationService.get_responder_for_level(policy, level=1, db=self.db)
        
        if not primary_on_call:
            logger.warning(f"No primary responder found for policy {policy_id}")
        
        incident = Incident(
            title=title,
            policy_id=policy_id,
            current_assignee_id=primary_on_call.id if primary_on_call else None,
            current_level=1
        )
        
        self.db.add(incident)
        self.db.commit()
        self.db.refresh(incident)
        
        # Log/Mock notification [cite: 156]
        if primary_on_call:
            logger.info(f"ALERT: Incident {incident.id} '{title}' sent to {primary_on_call.name} ({primary_on_call.email})")
            print(f"ALERT: Sent to {primary_on_call.name} ({primary_on_call.email})")
        else:
            logger.warning(f"Incident {incident.id} created but no responder assigned")
            
        return incident

# Time Complexity: O(L + D) where L is levels in policy and D is database commit time.
# Space Complexity: O(1) for creating a single incident record.

# Test Case:
# Input: trigger_incident("Database Connection Error", 1)
# Output: Incident object with status=TRIGGERED and assigned_to=PrimaryUser.    