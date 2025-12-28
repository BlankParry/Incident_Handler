# On-Call Incident Management System

A minimal PagerDuty clone built with FastAPI, SQLAlchemy (SQLite), and Pydantic. This system manages on-call incidents, automatic escalations, and provides real-time monitoring capabilities.

## Features

- **Incident Lifecycle Management**: Create, acknowledge, and resolve incidents directly from the dashboard or API
- **Automatic Escalation**: Background worker escalates incidents based on configurable delays
- **Deduplication**: Prevents duplicate incidents by matching active incidents with the same title
- **Metrics & Analytics**: Calculates MTTA (Mean Time to Acknowledge) and MTTR (Mean Time to Resolve)
- **On-Call Status**: Track who is currently on-call for each escalation policy
- **Real-Time Dashboard**: Single-page web interface for monitoring and managing incidents
- **Structured Logging**: Comprehensive logging for all state transitions and errors

## Architecture Overview

The system follows a clean architecture pattern with clear separation of concerns:

### API Layer (`app/main.py`)
- FastAPI application providing REST endpoints
- Request/response validation using Pydantic schemas
- Error handling and structured logging
- CORS middleware for frontend integration

### Business Logic Layer (`app/services/`)
- **IncidentService**: Handles incident creation, deduplication, and state management
- **RotationService**: Determines on-call responders based on escalation levels
- **EscalationWorker**: Background thread that monitors and escalates incidents

### Data Layer (`app/models.py`, `app/database.py`)
- SQLAlchemy ORM models for database entities
- SQLite database for simplicity (can be swapped for PostgreSQL/MySQL)
- Database session management with proper cleanup

### Frontend (`static/index.html`)
- Single-page dashboard using vanilla JavaScript and Tailwind CSS
- Real-time updates via polling (5-second intervals)
- Interactive timeline view for incident history

## Design Decisions

### Relational Model for Rotations

The system uses a relational database model with three core entities:

1. **EscalationPolicy**: Groups escalation levels for teams/services
2. **EscalationLevel**: Defines a specific step in escalation (level number, delay, assigned user)
3. **User**: Stores responder information

**Rationale**: 
- **Flexibility**: Easy to add/remove users from policies without code changes
- **Scalability**: Supports multiple policies with different escalation rules
- **Data Integrity**: Foreign key constraints ensure referential integrity
- **Query Efficiency**: Indexed lookups for fast on-call determination
- **Audit Trail**: Database maintains history of assignments and escalations

This approach allows the system to support complex rotation schedules (daily, weekly, monthly) by simply updating the database, without requiring code deployments.

### Background Thread for Escalations

The escalation worker runs as a daemon thread that continuously monitors active incidents.

**Rationale**:
- **Non-Blocking**: API endpoints remain responsive while escalations happen in background
- **Simplicity**: No need for external task queues (Celery, RQ) for MVP
- **Real-Time**: Checks every 5 seconds for immediate escalation when delays expire
- **Resource Efficient**: Single thread handles all escalations with minimal overhead
- **Fault Tolerance**: Worker continues running even if individual escalations fail

**Trade-offs**:
- Single process limitation (not suitable for multi-server deployments)
- No persistence of escalation state (restart loses in-flight escalations)
- For production, consider migrating to a distributed task queue

### State Machine Design

Incidents follow a strict state machine: `TRIGGERED → ACKNOWLEDGED → RESOLVED`

**Rationale**:
- **Clear Lifecycle**: Prevents invalid state transitions
- **Metrics Calculation**: Timestamps at each state enable accurate MTTA/MTTR
- **Timer Management**: Resolved incidents stop escalation timers immediately
- **Audit Trail**: Complete history of incident progression

## AI Integration Strategy

This system was architected and optimized using AI/LLM assistance (Claude via Cursor) to design the state machine and escalation logic. The AI helped:

1. **State Machine Design**: Analyzed requirements to design a clean state transition model (Triggered → Acknowledged → Resolved) with proper validation and timer management
2. **Escalation Logic Optimization**: Designed the background worker pattern with efficient polling intervals, proper timer tracking, and graceful error handling
3. **Deduplication Algorithm**: Implemented efficient title-based deduplication using indexed database queries to prevent duplicate incidents
4. **Metrics Calculation**: Optimized MTTA/MTTR calculations to handle edge cases (no acknowledged/resolved incidents) and provide human-readable formatting
5. **Error Handling**: Identified edge cases (empty policies, database locks, missing users) and implemented comprehensive error handling with structured logging
6. **Code Quality**: Ensured all methods include time/space complexity analysis and test cases

