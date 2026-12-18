"""Repository for persisting and querying supply requests, runs, and leg traces."""

from __future__ import annotations

import uuid
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.ai_engine.models import SearchResult
from app.models import SearchRun, SearchRunLeg, SupplyRequest


class SupplyRequestRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_with_search_runs(
        self,
        *,
        created_by_user_id: int,
        retail_store_id: int,
        product_id: int,
        requested_quantity: int,
        allow_split_order: bool,
        include_return_leg: bool,
        optimization_mode: str,
        selected_algorithm: str,
        results: Iterable[SearchResult],
    ) -> SupplyRequest:
        result_list = list(results)
        selected_result = next(
            (r for r in result_list if r.algorithm.value == selected_algorithm),
            result_list[0] if result_list else None,
        )

        request_code = f"REQ-{uuid.uuid4().hex[:10].upper()}"
        status = "ROUTED" if (selected_result and selected_result.goal_reached) else "CANCELLED"
        supply_request = SupplyRequest(
            request_code=request_code,
            created_by_user_id=created_by_user_id,
            retail_store_id=retail_store_id,
            product_id=product_id,
            requested_quantity=requested_quantity,
            allow_split_order=allow_split_order,
            include_return_leg=include_return_leg,
            is_split_order=bool(selected_result and selected_result.is_split_order),
            optimization_mode=optimization_mode,
            selected_algorithm=selected_algorithm,
            status=status,
        )
        self.db.add(supply_request)
        self.db.flush()

        for res in result_list:
            run_row = SearchRun(
                request_id=supply_request.id,
                algorithm=res.algorithm.value,
                optimization_mode=res.optimization_mode.value,
                goal_reached=res.goal_reached,
                failure_reason=res.failure_reason,
                is_split_result=res.is_split_order,
                total_hop_count=res.hop_count,
                total_distance_km=res.route_distance_km,
                total_travel_cost=res.route_travel_cost,
                total_procurement_cost=res.procurement_cost,
                total_landed_cost=res.total_landed_cost,
                total_nodes_expanded=res.nodes_expanded,
                max_frontier_size=res.max_frontier_size,
                execution_time_ms=res.execution_time_ms,
            )
            self.db.add(run_row)
            self.db.flush()

            for leg in res.legs:
                to_node = leg.to_node_id if leg.to_node_id is not None else leg.from_node_id
                self.db.add(
                    SearchRunLeg(
                        search_run_id=run_row.id,
                        leg_order=leg.leg_order,
                        leg_type=leg.leg_type.value,
                        from_node_id=leg.from_node_id,
                        to_node_id=to_node,
                        wholesale_store_id=leg.wholesale_store_id,
                        allocated_quantity=leg.allocated_quantity,
                        unit_price=leg.unit_price,
                        dispatch_fee=leg.dispatch_fee,
                        leg_distance_km=leg.leg_distance_km,
                        leg_travel_cost=leg.leg_travel_cost,
                        nodes_expanded=leg.nodes_expanded,
                        path_node_ids_json=list(leg.path_node_ids),
                        path_edge_ids_json=list(leg.path_edge_ids),
                        visited_order_json=list(leg.trace.visited_order),
                        frontier_snapshots_json=[snap.to_dict() for snap in leg.trace.frontier_snapshots],
                    )
                )

        self.db.commit()
        return self.get_by_id(supply_request.id) or supply_request

    def list_requests(
        self,
        *,
        retail_store_id: int | None = None,
        limit: int = 50,
    ) -> list[SupplyRequest]:
        stmt = (
            select(SupplyRequest)
            .options(
                joinedload(SupplyRequest.retail_store),
                joinedload(SupplyRequest.product),
                joinedload(SupplyRequest.created_by),
                joinedload(SupplyRequest.search_runs).joinedload(SearchRun.legs),
            )
            .order_by(SupplyRequest.created_at.desc(), SupplyRequest.id.desc())
            .limit(limit)
        )
        if retail_store_id is not None:
            stmt = stmt.where(SupplyRequest.retail_store_id == retail_store_id)
        return list(self.db.scalars(stmt).unique().all())

    def get_by_id(self, request_id: int) -> SupplyRequest | None:
        stmt = (
            select(SupplyRequest)
            .options(
                joinedload(SupplyRequest.retail_store),
                joinedload(SupplyRequest.product),
                joinedload(SupplyRequest.created_by),
                joinedload(SupplyRequest.search_runs).joinedload(SearchRun.legs),
            )
            .where(SupplyRequest.id == request_id)
        )
        return self.db.scalars(stmt).unique().one_or_none()
