from datetime import timedelta
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

import models
import schemas
import ai
from database import engine, get_db, Base
from auth import (
    hash_password, verify_password, create_access_token,
    get_current_user, require_role, ACCESS_TOKEN_EXPIRE_MINUTES,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI Helpdesk API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------- helpers --
def ticket_to_out(t: models.Ticket) -> schemas.TicketOut:
    return schemas.TicketOut(
        id=t.id, title=t.title, description=t.description, status=t.status,
        priority=t.priority, category=t.category, created_by=t.created_by,
        creator_name=t.creator.name if t.creator else None,
        assigned_to=t.assigned_to,
        assignee_name=t.assignee.name if t.assignee else None,
        escalated=t.escalated, bot_attempts=t.bot_attempts,
        created_at=t.created_at, updated_at=t.updated_at,
    )


def _thread_for_ai(ticket: models.Ticket) -> list[dict]:
    thread = []
    for m in ticket.messages:
        if m.is_ai_generated:
            sender = "ai"
        elif m.sender and m.sender.role == models.RoleEnum.customer:
            sender = "customer"
        else:
            sender = "agent"
        thread.append({"sender": sender, "message": m.message})
    return thread


def _run_bot_reply(ticket: models.Ticket, db: Session):
    """
    Has the AI chatbot attempt to resolve the ticket, posts its reply as a
    message, and updates the ticket's status/escalated flag based on what
    the bot decided. Safe to call even if the AI call fails — the ticket
    just doesn't get a bot reply that round.
    """
    try:
        ticket.bot_attempts += 1
        result = ai.bot_reply(
            ticket.title, ticket.description, _thread_for_ai(ticket), ticket.bot_attempts
        )
    except Exception as e:
        print(f"[AI bot_reply] skipped: {e}")
        return

    bot_msg = models.TicketMessage(
        ticket_id=ticket.id,
        sender_id=None,
        message=result["message"],
        is_ai_generated=True,
    )
    db.add(bot_msg)

    if result.get("resolved"):
        ticket.status = models.StatusEnum.resolved
    elif result.get("escalate"):
        ticket.escalated = True
        ticket.status = models.StatusEnum.open  # now waiting on a human, not closed

    db.commit()


def message_to_out(m: models.TicketMessage) -> schemas.MessageOut:
    return schemas.MessageOut(
        id=m.id, ticket_id=m.ticket_id, sender_id=m.sender_id,
        sender_name=m.sender.name if m.sender else ("AI Assistant" if m.is_ai_generated else None),
        message=m.message, is_ai_generated=m.is_ai_generated, created_at=m.created_at,
    )


# ------------------------------------------------------------------ auth --
@app.post("/api/auth/signup", response_model=schemas.Token)
def signup(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    existing = db.query(models.User).filter(models.User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = models.User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(
        {"sub": str(user.id)}, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    return schemas.Token(access_token=token, user=schemas.UserOut.model_validate(user))


@app.post("/api/auth/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # form_data.username holds the email (OAuth2 password flow convention)
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    token = create_access_token(
        {"sub": str(user.id)}, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    return schemas.Token(access_token=token, user=schemas.UserOut.model_validate(user))


@app.get("/api/auth/me", response_model=schemas.UserOut)
def me(current_user: models.User = Depends(get_current_user)):
    return current_user


@app.get("/api/agents", response_model=List[schemas.UserOut])
def list_agents(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """List agents/admins, so tickets can be assigned to them."""
    return db.query(models.User).filter(models.User.role.in_(["agent", "admin"])).all()


# --------------------------------------------------------------- tickets --
@app.post("/api/tickets", response_model=schemas.TicketOut)
def create_ticket(
    payload: schemas.TicketCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ticket = models.Ticket(
        title=payload.title,
        description=payload.description,
        created_by=current_user.id,
        category="General",
        priority=models.PriorityEnum.medium,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    # Best-effort AI categorization — ticket still gets created if AI call fails
    try:
        result = ai.categorize_ticket(ticket.title, ticket.description)
        ticket.category = result.get("category", "General")
        ticket.priority = models.PriorityEnum(result.get("priority", "medium"))
        db.commit()
        db.refresh(ticket)
    except Exception as e:
        print(f"[AI categorize] skipped: {e}")

    # The chatbot gets first crack at resolving it before any human sees it
    _run_bot_reply(ticket, db)
    db.refresh(ticket)

    return ticket_to_out(ticket)


@app.get("/api/tickets", response_model=List[schemas.TicketOut])
def list_tickets(
    status_filter: Optional[str] = None,
    priority_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    query = db.query(models.Ticket)

    # Customers only see their own tickets; agents/admins see everything
    if current_user.role == models.RoleEnum.customer:
        query = query.filter(models.Ticket.created_by == current_user.id)

    if status_filter:
        query = query.filter(models.Ticket.status == status_filter)
    if priority_filter:
        query = query.filter(models.Ticket.priority == priority_filter)

    tickets = query.order_by(models.Ticket.created_at.desc()).all()
    return [ticket_to_out(t) for t in tickets]


def _get_ticket_or_404(ticket_id: int, db: Session) -> models.Ticket:
    t = db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return t


def _check_ticket_access(ticket: models.Ticket, user: models.User):
    if user.role == models.RoleEnum.customer and ticket.created_by != user.id:
        raise HTTPException(status_code=403, detail="Not your ticket")


@app.get("/api/tickets/{ticket_id}", response_model=schemas.TicketDetailOut)
def get_ticket(
    ticket_id: int, db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ticket = _get_ticket_or_404(ticket_id, db)
    _check_ticket_access(ticket, current_user)

    out = ticket_to_out(ticket).model_dump()
    out["messages"] = [message_to_out(m) for m in ticket.messages]
    return out


@app.patch("/api/tickets/{ticket_id}", response_model=schemas.TicketOut)
def update_ticket(
    ticket_id: int, payload: schemas.TicketUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("agent", "admin")),
):
    ticket = _get_ticket_or_404(ticket_id, db)

    if payload.status is not None:
        ticket.status = payload.status
    if payload.priority is not None:
        ticket.priority = payload.priority
    if payload.category is not None:
        ticket.category = payload.category
    if payload.assigned_to is not None:
        ticket.assigned_to = payload.assigned_to

    db.commit()
    db.refresh(ticket)
    return ticket_to_out(ticket)


@app.post("/api/tickets/{ticket_id}/messages", response_model=schemas.MessageOut)
def add_message(
    ticket_id: int, payload: schemas.MessageCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ticket = _get_ticket_or_404(ticket_id, db)
    _check_ticket_access(ticket, current_user)

    msg = models.TicketMessage(
        ticket_id=ticket.id,
        sender_id=current_user.id,
        message=payload.message,
        is_ai_generated=False,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    # If the customer is the one replying and this ticket hasn't been
    # escalated to a human yet, let the bot take another turn automatically.
    if (
        current_user.role == models.RoleEnum.customer
        and not ticket.escalated
        and ticket.status != models.StatusEnum.resolved
    ):
        db.refresh(ticket)
        _run_bot_reply(ticket, db)

    return message_to_out(msg)


@app.post("/api/tickets/{ticket_id}/escalate", response_model=schemas.TicketOut)
def escalate_ticket(
    ticket_id: int, db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Customer-triggered 'talk to a human' — bypasses the bot immediately."""
    ticket = _get_ticket_or_404(ticket_id, db)
    _check_ticket_access(ticket, current_user)

    if not ticket.escalated:
        ticket.escalated = True
        db.add(models.TicketMessage(
            ticket_id=ticket.id,
            sender_id=None,
            message="This ticket has been escalated to a human agent. Someone will be with you shortly.",
            is_ai_generated=True,
        ))
        db.commit()
        db.refresh(ticket)

    return ticket_to_out(ticket)


# --------------------------------------------------------------------- AI --
@app.post("/api/tickets/{ticket_id}/ai/categorize", response_model=schemas.AICategorizeOut)
def ai_categorize(
    ticket_id: int, db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("agent", "admin")),
):
    ticket = _get_ticket_or_404(ticket_id, db)
    try:
        result = ai.categorize_ticket(ticket.title, ticket.description)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AI categorization failed: {e}")

    ticket.category = result.get("category", ticket.category)
    ticket.priority = models.PriorityEnum(result.get("priority", ticket.priority.value))
    db.commit()

    return schemas.AICategorizeOut(**result)


@app.post("/api/tickets/{ticket_id}/ai/summarize", response_model=schemas.AISummaryOut)
def ai_summarize(
    ticket_id: int, db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("agent", "admin")),
):
    ticket = _get_ticket_or_404(ticket_id, db)
    try:
        summary = ai.summarize_thread(ticket.title, ticket.description, _thread_for_ai(ticket))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AI summarization failed: {e}")
    return schemas.AISummaryOut(summary=summary)


@app.post("/api/tickets/{ticket_id}/ai/draft-reply", response_model=schemas.AIDraftOut)
def ai_draft_reply(
    ticket_id: int, db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("agent", "admin")),
):
    ticket = _get_ticket_or_404(ticket_id, db)
    try:
        draft = ai.draft_reply(ticket.title, ticket.description, _thread_for_ai(ticket))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AI draft reply failed: {e}")
    return schemas.AIDraftOut(draft=draft)


@app.post("/api/tickets/{ticket_id}/ai/send-draft", response_model=schemas.MessageOut)
def ai_send_draft(
    ticket_id: int, payload: schemas.MessageCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("agent", "admin")),
):
    """Agent reviewed/edited the AI draft and wants to send it as their reply."""
    ticket = _get_ticket_or_404(ticket_id, db)
    msg = models.TicketMessage(
        ticket_id=ticket.id,
        sender_id=current_user.id,
        message=payload.message,
        is_ai_generated=False,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return message_to_out(msg)


@app.get("/")
def root():
    return {"status": "ok", "message": "AI Helpdesk API is running"}