The AI acted as a pair programming partner, suggesting architectural patterns, identifying potential bugs, and ensuring the code follows best practices for maintainability and scalability.

## Installation

1. **Install Dependencies**:
```bash
pip install -r requirements.txt
```

2. **Initialize Database**:
```bash
python seed_data.py
```

3. **Start the Server**:
```bash
uvicorn app.main:app --reload
```

4. **Access Dashboard**:
Open `http://localhost:8000` in your browser

## API Endpoints

### Incident Management
- `POST /incidents/trigger` - Create a new incident
- `GET /incidents` - List all incidents
- `GET /incidents/{id}` - Get specific incident
- `PATCH /incidents/{id}/acknowledge` - Acknowledge an incident
- `PATCH /incidents/{id}/resolve` - Resolve an incident (stops escalation timer)

### On-Call Status
- `GET /on-call` - List on-call status for all policies
- `GET /on-call/{policy_id}` - Get on-call status for specific policy

### Analytics
- `GET /analytics/metrics` - Get MTTA and MTTR metrics

### Policies
- `GET /policies` - List all escalation policies

## Database Schema

### Users
- `id`: Primary key
- `name`: Responder name
- `email`: Unique email address

### EscalationPolicies
- `id`: Primary key
- `name`: Policy name

### EscalationLevels
- `id`: Primary key
- `policy_id`: Foreign key to EscalationPolicy
- `user_id`: Foreign key to User
- `level_number`: Escalation level (1, 2, 3, ...)
- `delay_minutes`: Minutes before escalating to next level

### Incidents
- `id`: Primary key
- `title`: Incident title (indexed for deduplication)
- `status`: Enum (TRIGGERED, ACKNOWLEDGED, RESOLVED)
- `created_at`: Creation timestamp
- `acknowledged_at`: Acknowledgment timestamp (nullable)
- `resolved_at`: Resolution timestamp (nullable)
- `policy_id`: Foreign key to EscalationPolicy
- `current_assignee_id`: Foreign key to User (nullable)
- `current_level`: Current escalation level (default: 1)

## Time & Space Complexity

### IncidentService.trigger_incident
- **Time**: O(1) for indexed title lookup + O(L) for policy lookup where L is levels
- **Space**: O(1)

### RotationService.get_responder_for_level
- **Time**: O(L) where L is number of escalation levels
- **Space**: O(1)

### EscalationWorker.run_escalation_monitor
- **Time**: O(N * L) per iteration where N is active incidents, L is levels
- **Space**: O(N) for tracking active incidents

### Metrics Calculation
- **Time**: O(N) where N is total incidents
- **Space**: O(1)

## Test Cases

### Incident Creation
**Input**: `POST /incidents/trigger {"title": "Database Connection Error", "policy_id": 1}`
**Output**: IncidentResponse with status=TRIGGERED, current_level=1

### Deduplication
**Input**: Two triggers with same title while first is active
**Output**: Second trigger returns existing incident (no duplicate created)

### Escalation
**Input**: Incident with delay_minutes=1, wait 70 seconds
**Output**: Incident escalated to level 2, assigned to secondary responder

### Acknowledgment
**Input**: `PATCH /incidents/1/acknowledge`
**Output**: IncidentResponse with status=ACKNOWLEDGED, acknowledged_at set

### Resolution
**Input**: `PATCH /incidents/1/resolve`
**Output**: IncidentResponse with status=RESOLVED, resolved_at set, escalation timer stopped

### Metrics
**Input**: `GET /analytics/metrics` with 3 acknowledged and 2 resolved incidents
**Output**: MTTA and MTTR in seconds and human-readable format

## Error Handling

The system handles several edge cases:

1. **Empty Policy**: Returns 400 error if policy has no users assigned
2. **Database Lock**: Returns 503 error with retry message for SQLite lock conflicts
3. **Missing Incident**: Returns 404 for invalid incident IDs
4. **Invalid State Transitions**: Prevents acknowledging/resolving already resolved incidents
5. **Missing Policy**: Returns 404 for invalid policy IDs

All errors are logged with structured logging for debugging and monitoring.

## Future Enhancements

- **Distributed Task Queue**: Migrate escalation worker to Celery/RQ for multi-server deployments
- **WebSocket Support**: Real-time dashboard updates instead of polling
- **Notification Integration**: Email, SMS, Slack, PagerDuty webhooks
- **Rotation Schedules**: Date-based shift logic for automatic on-call rotation
- **Incident History**: Detailed audit log of all state changes and assignments
- **Multi-tenancy**: Support for multiple organizations/teams
- **Advanced Metrics**: Percentiles, trends, SLA compliance tracking

## License

MIT License - feel free to use and modify as needed.
