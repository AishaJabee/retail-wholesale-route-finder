"""Initial 9-table PostgreSQL schema with JSONB search traces and constraints.

Revision ID: 20261217_0001
Revises:
Create Date: 2026-12-17 22:30:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261217_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "graph_nodes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("node_type", sa.String(length=24), nullable=False),
        sa.Column("latitude", sa.Double(), nullable=False),
        sa.Column("longitude", sa.Double(), nullable=False),
        sa.Column("x_coord", sa.Double(), nullable=False),
        sa.Column("y_coord", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("z_coord", sa.Double(), nullable=False),
        sa.Column("zone", sa.String(length=64), nullable=False),
        sa.CheckConstraint(
            "node_type IN ('INTERSECTION', 'RETAIL', 'WHOLESALE')",
            name="ck_graph_nodes_type",
        ),
        sa.UniqueConstraint("code", name="uq_graph_nodes_code"),
    )

    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sku", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("base_retail_price", sa.Double(), nullable=False),
        sa.Column("default_reorder_level", sa.Integer(), nullable=False, server_default=sa.text("25")),
        sa.CheckConstraint("base_retail_price >= 0.0", name="ck_products_price_nonneg"),
        sa.CheckConstraint("default_reorder_level >= 0", name="ck_products_reorder_nonneg"),
        sa.UniqueConstraint("sku", name="uq_products_sku"),
    )

    op.create_table(
        "graph_edges",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "from_node_id",
            sa.Integer(),
            sa.ForeignKey("graph_nodes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "to_node_id",
            sa.Integer(),
            sa.ForeignKey("graph_nodes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("road_name", sa.String(length=120), nullable=False),
        sa.Column("distance_km", sa.Double(), nullable=False),
        sa.Column("traffic_multiplier", sa.Double(), nullable=False, server_default=sa.text("1.0")),
        sa.Column("toll_cost", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("is_blocked", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("is_one_way", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.CheckConstraint("distance_km > 0", name="ck_graph_edges_distance_pos"),
        sa.CheckConstraint("traffic_multiplier >= 1.0", name="ck_graph_edges_traffic_min"),
        sa.CheckConstraint("toll_cost >= 0.0", name="ck_graph_edges_toll_nonneg"),
        sa.CheckConstraint("from_node_id <> to_node_id", name="ck_graph_edges_no_self_loop"),
        sa.UniqueConstraint("from_node_id", "to_node_id", name="uq_graph_edges_from_to"),
    )
    op.create_index("ix_graph_edges_from_node_id", "graph_edges", ["from_node_id"])
    op.create_index("ix_graph_edges_to_node_id", "graph_edges", ["to_node_id"])

    op.create_table(
        "stores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("store_type", sa.String(length=24), nullable=False),
        sa.Column("address", sa.String(length=255), nullable=False),
        sa.Column("node_id", sa.Integer(), sa.ForeignKey("graph_nodes.id"), nullable=False),
        sa.Column("base_dispatch_fee", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.CheckConstraint("store_type IN ('RETAIL', 'WHOLESALE')", name="ck_stores_type"),
        sa.CheckConstraint("base_dispatch_fee >= 0.0", name="ck_stores_dispatch_nonneg"),
        sa.UniqueConstraint("code", name="uq_stores_code"),
        sa.UniqueConstraint("node_id", name="uq_stores_node_id"),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column(
            "assigned_store_id",
            sa.Integer(),
            sa.ForeignKey("stores.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.CheckConstraint("role IN ('RETAIL_MANAGER', 'SUPPLY_ADMIN')", name="ck_users_role"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "inventory",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("reorder_level", sa.Integer(), nullable=False, server_default=sa.text("20")),
        sa.Column("wholesale_unit_price", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.CheckConstraint("quantity >= 0", name="ck_inventory_qty_nonneg"),
        sa.CheckConstraint("reorder_level >= 0", name="ck_inventory_reorder_nonneg"),
        sa.CheckConstraint("wholesale_unit_price >= 0.0", name="ck_inventory_price_nonneg"),
        sa.UniqueConstraint("store_id", "product_id", name="uq_inventory_store_product"),
    )

    op.create_table(
        "supply_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_code", sa.String(length=36), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("retail_store_id", sa.Integer(), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("requested_quantity", sa.Integer(), nullable=False),
        sa.Column("allow_split_order", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("include_return_leg", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("is_split_order", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("optimization_mode", sa.String(length=24), nullable=False),
        sa.Column("selected_algorithm", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column("fulfilled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("requested_quantity > 0", name="ck_supply_requests_qty_pos"),
        sa.CheckConstraint(
            "optimization_mode IN ('TRAVEL_COST', 'LANDED_COST')",
            name="ck_supply_requests_opt_mode",
        ),
        sa.CheckConstraint(
            "selected_algorithm IN ('BFS', 'DFS', 'UCS', 'ASTAR')",
            name="ck_supply_requests_algorithm",
        ),
        sa.CheckConstraint(
            "status IN ('ROUTED', 'FULFILLED', 'CANCELLED')",
            name="ck_supply_requests_status",
        ),
        sa.UniqueConstraint("request_code", name="uq_supply_requests_code"),
    )

    op.create_table(
        "search_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "request_id",
            sa.Integer(),
            sa.ForeignKey("supply_requests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("algorithm", sa.String(length=16), nullable=False),
        sa.Column("optimization_mode", sa.String(length=24), nullable=False),
        sa.Column("goal_reached", sa.Boolean(), nullable=False),
        sa.Column("failure_reason", sa.String(length=64), nullable=True),
        sa.Column("is_split_result", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("total_hop_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("total_distance_km", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("total_travel_cost", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("total_procurement_cost", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("total_landed_cost", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("total_nodes_expanded", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("max_frontier_size", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("execution_time_ms", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.CheckConstraint(
            "algorithm IN ('BFS', 'DFS', 'UCS', 'ASTAR')",
            name="ck_search_runs_algorithm",
        ),
    )
    op.create_index("ix_search_runs_request_id", "search_runs", ["request_id"])

    op.create_table(
        "search_run_legs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "search_run_id",
            sa.Integer(),
            sa.ForeignKey("search_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("leg_order", sa.Integer(), nullable=False),
        sa.Column("leg_type", sa.String(length=16), nullable=False),
        sa.Column("from_node_id", sa.Integer(), sa.ForeignKey("graph_nodes.id"), nullable=False),
        sa.Column("to_node_id", sa.Integer(), sa.ForeignKey("graph_nodes.id"), nullable=False),
        sa.Column("wholesale_store_id", sa.Integer(), sa.ForeignKey("stores.id"), nullable=True),
        sa.Column("allocated_quantity", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("unit_price", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("dispatch_fee", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("leg_distance_km", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("leg_travel_cost", sa.Double(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("nodes_expanded", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "path_node_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "path_edge_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "visited_order_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "frontier_snapshots_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.CheckConstraint("leg_order >= 1", name="ck_search_run_legs_order_pos"),
        sa.CheckConstraint("leg_type IN ('PICKUP', 'RETURN')", name="ck_search_run_legs_type"),
        sa.CheckConstraint("allocated_quantity >= 0", name="ck_search_run_legs_alloc_nonneg"),
        sa.UniqueConstraint("search_run_id", "leg_order", name="uq_search_run_legs_run_order"),
    )
    op.create_index("ix_search_run_legs_search_run_id", "search_run_legs", ["search_run_id"])


def downgrade() -> None:
    op.drop_index("ix_search_run_legs_search_run_id", table_name="search_run_legs")
    op.drop_table("search_run_legs")
    op.drop_index("ix_search_runs_request_id", table_name="search_runs")
    op.drop_table("search_runs")
    op.drop_table("supply_requests")
    op.drop_table("inventory")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    op.drop_table("stores")
    op.drop_index("ix_graph_edges_to_node_id", table_name="graph_edges")
    op.drop_index("ix_graph_edges_from_node_id", table_name="graph_edges")
    op.drop_table("graph_edges")
    op.drop_table("products")
    op.drop_table("graph_nodes")
