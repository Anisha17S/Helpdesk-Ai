"""
Seed the database with demo users and tickets so the app doesn't look empty.
Run with:  python seed.py
"""
from database import SessionLocal, engine, Base
import models
from auth import hash_password

Base.metadata.create_all(bind=engine)
db = SessionLocal()

if db.query(models.User).count() == 0:
    print("Seeding users...")
    admin = models.User(name="Ava Admin", email="admin@demo.com",
                         password_hash=hash_password("password123"), role=models.RoleEnum.admin)
    agent1 = models.User(name="Alex Agent", email="agent@demo.com",
                          password_hash=hash_password("password123"), role=models.RoleEnum.agent)
    cust1 = models.User(name="Cara Customer", email="customer@demo.com",
                         password_hash=hash_password("password123"), role=models.RoleEnum.customer)
    db.add_all([admin, agent1, cust1])
    db.commit()
    db.refresh(cust1)
    db.refresh(agent1)

    print("Seeding tickets...")
    t1 = models.Ticket(
        title="Can't log in after password reset",
        description="I reset my password yesterday but now I get 'invalid credentials' every time I try to log in. I've tried resetting it twice more.",
        status=models.StatusEnum.open, priority=models.PriorityEnum.high,
        category="Account", created_by=cust1.id,
    )
    t2 = models.Ticket(
        title="Charged twice for my subscription",
        description="My card was charged twice this month for the Pro plan. Can you refund the duplicate charge?",
        status=models.StatusEnum.in_progress, priority=models.PriorityEnum.urgent,
        category="Billing", created_by=cust1.id, assigned_to=agent1.id,
    )
    t3 = models.Ticket(
        title="Feature request: dark mode",
        description="Would love a dark mode option for the dashboard, staring at the white background at night is rough.",
        status=models.StatusEnum.open, priority=models.PriorityEnum.low,
        category="Feature Request", created_by=cust1.id,
    )
    db.add_all([t1, t2, t3])
    db.commit()
    db.refresh(t2)

    db.add(models.TicketMessage(
        ticket_id=t2.id, sender_id=agent1.id,
        message="Hi Cara, sorry about that! I can see the duplicate charge on our end. Processing your refund now — it should land in 3-5 business days.",
        is_ai_generated=False,
    ))
    db.commit()

    print("Done. Demo logins (password: password123):")
    print("  admin@demo.com    (admin)")
    print("  agent@demo.com    (agent)")
    print("  customer@demo.com (customer)")
else:
    print("Users already exist, skipping seed.")

db.close()
