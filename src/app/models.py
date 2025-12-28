from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import datetime
import enum

Base = declarative_base()

class IncidentStatus(enum.Enum):
    """Tracks the state of an incident from creation to resolution."""
    TRIGGERED = "triggered"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"

class User(Base):
    """Stores responder details for on-call rotations."""
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    email = Column(String, unique=True, index=True)

class EscalationLevel(Base):
    """Defines a specific step in an escalation policy."""
    __tablename__ = "escalation_levels"
    id = Column(Integer, primary_key=True)
    policy_id = Column(Integer, ForeignKey("escalation_policies.id"))
    user_id = Column(Integer, ForeignKey("users.id"))
    level_number = Column(Integer)  # 1 for primary, 2 for secondary, etc.
    delay_minutes = Column(Integer, default=15) # Delay before next escalation [cite: 155]
    user = relationship("User")  # Relationship to access user directly

class EscalationPolicy(Base):
    """Groups escalation levels for a team or service."""
    __tablename__ = "escalation_policies"
    id = Column(Integer, primary_key=True)
    name = Column(String)
    levels = relationship("EscalationLevel", order_by="EscalationLevel.level_number")

class Incident(Base):
    """Represents a service disruption and its current state."""
    __tablename__ = "incidents"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)  # Indexed for deduplication lookups
    status = Column(Enum(IncidentStatus), default=IncidentStatus.TRIGGERED)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    acknowledged_at = Column(DateTime, nullable=True)  # Timestamp when acknowledged
    resolved_at = Column(DateTime, nullable=True)  # Timestamp when resolved
    policy_id = Column(Integer, ForeignKey("escalation_policies.id"))
    current_assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    current_level = Column(Integer, default=1)  # Current escalation level

# Time Complexity: O(1) for table definitions.
# Space Complexity: O(N) where N is the total number of records stored across all tables.