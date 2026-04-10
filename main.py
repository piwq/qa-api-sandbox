from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import Optional

import models
import schemas
import auth
from database import engine, get_db
from models import Base

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="QA Kanban API",
    description="Учебное приложение для дня 4 QA Intensive. Карточки создаются через Postman — не через UI.",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory="static"), name="static")


# ── Seed ──────────────────────────────────────────────────────────────────────

@app.on_event("startup")
def seed_default_user():
    """Создаём тестового пользователя qa_student при первом запуске."""
    db = next(get_db())
    exists = db.query(models.User).filter(models.User.username == "qa_student").first()
    if not exists:
        db.add(models.User(
            username="qa_student",
            hashed_password=auth.hash_password("test1234"),
        ))
        db.commit()


# ── Auth ──────────────────────────────────────────────────────────────────────

@app.post("/auth/register", response_model=schemas.RegisterResponse, status_code=201, tags=["auth"])
def register(body: schemas.LoginRequest, db: Session = Depends(get_db)):
    """Зарегистрировать нового пользователя."""
    if db.query(models.User).filter(models.User.username == body.username).first():
        raise HTTPException(status_code=409, detail="Username already taken")
    user = models.User(
        username=body.username,
        hashed_password=auth.hash_password(body.password),
    )
    db.add(user)
    db.commit()
    return {"message": "Account created successfully"}


@app.post("/auth/login", response_model=schemas.TokenResponse, tags=["auth"])
def login(body: schemas.LoginRequest, db: Session = Depends(get_db)):
    """Войти и получить JWT-токен."""
    user = db.query(models.User).filter(models.User.username == body.username).first()
    if not user or not auth.verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {"token": auth.create_access_token(user.id, user.username)}


# ── Cards ─────────────────────────────────────────────────────────────────────

@app.get("/cards", response_model=list[schemas.CardResponse], tags=["cards"])
def list_cards(
    db: Session = Depends(get_db),
    user_id: int = Depends(auth.get_current_user_id),
    status: Optional[schemas.CardStatus] = Query(None, description="Фильтр по статусу: todo, in_progress, done"),
    search: Optional[str] = Query(None, description="Поиск по title и description"),
    sort: Optional[str] = Query("id", description="Поле сортировки: id, title, status, created_at"),
    order: Optional[str] = Query("asc", description="Направление сортировки: asc, desc"),
    limit: Optional[int] = Query(None, ge=1, le=100, description="Количество карточек (1–100)"),
    offset: Optional[int] = Query(0, ge=0, description="Смещение для пагинации"),
):
    """Список карточек текущего пользователя с фильтрацией, поиском, сортировкой и пагинацией."""
    allowed_sort_fields = {"id", "title", "status", "created_at"}
    if sort not in allowed_sort_fields:
        raise HTTPException(status_code=422, detail=f"sort must be one of: {', '.join(allowed_sort_fields)}")
    if order not in {"asc", "desc"}:
        raise HTTPException(status_code=422, detail="order must be 'asc' or 'desc'")

    q = db.query(models.Card).filter(models.Card.user_id == user_id)

    if status:
        q = q.filter(models.Card.status == status.value)

    if search:
        like = f"%{search}%"
        q = q.filter(
            models.Card.title.ilike(like) | models.Card.description.ilike(like)
        )

    sort_column = getattr(models.Card, sort)
    q = q.order_by(sort_column.desc() if order == "desc" else sort_column.asc())

    q = q.offset(offset)
    if limit is not None:
        q = q.limit(limit)

    return q.all()


@app.post("/cards", response_model=schemas.CardResponse, status_code=200, tags=["cards"])  # BUG-01: должен быть 201
def create_card(
    body: schemas.CardCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(auth.get_current_user_id),
):
    """Создать карточку. Поля: title, description, status (todo/in_progress/done)."""
    # BUG-02: пустой title не валидируется — карточка создаётся с title=""
    card = models.Card(**body.model_dump(), user_id=user_id)
    db.add(card)
    db.commit()
    db.refresh(card)
    return card


@app.get("/cards/{card_id}", response_model=schemas.CardResponse, tags=["cards"])
def get_card(
    card_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(auth.get_current_user_id),
):
    """Получить одну карточку по ID."""
    card = db.query(models.Card).filter(models.Card.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    if card.user_id != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return card


@app.put("/cards/{card_id}", response_model=schemas.CardResponse, tags=["cards"])
def replace_card(
    card_id: int,
    body: schemas.CardCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(auth.get_current_user_id),
):
    """Полная замена карточки (все поля обязательны)."""
    card = db.query(models.Card).filter(models.Card.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    if card.user_id != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    for field, value in body.model_dump().items():
        setattr(card, field, value)
    db.commit()
    db.refresh(card)
    return card


@app.patch("/cards/{card_id}", response_model=schemas.CardResponse, tags=["cards"])
def update_card(
    card_id: int,
    body: schemas.CardUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(auth.get_current_user_id),
):
    """Частичное обновление (можно передать только status, например)."""
    card = db.query(models.Card).filter(models.Card.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    if card.user_id != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(card, field, value)
    db.commit()
    db.refresh(card)
    return card


@app.delete("/cards/{card_id}", response_model=schemas.CardResponse, status_code=200, tags=["cards"])  # BUG-03: должен быть 204 No Content без тела
def delete_card(
    card_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(auth.get_current_user_id),
):
    """Удалить карточку. Ответ: 204 No Content."""
    card = db.query(models.Card).filter(models.Card.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    if card.user_id != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    db.delete(card)
    db.commit()
    return card  # BUG-03: возвращаем удалённую карточку вместо пустого ответа


# ── Frontend ──────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
def frontend():
    return FileResponse("static/index.html")
