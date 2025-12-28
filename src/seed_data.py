from app.database import SessionLocal, init_db
from app.models import User, EscalationPolicy, EscalationLevel

def seed():
    init_db()
    db = SessionLocal()
    
    # Check if we already have data to avoid duplicates
    if db.query(User).first():
        print("Database already contains data. To re-seed, delete the database file and run this script again.")
        db.close()
        return

    print("Seeding database with demo data...")
    
    # 1. Create a diverse set of responders
    users = [
        User(name="Alice Primary", email="alice@lenskart.com"),
        User(name="Bob Secondary", email="bob@lenskart.com"),
        User(name="Charlie DevOps", email="charlie@lenskart.com"),
        User(name="Diana Database", email="diana@lenskart.com"),
        User(name="Eve Manager", email="eve@lenskart.com")
    ]
    db.add_all(users)
    db.commit()
    
    # Refresh to ensure we have IDs
    for u in users:
        db.refresh(u)

    # 2. Create multiple policies to populate the dropdown
    policies = [
        EscalationPolicy(name="Core Infrastructure"),
        EscalationPolicy(name="Payment Gateway"),
        EscalationPolicy(name="Frontend Services")
    ]
    db.add_all(policies)
    db.commit()
    
    for p in policies:
        db.refresh(p)

    # 3. Define escalation levels
    # Policy 1: Core Infra (Alice -> Bob -> Eve)
    levels = [
        EscalationLevel(policy_id=policies[0].id, user_id=users[0].id, level_number=1, delay_minutes=15),
        EscalationLevel(policy_id=policies[0].id, user_id=users[1].id, level_number=2, delay_minutes=30),
        EscalationLevel(policy_id=policies[0].id, user_id=users[4].id, level_number=3, delay_minutes=60),
        # Policy 2: Payment Gateway (Charlie -> Eve)
        EscalationLevel(policy_id=policies[1].id, user_id=users[2].id, level_number=1, delay_minutes=5),
        EscalationLevel(policy_id=policies[1].id, user_id=users[4].id, level_number=2, delay_minutes=15),
        # Policy 3: Frontend (Diana -> Alice)
        EscalationLevel(policy_id=policies[2].id, user_id=users[3].id, level_number=1, delay_minutes=20),
        EscalationLevel(policy_id=policies[2].id, user_id=users[0].id, level_number=2, delay_minutes=40)
    ]

    db.add_all(levels)
    db.commit()
    
    print("✅ Database seeded successfully!")
    print(f"   - {len(users)} Users created")
    print(f"   - {len(policies)} Policies created")
    print(f"   - {len(levels)} Escalation Levels defined")
    
    db.close()

if __name__ == "__main__":
    seed()