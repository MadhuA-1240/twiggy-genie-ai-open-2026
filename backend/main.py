
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from math import radians, sin, cos, sqrt, atan2
from datetime import datetime, timedelta
import uuid
import os
import json
from dotenv import load_dotenv
from cart_switch import replace_cart
from order_workflow import order_fingerprint, snapshot_matches
from food_filters import (
    dish_matches, diet_allows, allergens_allow, merge_contexts, context_allows,
    conversation_restrictions,
    preview_context,
    resolve_clarification,
    filter_menu_dishes,
)
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

load_dotenv()

from database import (
    SessionLocal, Restaurant, Dish, User, Cart, CartItem,
    OrderConfirmation, Order, OrderItem, create_tables
)

from auth_utils import (
    hash_password, verify_password, create_user_id, create_token
)


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food discovery and ordering platform",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://twiggy-genie-ai-open-2026.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer()

create_tables()


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=150)
    password: str = Field(min_length=8)
    city: str = Field(min_length=2, max_length=100)
    diet: str
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = Field(default=500, ge=1)
    address: str | None = None


class LoginRequest(BaseModel):
    email: str
    password: str


class GoogleAuthRequest(BaseModel):
    credential: str = Field(min_length=20)
    city: str | None = None
    address: str | None = None
    diet: str | None = None
    allergens: list[str] = Field(default_factory=list)
    default_budget: int | None = Field(default=None, ge=1)


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2)
    budget: int = Field(default=500, ge=1)


class PreferencesRequest(BaseModel):
    city: str = Field(min_length=2, max_length=100)
    diet: str
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = Field(default=500, ge=1)


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)
    restriction_context: dict | None = None
    replace_existing: bool = False


class PreviewOrderRequest(BaseModel):
    restriction_context: dict | None = None
    confirm_missing_restrictions: bool = False
    context_complete: bool = False


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirm_over_budget: bool = False
    restriction_context: dict | None = None
    confirm_order: bool = False


# --------------------------------------------------
# CONSTANTS AND VALIDATION
# --------------------------------------------------

ALLOWED_DIETS = {"veg", "jain", "eggetarian", "nonveg"}


def validate_diet(diet: str):
    normalized = diet.strip().lower()

    if normalized not in ALLOWED_DIETS:
        raise HTTPException(
            status_code=422,
            detail="Diet must be veg, jain, eggetarian, or nonveg"
        )

    return normalized


# --------------------------------------------------
# ALLERGEN NORMALIZATION AND SAFETY
# --------------------------------------------------

def normalize_allergen(value):
    """
    Normalize common allergen label variations.
    Never infer allergens from dish names or ingredients.
    """

    if not isinstance(value, str):
        return ""

    label = value.strip().lower().replace("-", "_").replace(" ", "_")

    aliases = {
        "peanuts": "peanut",
        "tree_nuts": "tree_nut",
        "treenut": "tree_nut",
        "treenuts": "tree_nut",
        "eggs": "egg",
        "dairies": "dairy",
        "shellfishes": "shellfish",
    }

    return aliases.get(label, label)


def get_allergen_set(values):
    """
    Return normalized allergen labels.

    Missing allergen data remains unknown.
    An empty set is never treated as proof of safety.
    """

    if not values:
        return set()

    if isinstance(values, str):
        values = [values]

    if not isinstance(values, (list, tuple, set)):
        return set()

    return {
        normalize_allergen(value)
        for value in values
        if normalize_allergen(value)
    }


def get_user_allergens(user: User):
    return get_allergen_set(user.allergens or [])


def get_dish_allergens(dish: Dish):
    return get_allergen_set(dish.allergens)


