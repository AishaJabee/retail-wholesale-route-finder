export interface GraphNodeOut {
  id: number;
  code: string;
  label: string;
  node_type: "INTERSECTION" | "RETAIL" | "WHOLESALE";
  latitude: number;
  longitude: number;
  x_coord: number;
  y_coord: number;
  z_coord: number;
  zone: string;
  store_id: number | null;
  store_code: string | null;
  store_name: string | null;
  base_dispatch_fee: number | null;
  store_is_active: boolean | null;
}

export interface GraphEdgeOut {
  id: number;
  from_node_id: number;
  to_node_id: number;
  road_name: string;
  distance_km: number;
  traffic_multiplier: number;
  toll_cost: number;
  is_blocked: boolean;
  is_one_way: boolean;
}

export interface NetworkTopologyOut {
  nodes: GraphNodeOut[];
  edges: GraphEdgeOut[];
}

export interface EdgeUpdateRequest {
  is_blocked?: boolean | null;
  traffic_multiplier?: number | null;
}

export interface ResetConditionsOut {
  reset_edges_count: number;
  message: string;
}
