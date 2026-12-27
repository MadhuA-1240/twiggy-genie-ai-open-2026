
import ssl
import os
from pathlib import Path
from datetime import datetime

from sqlalchemy import (
    create_engine,
    String,
    Integer,
    Float,
    Boolean,
    ForeignKey,
    JSON,
    DateTime,
    text,
    inspect
)
from sqlalchemy.orm import (
    DeclarativeBase,
    sessionmaker,
    mapped_column,
    Mapped
)
from sqlalchemy.engine import make_url


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATABASE_FILE = BASE_DIR / "twiggy.db"

DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL:
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace(
            "postgres://",
            "postgresql+pg8000://",
            1
        )
    elif DATABASE_URL.startswith("postgresql://"):
        DATABASE_URL = DATABASE_URL.replace(
            "postgresql://",
            "postgresql+pg8000://",
            1
        )

    ssl_context = ssl.create_default_context()
    db_url = make_url(DATABASE_URL).set(query={})

    engine = create_engine(
        db_url,
        pool_pre_ping=True,
        connect_args={"ssl_context": ssl_context}
    )
else:
    DATABASE_URL = f"sqlite:///{DATABASE_FILE.as_posix()}"

    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False}
    )


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# --------------------------------------------------
# BASE MODEL
# --------------------------------------------------

class Base(DeclarativeBase):
    pass


# --------------------------------------------------
# RESTAURANTS
# --------------------------------------------------

class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    city: Mapped[str] = mapped_column(String)
    cuisine: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(String)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    rating: Mapped[float] = mapped_column(Float)
    open_hours: Mapped[str] = mapped_column(String)
    is_open: Mapped[bool] = mapped_column(Boolean)
    price_band: Mapped[int] = mapped_column(Integer)


# --------------------------------------------------
# DISHES
# --------------------------------------------------

class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id")
    )

    name: Mapped[str] = mapped_column(String)
    veg_type: Mapped[str] = mapped_column(String)
    jain_friendly: Mapped[bool] = mapped_column(Boolean)
    spice_level: Mapped[int] = mapped_column(Integer)

    allergens: Mapped[list] = mapped_column(JSON)

    # Must only be set to True after allergen information,
    # including relevant cross-contact information, is
    # independently confirmed with the restaurant.
    # Existing dishes default to False.
    allergen_info_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false")
    )

    price: Mapped[int] = mapped_column(Integer)
    prep_minutes: Mapped[int] = mapped_column(Integer)
    rating: Mapped[float] = mapped_column(Float)


# --------------------------------------------------
# USERS
# --------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True)

    name: Mapped[str | None] = mapped_column(
        String,
        nullable=True
    )

    email: Mapped[str | None] = mapped_column(
        String,
        unique=True,
        nullable=True
    )

    password_hash: Mapped[str | None] = mapped_column(
        String,
        nullable=True
    )

    token: Mapped[str] = mapped_column(
        String,
        unique=True,
        nullable=False
    )

    city: Mapped[str] = mapped_column(String)
    diet: Mapped[str] = mapped_column(String)
    allergens: Mapped[list] = mapped_column(JSON)
    default_budget: Mapped[int] = mapped_column(Integer)

    address: Mapped[str | None] = mapped_column(
        String,
        nullable=True
    )


# --------------------------------------------------
# CARTS
# --------------------------------------------------

class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id")
    )

    status: Mapped[str] = mapped_column(
        String,
        default="ACTIVE"
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    cart_id: Mapped[str] = mapped_column(
        ForeignKey("carts.id")
    )

    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id")
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        default=1
    )


# --------------------------------------------------
# ORDER CONFIRMATIONS
# --------------------------------------------------

class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id")
    )

    cart_id: Mapped[str] = mapped_column(
        ForeignKey("carts.id")
    )

    confirmation_id: Mapped[str] = mapped_column(
        String,
        unique=True,
        nullable=False
    )

    total: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    status: Mapped[str] = mapped_column(
        String,
        default="PENDING"
    )


# --------------------------------------------------
# ORDERS
# --------------------------------------------------

class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id")
    )

    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id")
    )

    status: Mapped[str] = mapped_column(
        String,
        default="PLACED"
    )

    total: Mapped[int] = mapped_column(Integer)

    delivery_address: Mapped[str | None] = mapped_column(
        String,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id")
    )

    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id")
    )

    dish_name: Mapped[str] = mapped_column(String)
    price: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[int] = mapped_column(Integer)


# --------------------------------------------------
# DATABASE MIGRATION
# --------------------------------------------------

def migrate_database():
    """
    Safely add allergen_info_verified to existing databases.

    Existing records receive FALSE.
    No existing dish is automatically marked verified.
    """

    inspector = inspect(engine)

    if "dishes" not in inspector.get_table_names():
        return

    columns = {
        column["name"]
        for column in inspector.get_columns("dishes")
    }

    if "allergen_info_verified" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE dishes "
                    "ADD COLUMN allergen_info_verified "
                    "BOOLEAN NOT NULL DEFAULT FALSE"
                )
            )


# --------------------------------------------------
# CREATE TABLES AND RUN MIGRATION
# --------------------------------------------------

def create_tables():
    Base.metadata.create_all(bind=engine)
    migrate_database()