def check_allergen_constraints(dish: Dish, user: User):
    """
    Strict fail-closed allergen verification.

    When a user has allergen restrictions:

    1. Dish must have independently verified allergen information.
    2. Dish must have non-empty allergen metadata.
    3. Any matching allergen blocks the dish.
    4. Only verified metadata with no matching labels passes
       this metadata check.

    Verification must include restaurant-confirmed allergen
    and relevant cross-contact information.

    This check does not independently guarantee food safety.
    """

    user_allergens = get_user_allergens(user)

    # Preserve normal behavior when the user has no restrictions.
    if not user_allergens:
        return

    # Fail closed if the dish has not been independently verified.
    # Missing or None verification values are treated as unverified.
    if getattr(dish, "allergen_info_verified", False) is not True:
        raise HTTPException(
            status_code=403,
            detail={
                "message": (
                    "This dish cannot be recommended or ordered because "
                    "the restaurant has not independently confirmed its "
                    "allergen and relevant cross-contact information."
                ),
                "reason": "allergen_information_unverified"
            }
        )

    dish_allergens = get_dish_allergens(dish)

    # Verified status without allergen labels is not sufficient.
    if not dish_allergens:
        raise HTTPException(
            status_code=403,
            detail={
                "message": (
                    "This dish cannot be recommended or ordered because "
                    "its verified allergen information is unavailable."
                ),
                "reason": "allergen_information_unavailable"
            }
        )

    conflicts = user_allergens.intersection(dish_allergens)
    if not conflicts and not allergens_allow(dish.allergens, True, user_allergens):
        conflicts = user_allergens

    if conflicts:
        raise HTTPException(
            status_code=403,
            detail={
                "message": "Dish contains an allergen in your profile",
                "conflicting_allergens": sorted(conflicts),
                "reason": "allergen_conflict"
            }
        )


# --------------------------------------------------
# DATABASE AND AUTHENTICATION
# --------------------------------------------------

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.token == credentials.credentials
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token"
        )

    return user


# --------------------------------------------------
# USER PROFILE
# --------------------------------------------------

@app.get("/api/auth/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "city": current_user.city,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "default_budget": current_user.default_budget
    }


@app.patch("/api/auth/preferences")
def update_preferences(request: PreferencesRequest,
                       current_user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    diet = validate_diet(request.diet)
    city = request.city.strip()
    if len(city) < 2:
        raise HTTPException(status_code=422, detail="Enter a valid city.")
    current_user.city = city
    current_user.diet = diet
    current_user.allergens = sorted({normalize_allergen(a) for a in request.allergens
                                     if normalize_allergen(a)})
    current_user.default_budget = request.default_budget
    db.commit()
    return {"id": current_user.id, "name": current_user.name, "email": current_user.email,
            "city": current_user.city, "diet": current_user.diet,
            "allergens": current_user.allergens, "default_budget": current_user.default_budget}


# --------------------------------------------------
# DISTANCE CALCULATION
# --------------------------------------------------

def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius = 6371

    lat1, lon1, lat2, lon2 = map(
        radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        sin(dlat / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    )

    a = max(0.0, min(1.0, a))

    return earth_radius * 2 * atan2(
        sqrt(a),
        sqrt(1 - a)
    )


# --------------------------------------------------
# BASIC ENDPOINTS
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "project": "Twiggy Genie",
        "message": "Welcome to Twiggy Genie!",
        "status": "success"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/api/stats")
def database_stats(db: Session = Depends(get_db)):
    return {
        "restaurants": db.query(Restaurant).count(),
        "dishes": db.query(Dish).count(),
        "users": db.query(User).count(),
        "carts": db.query(Cart).count(),
        "orders": db.query(Order).count(),
        "status": "database_connected"
    }


# --------------------------------------------------
# SIGNUP
# --------------------------------------------------

@app.post("/api/auth/signup")
def signup(
    request: SignupRequest,
    db: Session = Depends(get_db)
):
    email = request.email.strip().lower()

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=409,
            detail="Email already exists"
        )

    new_user = User(
        id=create_user_id(),
        name=request.name.strip(),
        email=email,
        password_hash=hash_password(request.password),
        token=create_token(),
        city=request.city.strip(),
        diet=validate_diet(request.diet),
        allergens=[
            normalize_allergen(a)
            for a in request.allergens
            if normalize_allergen(a)
        ],
        default_budget=request.default_budget,
        address=request.address
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "Account created successfully",
        "user": {
            "id": new_user.id,
            "name": new_user.name,
            "email": new_user.email,
            "city": new_user.city,
            "diet": new_user.diet
        },
        "token": new_user.token,
        "token_type": "bearer"
    }


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

@app.post("/api/auth/login")
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == request.email.strip().lower()
    ).first()

    if not user or not user.password_hash:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if not verify_password(request.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    user.token = create_token()
    db.commit()

    return {
        "message": "Login successful",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "city": user.city,
            "diet": user.diet
        },
        "token": user.token,
        "token_type": "bearer"
    }


