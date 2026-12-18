export type StoreType = "RETAIL" | "WHOLESALE";

export interface StoreOut {
  id: number;
  code: string;
  name: string;
  store_type: StoreType;
  address: string;
  node_id: number;
  base_dispatch_fee: number;
  is_active: boolean;
  zone: string | null;
}

export interface ProductOut {
  id: number;
  sku: string;
  name: string;
  category: string;
  unit: string;
  base_retail_price: number;
  default_reorder_level: number;
}

export interface InventoryOut {
  id: number;
  store_id: number;
  store_code: string;
  store_name: string;
  store_type: StoreType;
  node_id: number;
  product_id: number;
  product_sku: string;
  product_name: string;
  product_category: string;
  product_unit: string;
  quantity: number;
  reorder_level: number;
  wholesale_unit_price: number;
  is_low_stock: boolean;
  updated_at: string;
}

export interface InventoryUpdateRequest {
  quantity?: number | null;
  reorder_level?: number | null;
  wholesale_unit_price?: number | null;
}

export interface LowStockAlertOut {
  inventory_id: number;
  store_id: number;
  store_code: string;
  store_name: string;
  product_id: number;
  product_sku: string;
  product_name: string;
  product_unit: string;
  quantity: number;
  reorder_level: number;
  deficit: number;
  suggested_restock_qty: number;
}
