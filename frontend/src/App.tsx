import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AppShell } from "./components/layout/AppShell";
import { ProtectedRoute } from "./components/ui/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { DashboardPage } from "./pages/DashboardPage";
import { InventoryMatrixPage } from "./pages/InventoryMatrixPage";
import { LoginPage } from "./pages/LoginPage";
import { RequestHistoryPage } from "./pages/RequestHistoryPage";
import { RouteLabPage } from "./pages/RouteLabPage";

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<AppShell />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/lab" element={<RouteLabPage />} />
              <Route path="/inventory" element={<InventoryMatrixPage />} />
              <Route path="/history" element={<RequestHistoryPage />} />
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