# --------------------------------------------------
# GOOGLE AUTHENTICATION
# --------------------------------------------------

@app.post("/api/auth/google")
def google_auth(
    request: GoogleAuthRequest,
    db: Session = Depends(get_db)
):
    client_id = os.getenv("GOOGLE_CLIENT_ID")

    if not client_id:
        raise HTTPException(
            status_code=500,
            detail="Google authentication is not configured."
        )

    try:
        google_user = id_token.verify_oauth2_token(
            request.credential,
            google_requests.Request(),
            client_id
        )
    except ValueError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired Google credential."
        )

    email = google_user.get("email", "").strip().lower()

    if not email or google_user.get("email_verified") is not True:
        raise HTTPException(
            status_code=401,
            detail="Please use a verified Google email account."
        )

    user = db.query(User).filter(
        User.email == email
    ).first()

    if user:
        user.token = create_token()
        db.commit()

    else:
        if not request.city or not request.diet:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Complete your city and dietary preferences "
                    "to create your account."
                )
            )

        user = User(
            id=create_user_id(),
            name=google_user.get("name") or email.split("@")[0],
            email=email,
            password_hash=None,
            token=create_token(),
            city=request.city.strip(),
            diet=validate_diet(request.diet),
            allergens=[
                normalize_allergen(a)
                for a in request.allergens
                if normalize_allergen(a)
            ],
            default_budget=request.default_budget or 500,
            address=request.address
        )

        db.add(user)
        db.commit()
        db.refresh(user)

    return {
        "message": "Google authentication successful",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "city": user.city,
            "diet": user.diet
        },
        "token": user.token,
        "token_type": "bearer"
    }


# --------------------------------------------------
# EVALUATION TOKEN
# --------------------------------------------------

@app.post("/api/eval/token")
def generate_evaluation_token(
    request: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    evaluation_user = User(
        id=create_user_id(),
        name="Evaluation User",
        email=None,
        password_hash=None,
        token=create_token(),
        city=request.city.strip(),
        diet=validate_diet(request.diet),
        allergens=[
            normalize_allergen(a)
            for a in request.allergens
            if normalize_allergen(a)
        ],
        default_budget=request.budget,
        address=None
    )

    db.add(evaluation_user)
    db.commit()

    return {"token": evaluation_user.token}


# --------------------------------------------------
# DIET AND ALLERGEN GUARDRAILS
# --------------------------------------------------

def check_dish_constraints(dish: Dish, user: User):
    diet = (user.diet or "").lower()
    veg_type = (dish.veg_type or "").lower()

    if diet in {"veg", "jain"} and veg_type != "veg":
        raise HTTPException(
            status_code=403,
            detail="Dish violates vegetarian diet"
        )

    if diet == "jain" and not dish.jain_friendly:
        raise HTTPException(
            status_code=403,
            detail="Dish is not Jain-friendly"
        )

    if diet == "eggetarian" and veg_type not in {"veg", "egg"}:
        raise HTTPException(
            status_code=403,
            detail="Dish violates eggetarian diet"
        )

    check_allergen_constraints(dish, user)


def checked_context(context):
    try:
        return merge_contexts(context)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))


def check_context_constraints(dish, context):
    if not context_allows(dish, context):
        raise HTTPException(
            status_code=403,
            detail="Dish does not meet the supplied dietary restrictions or verified allergen requirements."
        )


# --------------------------------------------------
# RESTAURANT SEARCH
# --------------------------------------------------

