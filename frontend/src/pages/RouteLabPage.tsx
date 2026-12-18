import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { AlertCircle, CheckCircle2, Compass, Route, SlidersHorizontal, X } from "lucide-react";

import { catalogApi } from "../api/catalogApi";
import { ApiError } from "../api/client";
import { networkApi } from "../api/networkApi";
import { supplyApi } from "../api/supplyApi";
import { AllocationFulfillmentPanel } from "../components/lab/AllocationFulfillmentPanel";
import { AlgorithmComparisonPanel } from "../components/lab/AlgorithmComparisonPanel";
import { EdgeInspectorCard } from "../components/lab/EdgeInspectorCard";
import { ReplayScrubber } from "../components/lab/ReplayScrubber";
import { SearchCommandBar } from "../components/lab/SearchCommandBar";
import { SupplyNetwork3D } from "../components/network3d/SupplyNetwork3D";
import { Badge } from "../components/ui/Badge";
import { useAuth } from "../context/AuthContext";
import { useSearchReplay } from "../hooks/useSearchReplay";
import type { InventoryOut, ProductOut } from "../types/catalog";
import type { GraphEdgeOut, GraphNodeOut, NetworkTopologyOut } from "../types/network";
import type { AlgorithmLiteral, OptimizationLiteral, SupplyRequestOut } from "../types/supply";

interface LabLocationState {
  retailStoreId?: number;
  productId?: number;
  requestedQuantity?: number;
  requestId?: number;
}

type InspectorTab = "ROUTE" | "ROAD";

