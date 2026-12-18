import { apiRequest } from "./client";
import type {
  InventoryOut,
  InventoryUpdateRequest,
  LowStockAlertOut,
  ProductOut,
  StoreOut,
  StoreType,
} from "../types/catalog";

export const catalogApi = {
  getStores(storeType?: StoreType): Promise<StoreOut[]> {
    return apiRequest<StoreOut[]>("/api/stores", {
      query: { store_type: storeType },
    });
  },

  getProducts(): Promise<ProductOut[]> {
    return apiRequest<ProductOut[]>("/api/products");
  },

  getInventory(filters?: {
    store_id?: number;
    product_id?: number;
    store_type?: StoreType;
  }): Promise<InventoryOut[]> {
    return apiRequest<InventoryOut[]>("/api/inventory", {
      query: filters,
    });
  },

  updateInventory(inventoryId: number, payload: InventoryUpdateRequest): Promise<InventoryOut> {
    return apiRequest<InventoryOut>(`/api/inventory/${inventoryId}`, {
      method: "PATCH",
      body: payload,
    });
  },

  getLowStockAlerts(retailStoreId?: number | null): Promise<LowStockAlertOut[]> {
    return apiRequest<LowStockAlertOut[]>("/api/alerts/low-stock", {
      query: { retail_store_id: retailStoreId },
    });
  },
};