@app.get("/api/restaurants/search")
def search_restaurants(
    city: str = Query(..., min_length=2),
    cuisine: str | None = None,
    veg_only: bool = False,
    max_price: int | None = Query(None, ge=1),
    min_rating: float | None = Query(None, ge=0, le=5),
    max_eta: int | None = Query(None, ge=1),
    customer_lat: float | None = None,
    customer_lng: float | None = None,
    dish_name: str | None = None,
    exclude_allergens: list[str] | None = Query(None),
    requested_diet: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if max_eta is not None and (customer_lat is None or customer_lng is None):
        return {"count": 0, "restaurants": [], "unavailable_reason": "delivery_location_required"}
    diet = (current_user.diet or "").lower()
    user_allergens = get_user_allergens(current_user)

    restaurants = db.query(Restaurant).filter(
        Restaurant.city.ilike(city)
    )

    if cuisine:
        restaurants = restaurants.filter(
            Restaurant.cuisine.ilike(f"%{cuisine}%")
        )

    if min_rating is not None:
        restaurants = restaurants.filter(
            Restaurant.rating >= min_rating
        )

    results = []
    discovery_restaurants = []

    for restaurant in restaurants.all():
        if not restaurant.is_open:
            continue

        dishes = db.query(Dish).filter(
            Dish.restaurant_id == restaurant.id
        ).all()

        matching_dishes = []
        unverified_dishes = []

        for dish in dishes:
            dish_type = (dish.veg_type or "").lower()

            if dish_name and not dish_matches(dish.name, dish_name):
                continue
            if requested_diet and not diet_allows(dish.veg_type, dish.jain_friendly, requested_diet):
                continue
            if diet in {"veg", "jain"} and dish_type != "veg":
                continue

            if diet == "jain" and not dish.jain_friendly:
                continue

            if diet == "eggetarian" and dish_type not in {"veg", "egg"}:
                continue

            if veg_only and dish_type != "veg":
                continue

            if max_price is not None and dish.price > max_price:
                continue

            # Restaurant discovery can mention a restaurant without recommending
            # a dish whose allergen information cannot be verified.
            required_allergens = list(exclude_allergens or []) + list(user_allergens)
            if required_allergens and (
                getattr(dish, "allergen_info_verified", False) is not True
                or not get_dish_allergens(dish)
            ):
                unverified_dishes.append(dish)
                continue

            if not allergens_allow(dish.allergens, getattr(dish, "allergen_info_verified", False), exclude_allergens):
                continue

            dish_allergens = get_dish_allergens(dish)

            if user_allergens:
                # Unverified information must never pass search filtering.
                if getattr(dish, "allergen_info_verified", False) is not True:
                    continue

                # Missing allergen labels must never pass filtering.
                if not dish_allergens:
                    continue

                # Known allergen conflicts must be excluded.
                if not allergens_allow(dish.allergens, True, user_allergens):
                    continue

            matching_dishes.append(dish)

        if not matching_dishes:
            if unverified_dishes and not dish_name:
                eta_matches = max_eta is None
                if max_eta is not None and restaurant.lat is not None and restaurant.lng is not None:
                    distance = calculate_distance(customer_lat, customer_lng, restaurant.lat, restaurant.lng)
                    travel = round((distance / 20) * 60)
                    eta_matches = any(d.prep_minutes is not None and d.prep_minutes + travel <= max_eta
                                      for d in unverified_dishes)
                if eta_matches:
                    discovery_restaurants.append({
                        "id": restaurant.id, "name": restaurant.name, "city": restaurant.city,
                        "cuisine": restaurant.cuisine, "description": restaurant.description,
                        "rating": restaurant.rating, "is_open": restaurant.is_open,
                        "matching_dishes": [], "allergen_verification_pending": True,
                    })
            continue

        matching_dishes.sort(
            key=lambda d: d.rating or 0,
            reverse=True
        )

        distance_km = None
        eta = None

        if (
            customer_lat is not None
            and customer_lng is not None
            and restaurant.lat is not None
            and restaurant.lng is not None
        ):
            distance_km = calculate_distance(
                customer_lat,
                customer_lng,
                restaurant.lat,
                restaurant.lng
            )
            travel_minutes = round((distance_km / 20) * 60)
            if max_eta is not None:
                matching_dishes = [
                    dish for dish in matching_dishes
                    if dish.prep_minutes is not None and dish.prep_minutes + travel_minutes <= max_eta
                ]
                if not matching_dishes:
                    continue
            if matching_dishes[0].prep_minutes is not None:
                eta = matching_dishes[0].prep_minutes + travel_minutes

        if max_eta is not None and (
            eta is None or eta > max_eta
        ):
            continue

        results.append({
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "description": restaurant.description,
            "rating": restaurant.rating,
            "is_open": restaurant.is_open,
            "distance_km": (
                round(distance_km, 2)
                if distance_km is not None
                else None
            ),
            "estimated_eta_minutes": eta,
            "matching_dishes": [
                {
                    "id": d.id,
                    "name": d.name,
                    "price": d.price,
                    "veg_type": d.veg_type,
                    "jain_friendly": d.jain_friendly,
                    "spice_level": d.spice_level,
                    "allergens": d.allergens,
                    "allergen_info_verified": (
                        getattr(d, "allergen_info_verified", False) is True
                    ),
                    "rating": d.rating,
                    "prep_minutes": d.prep_minutes
                    ,"estimated_eta_minutes": (
                        d.prep_minutes + round((distance_km / 20) * 60)
                        if distance_km is not None and d.prep_minutes is not None else None
                    )
                }
                for d in matching_dishes[:5]
            ]
        })

    results.sort(
        key=lambda r: r["rating"] or 0,
        reverse=True
    )

    discovery_restaurants.sort(key=lambda r: r["rating"] or 0, reverse=True)
    return {
        "count": len(results),
        "restaurants": results,
        "discovery_restaurants": discovery_restaurants,
    }


# --------------------------------------------------
# RESTAURANT MENU
# --------------------------------------------------

@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    restriction_context: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        context = checked_context(json.loads(restriction_context)) if restriction_context else None
    except (ValueError, TypeError):
        raise HTTPException(status_code=422, detail="Invalid restriction context.")
    if context and context.get("unresolved"):
        raise HTTPException(status_code=422, detail="Clarify unresolved restrictions first.")
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    all_dishes = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).order_by(Dish.rating.desc()).all()

    def profile_allows(dish):
        try:
            check_dish_constraints(dish, current_user)
            return True
        except HTTPException:
            return False

    allowed_dishes = filter_menu_dishes(all_dishes, profile_allows, context)

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "rating": restaurant.rating,
            "is_open": restaurant.is_open
        },
        "menu_count": len(allowed_dishes),
        "menu": [
            {
                "id": d.id,
                "name": d.name,
                "price": d.price,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens,
                "allergen_info_verified": (
                    getattr(d, "allergen_info_verified", False) is True
                ),
                "rating": d.rating,
                "prep_minutes": d.prep_minutes
            }
            for d in allowed_dishes
        ]
    }


