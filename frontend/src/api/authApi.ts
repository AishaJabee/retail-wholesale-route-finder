import { apiRequest } from "./client";
import type { LoginRequest, RegisterRequest, TokenResponse, UserOut } from "../types/auth";

export const authApi = {
  login(payload: LoginRequest): Promise<TokenResponse> {
    return apiRequest<TokenResponse>("/api/auth/login", {
      method: "POST",
      body: payload,
      skipAuthRedirect: true,
    });
  },

  register(payload: RegisterRequest): Promise<TokenResponse> {
    return apiRequest<TokenResponse>("/api/auth/register", {
      method: "POST",
      body: payload,
      skipAuthRedirect: true,
    });
  },

  getMe(): Promise<UserOut> {
    return apiRequest<UserOut>("/api/auth/me");
  },
};
