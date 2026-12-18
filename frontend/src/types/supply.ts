export type AlgorithmLiteral = "BFS" | "DFS" | "UCS" | "ASTAR";
export type OptimizationLiteral = "TRAVEL_COST" | "LANDED_COST";
export type RequestStatusLiteral = "ROUTED" | "FULFILLED" | "CANCELLED";

export interface SupplySearchRequest {
  retail_store_id: number;
  product_id: number;
  requested_quantity: number;
  optimization_mode: OptimizationLiteral;
  algorithm: AlgorithmLiteral;
  allow_split_order: boolean;
  include_return_leg: boolean;
}

export interface SupplyCompareRequest {
  retail_store_id: number;
  product_id: number;
  requested_quantity: number;
  optimization_mode: OptimizationLiteral;
  selected_algorithm: AlgorithmLiteral;
  allow_split_order: boolean;
  include_return_leg: boolean;
}

export interface FrontierSnapshotOut {
  step: number;
  current_node_id: number;
  frontier_node_ids: number[];
  closed_node_ids: number[];
}

export interface SearchRunLegOut {
  id: number;
  leg_order: number;
  leg_type: "PICKUP" | "RETURN";
  from_node_id: number;
  to_node_id: number;
  wholesale_store_id: number | null;
  wholesale_store_code: string | null;
  wholesale_store_name: string | null;
  allocated_quantity: number;
  unit_price: number;
  dispatch_fee: number;
  leg_distance_km: number;
  leg_travel_cost: number;
  nodes_expanded: number;
  path_node_ids: number[];
  path_edge_ids: number[];
  visited_order: number[];
  frontier_snapshots: FrontierSnapshotOut[];
}

export interface SearchRunOut {
  id: number;
  algorithm: AlgorithmLiteral;
  optimization_mode: OptimizationLiteral;
  goal_reached: boolean;
  failure_reason: string | null;
  is_split_result: boolean;
  total_hop_count: number;
  total_distance_km: number;
  total_travel_cost: number;
  total_procurement_cost: number;
  total_landed_cost: number;
  total_nodes_expanded: number;
  max_frontier_size: number;
  execution_time_ms: number;
  created_at: string;
  legs: SearchRunLegOut[];
}

export interface SupplyRequestOut {
  id: number;
  request_code: string;
  created_by_user_id: number;
  created_by_email: string;
  retail_store_id: number;
  retail_store_code: string;
  retail_store_name: string;
  retail_node_id: number;
  product_id: number;
  product_sku: string;
  product_name: string;
  product_unit: string;
  requested_quantity: number;
  allow_split_order: boolean;
  include_return_leg: boolean;
  is_split_order: boolean;
  optimization_mode: OptimizationLiteral;
  selected_algorithm: AlgorithmLiteral;
  status: RequestStatusLiteral;
  created_at: string;
  fulfilled_at: string | null;
  search_runs: SearchRunOut[];
}