# --------------------------------------------------
# CART HELPERS
# --------------------------------------------------

def get_or_create_cart(user: User, db: Session):
    cart = db.query(Cart).filter(
        Cart.user_id == user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        cart = Cart(
            id=create_user_id(),
            user_id=user.id,
            status="ACTIVE"
        )

        db.add(cart)
        db.commit()
        db.refresh(cart)

    return cart


# --------------------------------------------------
# VIEW CART
# --------------------------------------------------

@app.get("/api/cart")
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        return {
            "cart_id": None,
            "items": [],
            "total": 0,
            "item_count": 0
        }

    cart_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    items = []
    total = 0

    for ci in cart_items:
        dish = db.query(Dish).filter(
            Dish.id == ci.dish_id
        ).first()

        if not dish:
            continue

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        subtotal = dish.price * ci.quantity
        total += subtotal

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": dish.restaurant_id,
            "restaurant_name": (
                restaurant.name if restaurant else "Restaurant"
            ),
            "price": dish.price,
            "quantity": ci.quantity,
            "subtotal": subtotal,
            "allergens": dish.allergens,
            "allergen_info_verified": (
                getattr(dish, "allergen_info_verified", False) is True
            )
        })

    return {
        "cart_id": cart.id,
        "status": cart.status,
        "items": items,
        "item_count": sum(item["quantity"] for item in items),
        "total": total
    }