export function RouteLabPage() {
  const { activeRetailStoreId, activeRetailStore, isAdmin, setActiveRetailStoreId } = useAuth();
  const location = useLocation();
  const navState = (location.state as LabLocationState | null) ?? null;
  const appliedNavKeyRef = useRef<string | null>(null);
  const viewportRef = useRef<HTMLDivElement | null>(null);

  const [topology, setTopology] = useState<NetworkTopologyOut>({ nodes: [], edges: [] });
  const [products, setProducts] = useState<ProductOut[]>([]);
  const [inventory, setInventory] = useState<InventoryOut[]>([]);

  const [selectedProductId, setSelectedProductId] = useState<number | "">("");
  const [requestedQty, setRequestedQty] = useState<number>(50);
  const [optimizationMode, setOptimizationMode] = useState<OptimizationLiteral>("TRAVEL_COST");
  const [algorithm, setAlgorithm] = useState<AlgorithmLiteral>("ASTAR");
  const [allowSplitOrder, setAllowSplitOrder] = useState<boolean>(true);
  const [includeReturnLeg, setIncludeReturnLeg] = useState<boolean>(true);

  const [activeRequest, setActiveRequest] = useState<SupplyRequestOut | null>(null);
  const [viewedAlgorithm, setViewedAlgorithm] = useState<AlgorithmLiteral>("ASTAR");
  const [selectedEdgeId, setSelectedEdgeId] = useState<number | null>(null);
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>("ROUTE");

  const [isLoadingInitial, setIsLoadingInitial] = useState(true);
  const [isSearching, setIsSearching] = useState(false);
  const [isUpdatingEdge, setIsUpdatingEdge] = useState(false);
  const [isFulfilling, setIsFulfilling] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const loadLabState = useCallback(async () => {
    setIsLoadingInitial(true);
    setErrorMessage(null);
    try {
      const [topoRes, prodRes, invRes] = await Promise.all([
        networkApi.getTopology(),
        catalogApi.getProducts(),
        catalogApi.getInventory(),
      ]);
      setTopology(topoRes);
      setProducts(prodRes);
      setInventory(invRes);

      if (prodRes.length > 0) {
        setSelectedProductId((prev) => (prev === "" ? prodRes[0].id : prev));
      }
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "Failed to initialize 3D Route Lab.");
    } finally {
      setIsLoadingInitial(false);
    }
  }, []);

  useEffect(() => {
    void loadLabState();
  }, [loadLabState]);

  // Apply pre-filled navigation state once per navigation event
  useEffect(() => {
    if (!navState || appliedNavKeyRef.current === location.key) {
      return;
    }
    appliedNavKeyRef.current = location.key;
    if (navState.retailStoreId && isAdmin && navState.retailStoreId !== activeRetailStoreId) {
      setActiveRetailStoreId(navState.retailStoreId);
    }
    if (navState.productId) {
      setSelectedProductId(navState.productId);
    }
    if (navState.requestedQuantity && navState.requestedQuantity > 0) {
      setRequestedQty(navState.requestedQuantity);
    }
    if (navState.requestId) {
      void supplyApi
        .getRequest(navState.requestId)
        .then((req) => {
          setActiveRequest(req);
          setViewedAlgorithm(req.selected_algorithm);
          setSelectedProductId(req.product_id);
          setRequestedQty(req.requested_quantity);
          setOptimizationMode(req.optimization_mode);
          setAllowSplitOrder(req.allow_split_order);
          setIncludeReturnLeg(req.include_return_leg);
          setInspectorTab("ROUTE");
        })
        .catch((err) => {
          setErrorMessage(err instanceof ApiError ? err.detail : "Failed to load saved request.");
        });
    }
  }, [location.key, navState, isAdmin, activeRetailStoreId, setActiveRetailStoreId]);

  const nodeMap = useMemo(() => {
    const map = new Map<number, GraphNodeOut>();
    for (const node of topology.nodes) {
      map.set(node.id, node);
    }
    return map;
  }, [topology.nodes]);

  const selectedEdge = useMemo(
    () => topology.edges.find((e) => e.id === selectedEdgeId) ?? null,
    [topology.edges, selectedEdgeId]
  );

  // Live stock and pricing maps for the currently selected product across 3D wholesale nodes
  const { wholesaleStockByNodeId, wholesalePriceByNodeId, retailOnHandQty } = useMemo(() => {
    const stockMap = new Map<number, number>();
    const priceMap = new Map<number, number>();
    let branchQty: number | null = null;

    if (selectedProductId !== "") {
      for (const row of inventory) {
        if (row.product_id !== selectedProductId) {
          continue;
        }
        if (row.store_type === "WHOLESALE") {
          stockMap.set(row.node_id, row.quantity);
          priceMap.set(row.node_id, row.wholesale_unit_price);
        } else if (row.store_id === activeRetailStoreId) {
          branchQty = row.quantity;
        }
      }
    }

    return {
      wholesaleStockByNodeId: stockMap,
      wholesalePriceByNodeId: priceMap,
      retailOnHandQty: branchQty,
    };
  }, [inventory, selectedProductId, activeRetailStoreId]);

  const activeRun = useMemo(() => {
    if (!activeRequest) {
      return null;
    }
    return (
      activeRequest.search_runs.find((r) => r.algorithm === viewedAlgorithm) ??
      activeRequest.search_runs[0] ??
      null
    );
  }, [activeRequest, viewedAlgorithm]);

  const replay = useSearchReplay(activeRun, true);

  const goalNodeIds = useMemo(() => {
    const ids = new Set<number>();
    if (!activeRun || !activeRun.goal_reached || !replay.isAtEnd) {
      return ids;
    }
    for (const leg of activeRun.legs) {
      if (leg.leg_type === "PICKUP") {
        ids.add(leg.to_node_id);
      }
    }
    return ids;
  }, [activeRun, replay.isAtEnd]);

  async function handleRunSingleSearch() {
    if (!activeRetailStoreId || selectedProductId === "") {
      return;
    }
    setIsSearching(true);
    setErrorMessage(null);
    setToastMessage(null);
    try {
      const result = await supplyApi.searchRoute({
        retail_store_id: activeRetailStoreId,
        product_id: selectedProductId,
        requested_quantity: requestedQty,
        optimization_mode: optimizationMode,
        algorithm,
        allow_split_order: allowSplitOrder,
        include_return_leg: includeReturnLeg,
      });
      setActiveRequest(result);
      setViewedAlgorithm(algorithm);
      setInspectorTab("ROUTE");
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "AI search request failed.");
    } finally {
      setIsSearching(false);
    }
  }

  async function handleCompareAll() {
    if (!activeRetailStoreId || selectedProductId === "") {
      return;
    }
    setIsSearching(true);
    setErrorMessage(null);
    setToastMessage(null);
    try {
      const result = await supplyApi.compareAlgorithms({
        retail_store_id: activeRetailStoreId,
        product_id: selectedProductId,
        requested_quantity: requestedQty,
        optimization_mode: optimizationMode,
        selected_algorithm: algorithm,
        allow_split_order: allowSplitOrder,
        include_return_leg: includeReturnLeg,
      });
      setActiveRequest(result);
      setViewedAlgorithm(algorithm);
      setInspectorTab("ROUTE");
      setToastMessage(
        `Executed BFS, DFS, UCS & A* on live PostgreSQL state (${result.request_code}). Switch tabs in the panel to replay each algorithm.`
      );
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "Comparison request failed.");
    } finally {
      setIsSearching(false);
    }
  }

  function handleSelectEdge(edge: GraphEdgeOut) {
    setSelectedEdgeId(edge.id);
    setInspectorTab("ROAD");
  }

  async function handleUpdateEdge(
    edgeId: number,
    payload: { is_blocked?: boolean; traffic_multiplier?: number }
  ) {
    setIsUpdatingEdge(true);
    setErrorMessage(null);
    try {
      const updated = await networkApi.updateEdgeConditions(edgeId, payload);
      setTopology((prev) => ({
        ...prev,
        edges: prev.edges.map((e) => (e.id === updated.id ? updated : e)),
      }));
      setToastMessage(
        `Updated ${updated.road_name}: ${updated.is_blocked ? "BLOCKED" : "OPEN"} • ${updated.traffic_multiplier.toFixed(1)}x traffic. Re-run search to observe rerouting.`
      );
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "Failed to update road conditions.");
    } finally {
      setIsUpdatingEdge(false);
    }
  }

  async function handleResetConditions() {
    setIsUpdatingEdge(true);
    setErrorMessage(null);
    try {
      const res = await networkApi.resetConditions();
      const freshTopology = await networkApi.getTopology();
      setTopology(freshTopology);
      setToastMessage(res.message);
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "Failed to reset network conditions.");
    } finally {
      setIsUpdatingEdge(false);
    }
  }

  async function handleFulfill(requestId: number) {
    setIsFulfilling(true);
    setErrorMessage(null);
    try {
      const fulfilled = await supplyApi.fulfillRequest(requestId);
      const freshInventory = await catalogApi.getInventory();
      setActiveRequest(fulfilled);
      setInventory(freshInventory);
      setToastMessage(
        `Fulfilled ${fulfilled.request_code}! Retail and wholesale stock balances updated atomically in PostgreSQL.`
      );
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.detail : "Fulfillment transaction failed.");
    } finally {
      setIsFulfilling(false);
    }
  }

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Compass className="h-6 w-6 text-cyan-400" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">
              3D AI Route &amp; Search Lab
            </h1>
            {activeRetailStore ? (
              <Badge tone="cyan" className="tabular-mono">
                s₀: {activeRetailStore.code}
              </Badge>
            ) : null}
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Execute BFS, DFS, UCS, and A* live across the 3D city network with split-order routing
            and real-time road disruption simulation.
          </p>
        </div>
      </div>

      {toastMessage ? (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>{toastMessage}</span>
          </div>
          <button type="button" onClick={() => setToastMessage(null)} aria-label="Dismiss toast">
            <X className="h-4 w-4" />
          </button>
        </div>
      ) : null}

      {errorMessage ? (
        <div className="flex items-center gap-2.5 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-xs text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0 text-red-400" />
          <span>{errorMessage}</span>
        </div>
      ) : null}

      {/* Top Search Command Bar */}
      <SearchCommandBar
        products={products}
        selectedProductId={selectedProductId}
        onChangeProductId={setSelectedProductId}
        requestedQty={requestedQty}
        onChangeRequestedQty={setRequestedQty}
        optimizationMode={optimizationMode}
        onChangeOptimizationMode={setOptimizationMode}
        algorithm={algorithm}
        onChangeAlgorithm={setAlgorithm}
        allowSplitOrder={allowSplitOrder}
        onChangeAllowSplitOrder={setAllowSplitOrder}
        includeReturnLeg={includeReturnLeg}
        onChangeIncludeReturnLeg={setIncludeReturnLeg}
        retailOnHandQty={retailOnHandQty}
        isSearching={isSearching}
        onRunSearch={() => void handleRunSingleSearch()}
        onCompareAll={() => void handleCompareAll()}
      />

      {/* Main Split Workspace: 3D Digital Twin + Replay + Telemetry Drawer */}
      <div ref={viewportRef} className="grid gap-5 xl:grid-cols-12">
        {/* Center 3D Scene & Replay Scrubber */}
        <div className="space-y-3 xl:col-span-8">
          {isLoadingInitial && topology.nodes.length === 0 ? (
            <div className="flex h-[540px] items-center justify-center rounded-xl border border-slate-800 bg-slate-900/60 text-sm text-slate-400 lg:h-[600px]">
              Loading 3D urban supply network...
            </div>
          ) : (
            <SupplyNetwork3D
              topology={topology}
              activeRetailNodeId={activeRetailStore?.node_id ?? null}
              requestedQty={requestedQty}
              wholesaleStockByNodeId={wholesaleStockByNodeId}
              wholesalePriceByNodeId={wholesalePriceByNodeId}
              currentNodeId={replay.currentNodeId}
              frontierNodeIds={replay.frontierNodeIds}
              closedNodeIds={replay.closedNodeIds}
              visibleRouteLegs={replay.visibleRouteLegs}
              goalNodeIds={goalNodeIds}
              selectedEdgeId={selectedEdgeId}
              onSelectEdge={handleSelectEdge}
              isAdmin={isAdmin}
              onResetConditions={() => void handleResetConditions()}
              isResettingConditions={isUpdatingEdge}
            />
          )}

          <ReplayScrubber
            replay={replay}
            legs={activeRun?.legs ?? []}
            nodeMap={nodeMap}
          />
        </div>

        {/* Right Telemetry Inspector Drawer */}
        <div className="space-y-4 xl:col-span-4">
          <div className="grid grid-cols-2 rounded-xl border border-slate-800 bg-slate-900 p-1">
            <button
              type="button"
              onClick={() => setInspectorTab("ROUTE")}
              className={`inline-flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition-colors ${
                inspectorTab === "ROUTE"
                  ? "bg-slate-800 text-cyan-300 shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Route className="h-3.5 w-3.5" />
              Route &amp; Fulfillment
            </button>
            <button
              type="button"
              onClick={() => setInspectorTab("ROAD")}
              className={`inline-flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition-colors ${
                inspectorTab === "ROAD"
                  ? "bg-slate-800 text-amber-300 shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Road Disruption
              {selectedEdge?.is_blocked ? (
                <span className="h-2 w-2 rounded-full bg-red-500" />
              ) : null}
            </button>
          </div>

          {inspectorTab === "ROUTE" ? (
            <AllocationFulfillmentPanel
              activeRequest={activeRequest}
              activeRun={activeRun}
              onSelectRunAlgorithm={setViewedAlgorithm}
              nodeMap={nodeMap}
              isFulfilling={isFulfilling}
              onFulfill={handleFulfill}
            />
          ) : (
            <EdgeInspectorCard
              edge={selectedEdge}
              nodeMap={nodeMap}
              isAdmin={isAdmin}
              isUpdating={isUpdatingEdge}
              onUpdateEdge={handleUpdateEdge}
              onResetAll={handleResetConditions}
              onClose={() => {
                setSelectedEdgeId(null);
                setInspectorTab("ROUTE");
              }}
            />
          )}
        </div>
      </div>

      {/* Algorithm Performance Comparison Analytics & Recharts Section */}
      {activeRequest && activeRequest.search_runs.length > 0 ? (
        <AlgorithmComparisonPanel
          runs={activeRequest.search_runs}
          viewedAlgorithm={viewedAlgorithm}
          selectedAlgorithm={activeRequest.selected_algorithm}
          onReplayAlgorithm={(algo) => {
            setViewedAlgorithm(algo);
            setInspectorTab("ROUTE");
            viewportRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
          }}
        />
      ) : null}
    </div>
  );
}
