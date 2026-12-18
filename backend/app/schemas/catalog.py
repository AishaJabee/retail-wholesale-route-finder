"""Pydantic v2 schemas for stores, products, inventory, and low-stock alerts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    store_type: str
    address: str
    node_id: int
    base_dispatch_fee: float
    is_active: bool
    zone: str | None = None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    category: str
    unit: str
    base_retail_price: float
    default_reorder_level: int


class InventoryOut(BaseModel):
    id: int
    store_id: int
    store_code: str
    store_name: str
    store_type: str
    node_id: int
    product_id: int
    product_sku: str
    product_name: str
    product_category: str
    product_unit: str
    quantity: int
    reorder_level: int
    wholesale_unit_price: float
    is_low_stock: bool
    updated_at: datetime


class InventoryUpdateRequest(BaseModel):
    quantity: int | None = Field(default=None, ge=0)
    reorder_level: int | None = Field(default=None, ge=0)
    wholesale_unit_price: float | None = Field(default=None, ge=0.0)


class LowStockAlertOut(BaseModel):
    inventory_id: int
    store_id: int
    store_code: str
    store_name: str
    product_id: int
    product_sku: str
    product_name: str
    product_unit: str
    quantity: int
    reorder_level: int
    deficit: int
    suggested_restock_qty: int