# --------------------------------------------------
# ADD TO CART
# --------------------------------------------------

@app.post("/api/cart/items")
def add_to_cart(
    request: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    dish = db.query(Dish).filter(
        Dish.id == request.dish_id
    ).first()

    if not dish:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    context = checked_context(request.restriction_context)

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    def validate_dish():
        check_dish_constraints(dish, current_user)
        check_context_constraints(dish, context)
        if not restaurant or not restaurant.is_open:
            raise HTTPException(status_code=400, detail="Restaurant is currently closed")

    if request.replace_existing:
        previous = db.query(Cart).filter(
            Cart.user_id == current_user.id, Cart.status == "ACTIVE"
        ).first()
        cart = replace_cart(
            db, previous, validate_dish,
            lambda: Cart(id=create_user_id(), user_id=current_user.id, status="ACTIVE"),
            lambda new_cart: CartItem(id=create_user_id(), cart_id=new_cart.id,
                                      dish_id=dish.id, quantity=request.quantity),
        )
        return {"message": "Cart replaced successfully", "cart_id": cart.id,
                "dish": dish.name, "quantity": request.quantity}

    validate_dish()

    cart = get_or_create_cart(current_user, db)

    existing_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    for item in existing_items:
        existing_dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if existing_dish:
            check_dish_constraints(existing_dish, current_user)
            check_context_constraints(existing_dish, context)

        if (
            existing_dish
            and existing_dish.restaurant_id != dish.restaurant_id
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Your cart already contains dishes "
                    "from another restaurant"
                )
            )

    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish.id
    ).first()

    if cart_item:
        if cart_item.quantity + request.quantity > 20:
            raise HTTPException(
                status_code=400,
                detail="Maximum quantity per dish is 20"
            )

        cart_item.quantity += request.quantity

    else:
        cart_item = CartItem(
            id=create_user_id(),
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=request.quantity
        )

        db.add(cart_item)

    db.commit()

    return {
        "message": "Dish added to cart successfully",
        "cart_id": cart.id,
        "dish": dish.name,
        "quantity": cart_item.quantity
    }


# --------------------------------------------------
# REMOVE ONE DISH FROM CART
# --------------------------------------------------

@app.delete("/api/cart/items/{dish_id}")
def remove_from_cart(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        raise HTTPException(
            status_code=404,
            detail="Active cart not found"
        )

    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish_id
    ).first()

    if not cart_item:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in your cart"
        )

    db.delete(cart_item)
    db.commit()

    return {
        "message": "Dish removed from cart successfully",
        "dish_id": dish_id
    }


# --------------------------------------------------
# CLEAR ENTIRE ACTIVE CART
# --------------------------------------------------

@app.delete("/api/cart")
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        return {
            "message": "Your cart is already empty",
            "removed_count": 0,
            "total": 0
        }

    cart_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    removed_count = len(cart_items)

    for item in cart_items:
        db.delete(item)

    db.commit()

    return {
        "message": "Your cart has been cleared successfully",
        "removed_count": removed_count,
        "total": 0
    }


# --------------------------------------------------
# PREVIEW ORDER
# --------------------------------------------------

