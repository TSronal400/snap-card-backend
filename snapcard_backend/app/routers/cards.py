
import unicodedata
from typing import Dict, Iterable, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select, or_, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Card
from app.schemas import CardResponse, CardCreateRequest

router = APIRouter(prefix="/cards", tags=["Cartas"])


# FILTROS DE LA PANTALLA LUPA
# Las etiquetas deben coincidir con los chips de SearchScreen (lib/main.dart).
# Los valores salen de los datos reales de tcgdex_cards: category = Pokémon /
# Entrenador / Energía, y rarity = Común, Uncommon, Rara, Ultra Rara, etc.
CATEGORY_FILTERS = {
    "pokémon": ["Pokémon", "PokÃ©mon", "Pokemon"],
    "entrenador": ["Entrenador", "Trainer"],
    "energía": ["Energía", "EnergÃ­a", "Energy"],
}

RARITY_FILTERS = {
    "común": ["Común", "ComÃºn", "Common", "Comun"],
    "poco común": ["Uncommon", "Poco común", "Poco comÃºn"],
    "rara": ["Rara", "Rare", "Rara Holo", "Rare Holo", "Holo Rare"],
    "holo rara": ["Holo Rara", "Rare Holo", "Holo Rare"],
    "ultra rara": ["Ultra Rara", "Ultra Rare"],
    "rara secreta": ["Rara Secreta", "Secret Rare"],
    "promo": ["Promo", "Promotion", "Promotional"],
}

CATEGORY_FILTER_LABELS = {
    "pokémon": "Pokémon",
    "entrenador": "Entrenador",
    "energía": "Energía",
}

RARITY_FILTER_LABELS = {
    "común": "Común",
    "poco común": "Poco común",
    "rara": "Rara",
    "holo rara": "Holo Rara",
    "ultra rara": "Ultra Rara",
    "rara secreta": "Rara Secreta",
    "promo": "Promo",
}


def _normalize(value: str) -> str:
    value = _repair_text(value)
    return unicodedata.normalize("NFC", value.strip()).lower()


def _repair_text(value: Optional[str]) -> str:
    if not value:
        return ""
    text_value = str(value)
    replacements = {
        "PokÃ©mon": "Pokémon",
        "PokÃƒÂ©mon": "Pokémon",
        "ComÃºn": "Común",
        "ComÃƒÂºn": "Común",
        "Poco comÃºn": "Poco común",
        "Poco comÃƒÂºn": "Poco común",
        "EnergÃ­a": "Energía",
        "EnergÃƒÂ­a": "Energía",
        "promociÃ³n": "promoción",
    }
    for broken, fixed in replacements.items():
        text_value = text_value.replace(broken, fixed)
    return unicodedata.normalize("NFC", text_value)


def normalize_filter_values(
    values: Iterable[Optional[str]],
    aliases: Dict[str, List[str]],
    labels: Dict[str, str],
) -> List[str]:
    alias_to_label = {}
    for key, variants in aliases.items():
        label = labels[key]
        for variant in [key, label, *variants]:
            alias_to_label[_normalize(variant)] = label

    normalized_values = {}
    for value in values:
        raw_value = _repair_text(value).strip()
        if not raw_value:
            continue
        label = alias_to_label.get(_normalize(raw_value), raw_value)
        normalized_values[_normalize(label)] = label

    return sorted(normalized_values.values(), key=_normalize)


def _get_tcgdex_categories(db: Session) -> List[str]:
    categories = db.execute(text("""
        SELECT DISTINCT category
        FROM public.tcgdex_cards
        WHERE category IS NOT NULL AND btrim(category) <> ''
    """)).scalars().all()
    return normalize_filter_values(
        categories, CATEGORY_FILTERS, CATEGORY_FILTER_LABELS
    )


def build_tcgdex_filters(q: Optional[str], category: Optional[str]):
    """Arma el WHERE y los parámetros de la búsqueda en tcgdex_cards."""
    where_clauses = []
    params = {}

    text_query = (q or "").strip()
    if text_query:
        where_clauses.append(
            "(name ILIKE :term OR id ILIKE :term OR set_name ILIKE :term)"
        )
        params["term"] = f"%{text_query}%"

    key = _normalize(category) if category else ""
    if key and key != "todas":
        if key in CATEGORY_FILTERS:
            placeholders = []
            for i, name in enumerate(CATEGORY_FILTERS[key]):
                params[f"cat{i}"] = name
                placeholders.append(f"lower(:cat{i})")
            where_clauses.append(f"lower(category) IN ({', '.join(placeholders)})")
        elif key in RARITY_FILTERS:
            placeholders = []
            for i, name in enumerate(RARITY_FILTERS[key]):
                params[f"r{i}"] = name
                placeholders.append(f"lower(:r{i})")
            where_clauses.append(f"lower(rarity) IN ({', '.join(placeholders)})")
        else:
            # Valor desconocido: se busca el texto en categoría o rareza.
            where_clauses.append("(category ILIKE :cat OR rarity ILIKE :cat)")
            params["cat"] = f"%{category.strip()}%"

    return where_clauses, params, bool(text_query)


@router.get("/tcgdex/filters")
def get_tcgdex_filters(db: Session = Depends(get_db)):
    rarities = db.execute(text("""
        SELECT DISTINCT rarity
        FROM public.tcgdex_cards
        WHERE rarity IS NOT NULL AND btrim(rarity) <> ''
    """)).scalars().all()

    return {
        "categories": _get_tcgdex_categories(db),
        "rarities": normalize_filter_values(
            rarities, RARITY_FILTERS, RARITY_FILTER_LABELS
        ),
    }


# BUSCAR CARTAS EN EL CATÁLOGO TCGDEX DE SUPABASE
# Funciona con texto, con un filtro, o con ambos a la vez.
@router.get("/tcgdex/search")
def search_external_cards(
    q: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    where_clauses, params, has_text = build_tcgdex_filters(q, category)

    # Sin texto y sin filtro no hay nada que buscar.
    if not where_clauses:
        return []

    where_str = " AND ".join(where_clauses)

    if has_text:
        order_by = "CASE WHEN name ILIKE :term THEN 0 ELSE 1 END, name ASC"
    else:
        order_by = "name ASC, id ASC"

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
        ORDER BY {order_by}
        LIMIT 50
    """)

    results = db.execute(
        query,
        params
    ).mappings().all()

    repaired_results = []
    for card in results:
        repaired = dict(card)
        for field in ("name", "category", "rarity", "set_name", "stage", "illustrator"):
            if field in repaired:
                repaired[field] = _repair_text(repaired[field]) or repaired[field]
        repaired_results.append(repaired)
    return repaired_results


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
    return _get_tcgdex_categories(db)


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
