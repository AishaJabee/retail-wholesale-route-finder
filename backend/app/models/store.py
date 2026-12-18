"""Store, Product, and Inventory ORM models."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.network import GraphNode
    from app.models.user import User


class Store(Base):
    __tablename__ = "stores"
    __table_args__ = (
        CheckConstraint("store_type IN ('RETAIL', 'WHOLESALE')", name="ck_stores_type"),
        CheckConstraint("base_dispatch_fee >= 0.0", name="ck_stores_dispatch_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    store_type: Mapped[str] = mapped_column(String(24), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    node_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("graph_nodes.id"),
        unique=True,
        nullable=False,
    )
    base_dispatch_fee: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("TRUE"),
    )

    node: Mapped[GraphNode] = relationship("GraphNode", back_populates="store")
    inventory_items: Mapped[list[Inventory]] = relationship(
        "Inventory",
        back_populates="store",
        cascade="all, delete-orphan",
    )
    managers: Mapped[list[User]] = relationship("User", back_populates="assigned_store")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("base_retail_price >= 0.0", name="ck_products_price_nonneg"),
        CheckConstraint("default_reorder_level >= 0", name="ck_products_reorder_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    base_retail_price: Mapped[float] = mapped_column(Double, nullable=False)
    default_reorder_level: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=25,
        server_default=text("25"),
    )

    inventory_items: Mapped[list[Inventory]] = relationship(
        "Inventory",
        back_populates="product",
        cascade="all, delete-orphan",
    )


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_inventory_qty_nonneg"),
        CheckConstraint("reorder_level >= 0", name="ck_inventory_reorder_nonneg"),
        CheckConstraint("wholesale_unit_price >= 0.0", name="ck_inventory_price_nonneg"),
        UniqueConstraint("store_id", "product_id", name="uq_inventory_store_product"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reorder_level: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=20,
        server_default=text("20"),
    )
    wholesale_unit_price: Mapped[float] = mapped_column(
        Double,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    store: Mapped[Store] = relationship("Store", back_populates="inventory_items")
    product: Mapped[Product] = relationship("Product", back_populates="inventory_items")