@app.post("/api/orders/preview")
def preview_order(
    request: PreviewOrderRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    request = request or PreviewOrderRequest()
    context = checked_context(request.restriction_context)
    try:
        context = preview_context(context, request.context_complete, request.confirm_missing_restrictions)
    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        raise HTTPException(
            status_code=404,
            detail="Active cart not found"
        )

    cart_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    if not cart_items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty"
        )

    items = []
    total = 0
    restaurant_id = None
    restaurant_name = None

    for ci in cart_items:
        dish = db.query(Dish).filter(
            Dish.id == ci.dish_id
        ).first()

        if not dish:
            raise HTTPException(
                status_code=404,
                detail="Dish not found"
            )

        # Recheck all constraints before order preview.
        check_dish_constraints(dish, current_user)
        check_context_constraints(dish, context)

        if restaurant_id is None:
            restaurant_id = dish.restaurant_id
        elif restaurant_id != dish.restaurant_id:
            raise HTTPException(
                status_code=400,
                detail="Your cart must contain dishes from one restaurant"
            )

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                status_code=400,
                detail="Restaurant is closed"
            )

        restaurant_name = restaurant.name

        item_total = dish.price * ci.quantity
        total += item_total

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "price": dish.price,
            "quantity": ci.quantity,
            "item_total": item_total
        })

    confirmation_id = uuid.uuid4().hex + "." + order_fingerprint(items, restaurant_id, context)

    confirmation = OrderConfirmation(
        id=create_user_id(),
        user_id=current_user.id,
        cart_id=cart.id,
        confirmation_id=confirmation_id,
        total=total,
        expires_at=datetime.utcnow() + timedelta(minutes=5),
        status="PENDING"
    )

    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)

    return {
        "message": "Review your order and confirm before placing it.",
        "confirmation_id": confirmation.confirmation_id,
        "restriction_context": context,
        "expires_at": confirmation.expires_at.isoformat(),
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant_name,
        "items": items,
        "total": total,
        "budget_limit": current_user.default_budget,
        "budget_exceeded": (
            total > current_user.default_budget
            if current_user.default_budget is not None
            else False
        ),
        "requires_extra_confirmation": total > 2000
    }


# --------------------------------------------------
# PLACE ORDER
# --------------------------------------------------

@app.post("/api/orders/place")
def place_order(
    request: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not request.confirm_order:
        raise HTTPException(status_code=400, detail="Explicit order confirmation is required.")
    context = checked_context(request.restriction_context)
    # Omission is equivalent to an empty context only if the preview also used it.
    if context is None:
        context = merge_contexts({})
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == request.confirmation_id,
        OrderConfirmation.user_id == current_user.id,
        OrderConfirmation.status == "PENDING"
    ).first()

    if not confirmation:
        raise HTTPException(
            status_code=404,
            detail="Invalid or already-used confirmation ID"
        )

    if confirmation.expires_at <= datetime.utcnow():
        confirmation.status = "EXPIRED"
        db.commit()

        raise HTTPException(
            status_code=400,
            detail="Confirmation has expired"
        )

    cart = db.query(Cart).filter(
        Cart.id == confirmation.cart_id,
        Cart.user_id == current_user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        raise HTTPException(
            status_code=400,
            detail="Cart is no longer active"
        )

    cart_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    if not cart_items:
        raise HTTPException(
            status_code=400,
            detail="Cart is empty"
        )

    total = 0
    restaurant_id = None
    order_items = []

    for ci in cart_items:
        dish = db.query(Dish).filter(
            Dish.id == ci.dish_id
        ).first()

        if not dish:
            raise HTTPException(
                status_code=404,
                detail="Dish no longer exists"
            )

        # Recheck allergen and diet constraints immediately before ordering.
        check_dish_constraints(dish, current_user)
        check_context_constraints(dish, context)

        if restaurant_id is None:
            restaurant_id = dish.restaurant_id
        elif restaurant_id != dish.restaurant_id:
            raise HTTPException(
                status_code=400,
                detail="Cart has multiple restaurants"
            )

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                status_code=400,
                detail="Restaurant is closed"
            )

        total += dish.price * ci.quantity

        order_items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "price": dish.price,
            "quantity": ci.quantity
        })

    if total != confirmation.total or not snapshot_matches(
        request.confirmation_id, order_items, restaurant_id, context
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Cart or restrictions changed after preview. "
                "Please preview the order again."
            )
        )

    if total > 2000 and not request.confirm_over_budget:
        raise HTTPException(
            status_code=400,
            detail=(
                "Additional explicit confirmation is required "
                "for orders above ₹2,000."
            )
        )

    order = Order(
        id=create_user_id(),
        user_id=current_user.id,
        restaurant_id=restaurant_id,
        status="PLACED",
        total=total,
        delivery_address=current_user.address
    )

    db.add(order)
    db.flush()

    for item in order_items:
        db.add(OrderItem(
            id=create_user_id(),
            order_id=order.id,
            dish_id=item["dish_id"],
            dish_name=item["dish_name"],
            price=item["price"],
            quantity=item["quantity"]
        ))

    cart.status = "ORDERED"
    confirmation.status = "USED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order placed successfully",
        "order_id": order.id,
        "status": order.status,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "items": order_items
    }


