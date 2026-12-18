export type UserRole = "RETAIL_MANAGER" | "SUPPLY_ADMIN";

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  full_name: string;
  password: string;
  assigned_store_id?: number | null;
}

export interface UserOut {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  assigned_store_id: number | null;
  assigned_store_code: string | null;
  assigned_store_name: string | null;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: UserOut;
}
