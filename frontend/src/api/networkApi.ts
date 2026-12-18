import { apiRequest } from "./client";
import type {
  EdgeUpdateRequest,
  GraphEdgeOut,
  NetworkTopologyOut,
  ResetConditionsOut,
} from "../types/network";

export const networkApi = {
  getTopology(): Promise<NetworkTopologyOut> {
    return apiRequest<NetworkTopologyOut>("/api/network");
  },

  updateEdgeConditions(edgeId: number, payload: EdgeUpdateRequest): Promise<GraphEdgeOut> {
    return apiRequest<GraphEdgeOut>(`/api/network/edges/${edgeId}`, {
      method: "PATCH",
      body: payload,
    });
  },

  resetConditions(): Promise<ResetConditionsOut> {
    return apiRequest<ResetConditionsOut>("/api/network/reset-conditions", {
      method: "POST",
    });
  },
};