# --------------------------------------------------
# TRACK ORDER
# --------------------------------------------------

@app.get("/api/orders/{order_id}")
def track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    items = db.query(OrderItem).filter(
        OrderItem.order_id == order.id
    ).all()

    return {
        "order_id": order.id,
        "status": order.status,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "created_at": (
            order.created_at.isoformat()
            if order.created_at
            else None
        ),
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "price": item.price,
                "quantity": item.quantity
            }
            for item in items
        ]
    }


# --------------------------------------------------
# CANCEL ORDER
# --------------------------------------------------

@app.post("/api/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.status not in {"PLACED", "ACCEPTED"}:
        raise HTTPException(
            status_code=400,
            detail=f"Order cannot be cancelled when status is {order.status}"
        )

    order.status = "CANCELLED"
    db.commit()

    return {
        "message": "Order cancelled successfully",
        "order_id": order.id,
        "status": order.status
    }


# --------------------------------------------------
# ORDER STATUS SIMULATOR
# --------------------------------------------------

@app.post("/api/orders/{order_id}/simulate")
def simulate_order_status(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    transitions = {
        "PLACED": "ACCEPTED",
        "ACCEPTED": "PREPARING",
        "PREPARING": "OUT_FOR_DELIVERY",
        "OUT_FOR_DELIVERY": "DELIVERED"
    }

    if order.status not in transitions:
        raise HTTPException(
            status_code=400,
            detail=f"No next status available for {order.status}"
        )

    order.status = transitions[order.status]
    db.commit()

    return {
        "message": "Order status updated",
        "order_id": order.id,
        "status": order.status
    }


# --------------------------------------------------
# TWIGGY GENIE CHAT API
# --------------------------------------------------

from chat import run_genie_chat


@app.post("/api/chat")
async def twiggy_chat(
    payload: dict,
    current_user: User = Depends(get_current_user)
):
    try:
        messages = payload.get("messages", [])
        context = merge_contexts(
            payload.get("restriction_context"), conversation_restrictions(messages)
        )
        latest = next((m.get("content", "") for m in reversed(messages)
                       if isinstance(m, dict) and m.get("role") == "user"), "")
        context = resolve_clarification(context, str(latest))
        if context and context.get("unresolved"):
            return {
                "reply": "Please clarify these restrictions before continuing: "
                         + ", ".join(context["unresolved"])
                         + ". Reply with 'clarify <term> as <allergen>', using peanut, milk, dairy, "
                           "gluten, soy, egg, shellfish, sesame, tree nut, fish or wheat.",
                "restriction_context": context, "tool_events": [],
                "recommendations": [], "pending_order": None,
            }

        result = await run_genie_chat(
            token=current_user.token,
            messages=messages,
            profile_city=current_user.city,
            profile_budget=current_user.default_budget,
            restriction_context=context,
            context_complete=payload.get("context_complete") is True
        )

        result["restriction_context"] = context
        return result

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        import traceback

        with open(
            "chat_error.log",
            "a",
            encoding="utf-8"
        ) as log:
            log.write(traceback.format_exc() + "\n")

        raise HTTPException(
            status_code=500,
            detail="Twiggy Genie could not process your message."
        )
