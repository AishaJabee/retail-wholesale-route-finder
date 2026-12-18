import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Check,
  Filter,
  Lock,
  Pencil,
  RefreshCw,
  Search,
  ShieldAlert,
  X,
} from "lucide-react";

import { catalogApi } from "../api/catalogApi";
import { ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { InventoryOut, StoreOut, StoreType } from "../types/catalog";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent } from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";

interface EditDraft {
  quantity: string;
  reorderLevel: string;
  wholesaleUnitPrice: string;
}

export function InventoryMatrixPage() {
  const { user, isAdmin } = useAuth();

  const [inventory, setInventory] = useState<InventoryOut[]>([]);
  const [stores, setStores] = useState<StoreOut[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const [storeTypeFilter, setStoreTypeFilter] = useState<"ALL" | StoreType>("ALL");
  const [selectedStoreId, setSelectedStoreId] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [lowStockOnly, setLowStockOnly] = useState(false);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [draft, setDraft] = useState<EditDraft>({
    quantity: "0",
    reorderLevel: "0",
    wholesaleUnitPrice: "0",
  });
  const [isSaving, setIsSaving] = useState(false);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const [invRows, storeRows] = await Promise.all([
        catalogApi.getInventory(),
        catalogApi.getStores(),
      ]);
      setInventory(invRows);
      setStores(storeRows);
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "Failed to load inventory matrix.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  function canEditRow(row: InventoryOut): boolean {
    if (isAdmin) {
      return true;
    }
    return row.store_type === "RETAIL" && row.store_id === user?.assigned_store_id;
  }

  function startEdit(row: InventoryOut) {
    setEditingId(row.id);
    setDraft({
      quantity: String(row.quantity),
      reorderLevel: String(row.reorder_level),
      wholesaleUnitPrice: String(row.wholesale_unit_price),
    });
    setToastMessage(null);
    setErrorMessage(null);
  }

  function cancelEdit() {
    setEditingId(null);
  }

  async function saveEdit(row: InventoryOut) {
    const qty = Number(draft.quantity);
    const reorder = Number(draft.reorderLevel);
    const unitPrice = Number(draft.wholesaleUnitPrice);

    if (!Number.isInteger(qty) || qty < 0 || !Number.isInteger(reorder) || reorder < 0) {
      setErrorMessage("Quantity and reorder level must be non-negative whole integers.");
      return;
    }
    if (Number.isNaN(unitPrice) || unitPrice < 0) {
      setErrorMessage("Wholesale unit price must be a non-negative number.");
      return;
    }

    setIsSaving(true);
    setErrorMessage(null);
    try {
      const updated = await catalogApi.updateInventory(row.id, {
        quantity: qty,
        reorder_level: reorder,
        wholesale_unit_price: isAdmin && row.store_type === "WHOLESALE" ? unitPrice : undefined,
      });
      setInventory((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      setEditingId(null);
      setToastMessage(
        `Updated ${updated.store_code} • ${updated.product_sku} to ${updated.quantity} ${updated.product_unit}`
      );
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "Failed to save inventory edit.");
    } finally {
      setIsSaving(false);
    }
  }

  async function quickZeroStock(row: InventoryOut) {
    setIsSaving(true);
    setErrorMessage(null);
    try {
      const updated = await catalogApi.updateInventory(row.id, { quantity: 0 });
      setInventory((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      setToastMessage(`Simulated stockout at ${updated.store_code} for ${updated.product_sku}`);
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "Unable to update stock.");
    } finally {
      setIsSaving(false);
    }
  }

  const filteredStores = useMemo(() => {
    if (storeTypeFilter === "ALL") {
      return stores;
    }
    return stores.filter((s) => s.store_type === storeTypeFilter);
  }, [stores, storeTypeFilter]);

  const filteredRows = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return inventory.filter((row) => {
      if (storeTypeFilter !== "ALL" && row.store_type !== storeTypeFilter) {
        return false;
      }
      if (selectedStoreId !== "ALL" && row.store_id !== Number(selectedStoreId)) {
        return false;
      }
      if (lowStockOnly && !row.is_low_stock) {
        return false;
      }
      if (q) {
        const matches =
          row.product_name.toLowerCase().includes(q) ||
          row.product_sku.toLowerCase().includes(q) ||
          row.store_name.toLowerCase().includes(q) ||
          row.store_code.toLowerCase().includes(q) ||
          row.product_category.toLowerCase().includes(q);
        if (!matches) {
          return false;
        }
      }
      return true;
    });
  }, [inventory, storeTypeFilter, selectedStoreId, lowStockOnly, searchQuery]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">
            Retail &amp; Wholesale Inventory Matrix
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Inspect live PostgreSQL balances across all 9 stores.{" "}
            {isAdmin
              ? "As Supply Admin, edit stock or wholesale unit pricing to test stockouts and split orders."
              : "Retail Managers can edit stock on their assigned branch and inspect wholesale availability."}
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => void loadData()} disabled={isLoading}>
          <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
          Sync Balances
        </Button>
      </div>

      {toastMessage ? (
        <div className="flex items-center justify-between rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-200">
          <span>{toastMessage}</span>
          <button type="button" onClick={() => setToastMessage(null)} aria-label="Dismiss notice">
            <X className="h-4 w-4" />
          </button>
        </div>
      ) : null}

      {errorMessage ? (
        <div className="flex items-center gap-2.5 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-200">
          <ShieldAlert className="h-4 w-4 shrink-0 text-red-400" />
          <span>{errorMessage}</span>
        </div>
      ) : null}

      {/* Filter Bar */}
      <Card>
        <CardContent className="grid gap-3 md:grid-cols-12">
          <div className="relative md:col-span-4">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <Input
              placeholder="Search SKU, product, category, or store..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-9"
            />
          </div>

          <div className="md:col-span-3">
            <Select
              aria-label="Filter by store type"
              value={storeTypeFilter}
              onChange={(e) => {
                setStoreTypeFilter(e.target.value as "ALL" | StoreType);
                setSelectedStoreId("ALL");
              }}
            >
              <option value="ALL">All Store Types (Retail + Wholesale)</option>
              <option value="RETAIL">Retail Branches Only</option>
              <option value="WHOLESALE">Wholesale Warehouses Only</option>
            </Select>
          </div>

          <div className="md:col-span-3">
            <Select
              aria-label="Filter by specific store"
              value={selectedStoreId}
              onChange={(e) => setSelectedStoreId(e.target.value)}
            >
              <option value="ALL">All Locations ({filteredStores.length})</option>
              {filteredStores.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code} — {s.name}
                </option>
              ))}
            </Select>
          </div>

          <div className="flex items-center justify-between gap-2 md:col-span-2">
            <button
              type="button"
              onClick={() => setLowStockOnly((v) => !v)}
              className={`flex h-9 w-full items-center justify-center gap-1.5 rounded-lg border px-3 text-xs font-medium transition-colors ${
                lowStockOnly
                  ? "border-amber-500/50 bg-amber-500/15 text-amber-300"
                  : "border-slate-700/80 bg-slate-950/90 text-slate-300 hover:bg-slate-800"
              }`}
            >
              <Filter className="h-3.5 w-3.5" />
              Low Stock
            </button>
          </div>
        </CardContent>
      </Card>

      {/* Matrix Table */}
      <Card>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-950/70 text-xs uppercase tracking-wider text-slate-400">
                  <th className="px-5 py-3.5 font-semibold">Location</th>
                  <th className="px-4 py-3.5 font-semibold">SKU / Product</th>
                  <th className="px-4 py-3.5 font-semibold">Category</th>
                  <th className="px-4 py-3.5 font-semibold">Quantity</th>
                  <th className="px-4 py-3.5 font-semibold">Reorder</th>
                  <th className="px-4 py-3.5 font-semibold">Wholesale Price</th>
                  <th className="px-4 py-3.5 font-semibold">Status</th>
                  <th className="px-5 py-3.5 text-right font-semibold">Edit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {isLoading ? (
                  <tr>
                    <td colSpan={8} className="px-5 py-8 text-center text-sm text-slate-400">
                      Loading PostgreSQL inventory records...
                    </td>
                  </tr>
                ) : filteredRows.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="px-5 py-8 text-center text-sm text-slate-400">
                      No inventory records match the active filters.
                    </td>
                  </tr>
                ) : (
                  filteredRows.map((row) => {
                    const isEditing = editingId === row.id;
                    const editable = canEditRow(row);
                    const isStockout = row.quantity === 0;

                    return (
                      <tr key={row.id} className="transition-colors hover:bg-slate-800/30">
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2">
                            <Badge tone={row.store_type === "RETAIL" ? "cyan" : "emerald"}>
                              {row.store_code}
                            </Badge>
                            <span className="max-w-[160px] truncate text-xs text-slate-300">
                              {row.store_name}
                            </span>
                          </div>
                        </td>

                        <td className="px-4 py-3">
                          <p className="font-medium text-slate-100">{row.product_name}</p>
                          <p className="tabular-mono text-xs text-slate-400">{row.product_sku}</p>
                        </td>

                        <td className="px-4 py-3 text-xs text-slate-300">{row.product_category}</td>

                        <td className="px-4 py-3">
                          {isEditing ? (
                            <Input
                              type="number"
                              min={0}
                              value={draft.quantity}
                              onChange={(e) =>
                                setDraft((d) => ({ ...d, quantity: e.target.value }))
                              }
                              className="tabular-mono h-8 w-24 text-xs"
                            />
                          ) : (
                            <span className="tabular-mono font-semibold text-slate-100">
                              {row.quantity}{" "}
                              <span className="text-xs font-normal text-slate-400">
                                {row.product_unit}
                              </span>
                            </span>
                          )}
                        </td>

                        <td className="px-4 py-3">
                          {isEditing ? (
                            <Input
                              type="number"
                              min={0}
                              value={draft.reorderLevel}
                              onChange={(e) =>
                                setDraft((d) => ({ ...d, reorderLevel: e.target.value }))
                              }
                              className="tabular-mono h-8 w-20 text-xs"
                            />
                          ) : (
                            <span className="tabular-mono text-xs text-slate-300">
                              {row.reorder_level}
                            </span>
                          )}
                        </td>

                        <td className="px-4 py-3">
                          {row.store_type === "WHOLESALE" ? (
                            isEditing && isAdmin ? (
                              <Input
                                type="number"
                                min={0}
                                step="0.5"
                                value={draft.wholesaleUnitPrice}
                                onChange={(e) =>
                                  setDraft((d) => ({
                                    ...d,
                                    wholesaleUnitPrice: e.target.value,
                                  }))
                                }
                                className="tabular-mono h-8 w-24 text-xs"
                              />
                            ) : (
                              <span className="tabular-mono text-xs font-medium text-emerald-300">
                                ${row.wholesale_unit_price.toFixed(2)}
                              </span>
                            )
                          ) : (
                            <span className="text-xs text-slate-500">—</span>
                          )}
                        </td>

                        <td className="px-4 py-3">
                          {isStockout ? (
                            <Badge tone="red">Stockout (0)</Badge>
                          ) : row.is_low_stock ? (
                            <Badge tone="amber">Low Stock</Badge>
                          ) : (
                            <Badge tone="emerald">In Stock</Badge>
                          )}
                        </td>

                        <td className="px-5 py-3 text-right">
                          {isEditing ? (
                            <div className="inline-flex items-center gap-1.5">
                              <Button
                                size="sm"
                                variant="emerald"
                                disabled={isSaving}
                                onClick={() => void saveEdit(row)}
                                aria-label="Save inventory edit"
                              >
                                <Check className="h-3.5 w-3.5" />
                              </Button>
                              <Button
                                size="sm"
                                variant="ghost"
                                disabled={isSaving}
                                onClick={cancelEdit}
                                aria-label="Cancel inventory edit"
                              >
                                <X className="h-3.5 w-3.5" />
                              </Button>
                            </div>
                          ) : editable ? (
                            <div className="inline-flex items-center gap-1.5">
                              <Button
                                size="sm"
                                variant="secondary"
                                onClick={() => startEdit(row)}
                              >
                                <Pencil className="h-3 w-3" />
                                Edit
                              </Button>
                              {isAdmin && row.store_type === "WHOLESALE" && row.quantity > 0 ? (
                                <Button
                                  size="sm"
                                  variant="danger"
                                  disabled={isSaving}
                                  onClick={() => void quickZeroStock(row)}
                                  title="Simulate stockout (quantity = 0)"
                                >
                                  Zero
                                </Button>
                              ) : null}
                            </div>
                          ) : (
                            <span
                              className="inline-flex items-center gap-1 text-xs text-slate-500"
                              title="Read-only for your role"
                            >
                              <Lock className="h-3.5 w-3.5" />
                              Locked
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
