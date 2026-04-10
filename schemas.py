from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from enum import Enum


class CardStatus(str, Enum):
    todo = "todo"
    in_progress = "in_progress"
    done = "done"


class LoginRequest(BaseModel):
    username: str
    password: str


# Регистрация использует те же поля
RegisterRequest = LoginRequest


class TokenResponse(BaseModel):
    token: str


class RegisterResponse(BaseModel):
    message: str


class CardCreate(BaseModel):
    title: str
    description: str = ""
    status: CardStatus = CardStatus.todo


class CardUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[CardStatus] = None


class CardResponse(BaseModel):
    id: int
    title: str
    description: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
