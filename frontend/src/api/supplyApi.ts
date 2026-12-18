import { apiRequest } from "./client";
import type {
  SupplyCompareRequest,
  SupplyRequestOut,
  SupplySearchRequest,
} from "../types/supply";

export const supplyApi = {
  searchRoute(payload: SupplySearchRequest): Promise<SupplyRequestOut> {
    return apiRequest<SupplyRequestOut>("/api/supply-requests/search", {
      method: "POST",
      body: payload,
    });
  },

  compareAlgorithms(payload: SupplyCompareRequest): Promise<SupplyRequestOut> {
    return apiRequest<SupplyRequestOut>("/api/supply-requests/compare", {
      method: "POST",
      body: payload,
    });
  },

  listRequests(retailStoreId?: number | null, limit = 50): Promise<SupplyRequestOut[]> {
    return apiRequest<SupplyRequestOut[]>("/api/supply-requests", {
      query: { retail_store_id: retailStoreId, limit },
    });
  },

  getRequest(requestId: number): Promise<SupplyRequestOut> {
    return apiRequest<SupplyRequestOut>(`/api/supply-requests/${requestId}`);
  },

  fulfillRequest(requestId: number): Promise<SupplyRequestOut> {
    return apiRequest<SupplyRequestOut>(`/api/supply-requests/${requestId}/fulfill`, {
      method: "POST",
    });
  },
};
