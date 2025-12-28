from typing import Optional
from sqlalchemy.orm import Session
from app.models import EscalationPolicy, User, EscalationLevel

class RotationService:
    """Calculates who should be notified based on the current escalation level."""

    @staticmethod
    def get_responder_for_level(policy: EscalationPolicy, level: int = 1, db: Session = None) -> Optional[User]:
        """
        Retrieves the user assigned to a specific escalation level in a policy.
        In a full system, this would include date-based shift logic.
        
        Time Complexity: O(L) where L is the number of escalation levels in a policy.
        Space Complexity: O(1) as it returns a reference to an existing object.
        """
        if not policy or not policy.levels:
            return None
            
        for esc_level in policy.levels:
            if esc_level.level_number == level:
                # Use relationship if available, otherwise query
                if hasattr(esc_level, 'user') and esc_level.user:
                    return esc_level.user
                elif db:
                    return db.query(User).filter(User.id == esc_level.user_id).first()
        return None

# Time Complexity: O(L) where L is the number of escalation levels in a policy.
# Space Complexity: O(1) as it returns a reference to an existing object.

# Test Case:
# Input: EscalationPolicy(id=1, levels=[Level(1, User(A)), Level(2, User(B))]), target_level=1
# Output: User(A)