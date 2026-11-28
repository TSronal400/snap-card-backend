
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select, or_, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Card
from app.schemas import CardResponse, CardCreateRequest

router = APIRouter(prefix="/cards", tags=["Cartas"])


# BUSCAR CARTAS EN EL CATÁLOGO TCGDEX DE SUPABASE
@router.get("/tcgdex/search")
def search_external_cards(
    q: str = Query(..., min_length=1),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    search_term = f"%{q.strip()}%"

    where_clauses = ["(name ILIKE :term OR id ILIKE :term OR set_name ILIKE :term)"]
    params = {"term": search_term}

    if category and category.strip() and category.lower() != "todas":
        where_clauses.append("(category ILIKE :category OR rarity ILIKE :category)")
        params["category"] = f"%{category.strip()}%"

    where_str = " AND ".join(where_clauses)

    query = text(f"""
        SELECT
            id,
            name,
            category,
            rarity,
            image,
            local_id,
            set_id,
            set_name,
            hp,
            types,
            stage,
            illustrator
        FROM public.tcgdex_cards
       WHERE {where_str}
ORDER BY
    CASE
        WHEN name ILIKE :term THEN 0
        ELSE 1
    END,
    name ASC
LIMIT 50
    """)

    results = db.execute(
        query,
        params
    ).mappings().all()

    return [dict(card) for card in results]


# BUSCAR CARTAS PERSONALIZADAS
@router.get("/search", response_model=List[CardResponse])
def search_cards(
    q: Optional[str] = Query(None, description="Término de búsqueda por nombre o categoría"),
    category: Optional[str] = Query(None, description="Filtrar por categoría específica"),
    db: Session = Depends(get_db),
):
    stmt = select(Card)

    if q and q.strip():
        search_term = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                Card.name.ilike(search_term),
                Card.category.ilike(search_term),
                Card.element_type.ilike(search_term),
                Card.description.ilike(search_term),
            )
        )

    if category and category.strip() and category.lower() != "todas":
        stmt = stmt.where(Card.category.ilike(category.strip()))

    cards = db.scalars(stmt).all()
    return cards


# OBTENER CARTAS PERSONALIZADAS
@router.get("/", response_model=List[CardResponse])
def get_all_cards(db: Session = Depends(get_db)):
    cards = db.scalars(select(Card)).all()
    return cards


# OBTENER CATEGORÍAS
@router.get("/categories", response_model=List[str])
def get_categories(db: Session = Depends(get_db)):
    categories = db.scalars(select(Card.category).distinct()).all()
    return list(categories)


# CREAR CARTA PERSONALIZADA
@router.post("/", response_model=CardResponse, status_code=status.HTTP_201_CREATED)
def create_card(data: CardCreateRequest, db: Session = Depends(get_db)):
    card = Card(
        name=data.name.strip(),
        category=data.category.strip(),
        price=data.price,
        element_type=data.element_type.strip(),
        description=data.description.strip() if data.description else "",
        image_url=data.image_url.strip() if data.image_url else "",
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return card
