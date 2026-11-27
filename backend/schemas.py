from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr

from models import RoleEnum, StatusEnum, PriorityEnum


# ---------- Auth ----------
class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: RoleEnum = RoleEnum.customer


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: RoleEnum

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Tickets ----------
class TicketCreate(BaseModel):
    title: str
    description: str


class TicketUpdate(BaseModel):
    status: Optional[StatusEnum] = None
    priority: Optional[PriorityEnum] = None
    category: Optional[str] = None
    assigned_to: Optional[int] = None


class MessageCreate(BaseModel):
    message: str


class MessageOut(BaseModel):
    id: int
    ticket_id: int
    sender_id: Optional[int]
    sender_name: Optional[str] = None
    message: str
    is_ai_generated: bool
    created_at: datetime

    class Config:
        from_attributes = True


class TicketOut(BaseModel):
    id: int
    title: str
    description: str
    status: StatusEnum
    priority: PriorityEnum
    category: str
    escalated: bool
    bot_attempts: int
    created_by: int
    creator_name: Optional[str] = None
    assigned_to: Optional[int]
    assignee_name: Optional[str] = None
    escalated: bool
    bot_attempts: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TicketDetailOut(TicketOut):
    messages: List[MessageOut] = []


# ---------- AI ----------
class AIDraftOut(BaseModel):
    draft: str


class AISummaryOut(BaseModel):
    summary: str


class AICategorizeOut(BaseModel):
    category: str
    priority: PriorityEnum
    reasoning: str
