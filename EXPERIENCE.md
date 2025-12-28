# Experience Building the On-Call Incident Management System

## Overview

Building this incident management system was an interesting exercise in balancing simplicity with functionality. I used AI-assisted coding (Claude via Cursor) throughout the process, which significantly accelerated development and helped me think through architectural decisions.

## The Approach

I started by breaking down the problem into core components: on-call management, incident handling, and escalation logic. The challenge was designing something that felt complete but wasn't over-engineered for a prototype.

## Design Decisions & Why

### Why SQLite + SQLAlchemy?

I chose SQLite because it's zero-configuration and perfect for a prototype. No need to set up PostgreSQL or MySQL - just create the database file and go. SQLAlchemy gave me the flexibility to swap databases later if needed, plus it handles all the ORM complexity cleanly.

The relational model felt natural. I could have gone with a simpler flat structure, but having separate tables for policies and levels made it easy to:
- Add new escalation levels without code changes
- Support multiple policies for different teams
- Query "who's on call" efficiently

### The Background Worker Pattern

The escalation worker was probably the most interesting design decision. I needed something that would automatically escalate incidents after a delay, but I didn't want to overcomplicate it with Celery or Redis for a prototype.

I went with a simple daemon thread that polls every 5 seconds. It's not perfect - if the server restarts, in-flight escalations lose their timer state - but it's good enough for a demo. The worker tracks active incidents in memory, which keeps it fast and simple.

What I found interesting: The worker needed to handle edge cases like "what if an incident is resolved while it's being escalated?" That's why I added the `stop_escalation_timer()` function and check for resolved status in the worker loop.

### State Machine Design

The incident lifecycle is straightforward, but getting the timestamps right for metrics was trickier than I expected. I added `acknowledged_at` and `resolved_at` fields to calculate MTTA/MTTR accurately.

The state machine prevents invalid transitions (like acknowledging a resolved incident), which I implemented at the API layer. It's simple validation but prevents weird edge cases.

### Deduplication Logic

The deduplication feature was a nice-to-have that turned out to be pretty useful. I check for active incidents with the same title before creating a new one. It's a simple indexed lookup, so it's fast, and it prevents duplicate alerts for the same issue.

I added this after thinking about real-world scenarios - what if a monitoring system sends the same alert multiple times? Better to deduplicate than create noise.

### Frontend Choices

For the frontend, I went with vanilla JavaScript and Tailwind CSS. No React, no build step, just a single HTML file. It's not the most scalable approach, but for a prototype, it's perfect - everything is in one place, easy to modify, and fast to load.

The auto-refresh every 5 seconds keeps the dashboard feeling "live" without needing WebSockets. It's polling, which isn't ideal for scale, but it works great for a demo.

## Working with AI Tools

Using AI assistance (Claude via Cursor) was a game-changer. Here's what was interesting:

**Architecture Exploration**: The AI helped me think through different approaches. When I was unsure about the escalation worker pattern, it suggested the background thread approach and explained the trade-offs.

**Edge Case Discovery**: The AI was really good at spotting potential issues I might have missed. For example, it pointed out that I needed to handle database locks, empty policies, and what happens when a policy has no users assigned.

**Code Quality**: Having the AI suggest complexity analysis (time/space) for each function was helpful. It kept me thinking about performance even in a prototype.

**Rapid Iteration**: I could describe what I wanted ("add deduplication to incident creation") and the AI would implement it with proper error handling and logging. This let me focus on the bigger picture.

**Learning**: The AI explained why certain patterns were better than others, which helped me understand the trade-offs. For instance, it explained why a relational model was better than a document store for this use case.

## Challenges & Interesting Moments

**Database Migrations**: When I added new columns (`acknowledged_at`, `resolved_at`, `current_level`) to the Incident model, existing databases broke. I had to create a migration script. This was a good reminder that schema changes need careful handling, even in prototypes.

**Timer Management**: Getting the escalation timers right was tricky. The worker needs to track when each incident was created or last escalated, and reset the timer after each escalation. I ended up using a simple dictionary in memory, which works but isn't persistent.

**Frontend State Management**: Keeping the dashboard in sync with the backend without WebSockets meant polling. I had to be careful not to overwhelm the server, so I settled on 5-second intervals as a balance between responsiveness and load.

**Error Handling**: The AI helped me think through failure cases systematically. What if the database is locked? What if a policy has no users? What if someone tries to acknowledge an already-resolved incident? Having structured error responses made debugging much easier.

## What I'd Do Differently

Given more time, I'd:
- Add WebSocket support for real-time updates instead of polling
- Use a proper task queue (Celery/RQ) for escalations instead of a background thread
- Add date-based rotation logic (who's on call on weekends vs weekdays)
- Implement proper notification channels (email, SMS, Slack)
- Add more comprehensive tests (unit tests, integration tests)

But for a prototype, I'm happy with the balance between functionality and simplicity.

## Takeaways

The most valuable lesson was that good architecture doesn't have to be complex. The separation between API layer, business logic, and data layer made the code easy to understand and modify. Even with AI assistance, having a clear structure made everything flow better.

Using AI tools felt like pair programming with someone who never gets tired and has instant access to best practices. It accelerated development significantly while helping me learn better patterns.

The system works well for what it is - a functional prototype that demonstrates core incident management concepts without unnecessary complexity.
