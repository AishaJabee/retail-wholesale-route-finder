import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  Boxes,
  Cpu,
  GitBranch,
  Loader2,
  Radar,
  ShieldCheck,
  UserCheck,
} from "lucide-react";

import { ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { cn } from "../lib/cn";
import { Button } from "../components/ui/Button";
import { Card, CardContent } from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";

type AuthTab = "login" | "register";

const DEMO_ACCOUNTS = {
  manager: {
    email: "manager@downtown.retail",
    password: "RetailPass123!",
    label: "Demo Retail Manager",
    hint: "Scoped to RET-DT (Downtown Flagship)",
  },
  admin: {
    email: "admin@supplytwin.io",
    password: "AdminPass123!",
    label: "Demo Supply Admin",
    hint: "Full network, pricing & road disruption control",
  },
} as const;

export function LoginPage() {
  const { isAuthenticated, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTarget =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || "/dashboard";

  const [tab, setTab] = useState<AuthTab>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [assignedStoreId, setAssignedStoreId] = useState<string>("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (isAuthenticated) {
    return <Navigate to={redirectTarget} replace />;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password) {
      setErrorMessage("Please enter both your email address and password.");
      return;
    }

    if (tab === "register") {
      if (fullName.trim().length < 2) {
        setErrorMessage("Full name must be at least 2 characters.");
        return;
      }
      if (password.length < 8) {
        setErrorMessage("Password must be at least 8 characters for new accounts.");
        return;
      }
    }

    setIsSubmitting(true);
    try {
      if (tab === "login") {
        await login({ email: trimmedEmail, password });
      } else {
        await register({
          email: trimmedEmail,
          full_name: fullName.trim(),
          password,
          assigned_store_id: assignedStoreId ? Number(assignedStoreId) : null,
        });
      }
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.detail);
      } else {
        setErrorMessage("Unable to reach the SupplyTwin API server. Confirm FastAPI is running.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleDemoLogin(kind: keyof typeof DEMO_ACCOUNTS) {
    const account = DEMO_ACCOUNTS[kind];
    setTab("login");
    setEmail(account.email);
    setPassword(account.password);
    setErrorMessage(null);
    setIsSubmitting(true);
    try {
      await login({ email: account.email, password: account.password });
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.detail);
      } else {
        setErrorMessage("Unable to reach the SupplyTwin API server.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-slate-950 px-4 py-10">
      {/* Subtle Background Grid */}
      <div
        className="pointer-events-none absolute inset-0 opacity-20"
        style={{
          backgroundImage:
            "radial-gradient(circle at 20% 20%, rgba(6, 182, 212, 0.18), transparent 40%), radial-gradient(circle at 80% 75%, rgba(16, 185, 129, 0.14), transparent 45%)",
        }}
      />

      <div className="relative z-10 grid w-full max-w-5xl items-center gap-10 lg:grid-cols-12">
        {/* Left Feature Pitch */}
        <div className="space-y-6 lg:col-span-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs font-medium text-cyan-300">
            <Radar className="h-3.5 w-3.5" />
            AI Course Capstone • 3D Supply Digital Twin
          </div>

          <div className="space-y-3">
            <h1 className="text-3xl font-bold tracking-tight text-slate-50 sm:text-4xl">
              Retail-to-Wholesale Intelligent Route Finder
            </h1>
            <p className="text-sm leading-relaxed text-slate-400">
              Real-time state-space AI logistics platform comparing{" "}
              <span className="font-semibold text-slate-200">BFS, DFS, Uniform Cost Search,</span>{" "}
              and <span className="font-semibold text-slate-200">A*</span> across a live 3D city
              road network with multi-stop split-order restocking.
            </p>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/75 p-4">
              <Cpu className="mb-2 h-5 w-5 text-cyan-400" />
              <h2 className="text-sm font-semibold text-slate-100">4 Live Search Engines</h2>
              <p className="mt-1 text-xs text-slate-400">
                Inspect frontier expansion, hop counts, and Haversine heuristic pruning step-by-step.
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/75 p-4">
              <GitBranch className="mb-2 h-5 w-5 text-emerald-400" />
              <h2 className="text-sm font-semibold text-slate-100">Split-Order Multi-Stop</h2>
              <p className="mt-1 text-xs text-slate-400">
                Chains wholesale pickup legs automatically when no single depot holds full stock.
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/75 p-4">
              <Boxes className="mb-2 h-5 w-5 text-amber-400" />
              <h2 className="text-sm font-semibold text-slate-100">Atomic PostgreSQL Stock</h2>
              <p className="mt-1 text-xs text-slate-400">
                Row-locked fulfillment transfers prevent concurrent overselling across warehouses.
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/75 p-4">
              <ShieldCheck className="mb-2 h-5 w-5 text-indigo-400" />
              <h2 className="text-sm font-semibold text-slate-100">Role-Based Command</h2>
              <p className="mt-1 text-xs text-slate-400">
                Retail Managers scope to their branch; Supply Admins simulate live road blockages.
              </p>
            </div>
          </div>
        </div>

        {/* Right Auth Card */}
        <Card className="border-slate-800 bg-slate-900/95 shadow-2xl lg:col-span-6">
          <CardContent className="space-y-6 p-6 sm:p-8">
            {/* Mode Tabs */}
            <div className="grid grid-cols-2 rounded-xl border border-slate-800 bg-slate-950 p-1">
              <button
                type="button"
                onClick={() => {
                  setTab("login");
                  setErrorMessage(null);
                }}
                className={cn(
                  "rounded-lg py-2 text-xs font-semibold transition-colors",
                  tab === "login"
                    ? "bg-slate-800 text-slate-50 shadow-sm"
                    : "text-slate-400 hover:text-slate-200"
                )}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setTab("register");
                  setErrorMessage(null);
                }}
                className={cn(
                  "rounded-lg py-2 text-xs font-semibold transition-colors",
                  tab === "register"
                    ? "bg-slate-800 text-slate-50 shadow-sm"
                    : "text-slate-400 hover:text-slate-200"
                )}
              >
                Register Manager
              </button>
            </div>

            {errorMessage ? (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
                <span>{errorMessage}</span>
              </div>
            ) : null}

            <form onSubmit={handleSubmit} className="space-y-4">
              {tab === "register" ? (
                <div className="space-y-1.5">
                  <label htmlFor="fullName" className="text-xs font-medium text-slate-300">
                    Full Name
                  </label>
                  <Input
                    id="fullName"
                    placeholder="Jordan Lee"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
              ) : null}

              <div className="space-y-1.5">
                <label htmlFor="email" className="text-xs font-medium text-slate-300">
                  Work Email
                </label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  placeholder="manager@downtown.retail"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="password" className="text-xs font-medium text-slate-300">
                  Password
                </label>
                <Input
                  id="password"
                  type="password"
                  autoComplete={tab === "login" ? "current-password" : "new-password"}
                  placeholder={tab === "login" ? "Enter password" : "Minimum 8 characters"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>

              {tab === "register" ? (
                <div className="space-y-1.5">
                  <label htmlFor="storeScope" className="text-xs font-medium text-slate-300">
                    Retail Branch Assignment (Optional)
                  </label>
                  <Select
                    id="storeScope"
                    value={assignedStoreId}
                    onChange={(e) => setAssignedStoreId(e.target.value)}
                  >
                    <option value="">Default Active Retail Branch (RET-DT)</option>
                    <option value="1">RET-DT — Downtown Flagship Mart</option>
                    <option value="2">RET-MID — Midtown Express Market</option>
                    <option value="3">RET-NR — Northside Corner Mart</option>
                  </Select>
                </div>
              ) : null}

              <Button type="submit" size="lg" disabled={isSubmitting} className="w-full">
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Authenticating...
                  </>
                ) : tab === "login" ? (
                  "Sign In to Command Portal"
                ) : (
                  "Create Retail Manager Account"
                )}
              </Button>
            </form>

            {/* Demo Quick-Login Section */}
            <div className="space-y-3 border-t border-slate-800 pt-5">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Demo Presentation Quick-Fill
                </span>
                <span className="tabular-mono text-[11px] text-slate-500">Seeded Accounts</span>
              </div>

              <div className="grid gap-2.5 sm:grid-cols-2">
                <button
                  type="button"
                  disabled={isSubmitting}
                  onClick={() => handleDemoLogin("manager")}
                  className="group flex flex-col items-start rounded-xl border border-slate-800 bg-slate-950/80 p-3 text-left transition-colors hover:border-indigo-500/50 hover:bg-indigo-500/10 disabled:opacity-60"
                >
                  <span className="flex items-center gap-1.5 text-xs font-semibold text-indigo-300">
                    <UserCheck className="h-3.5 w-3.5" />
                    {DEMO_ACCOUNTS.manager.label}
                  </span>
                  <span className="mt-1 text-[11px] text-slate-400">
                    {DEMO_ACCOUNTS.manager.hint}
                  </span>
                </button>

                <button
                  type="button"
                  disabled={isSubmitting}
                  onClick={() => handleDemoLogin("admin")}
                  className="group flex flex-col items-start rounded-xl border border-slate-800 bg-slate-950/80 p-3 text-left transition-colors hover:border-cyan-500/50 hover:bg-cyan-500/10 disabled:opacity-60"
                >
                  <span className="flex items-center gap-1.5 text-xs font-semibold text-cyan-300">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {DEMO_ACCOUNTS.admin.label}
                  </span>
                  <span className="mt-1 text-[11px] text-slate-400">
                    {DEMO_ACCOUNTS.admin.hint}
                  </span>
                </button>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
