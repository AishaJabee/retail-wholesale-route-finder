"""Idempotent 3D urban supply network, catalog, inventory, and demo user seeder."""

from __future__ import annotations

import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai_engine.heuristics import haversine_km
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import GraphEdge, GraphNode, Inventory, Product, Store, User


LAT0 = 37.7700
LON0 = -122.4200
SCENE_KM_PER_UNIT = 0.50
LON_KM_SCALE = 111.32 * math.cos(math.radians(LAT0))


def _scene_to_latlon(x_coord: float, z_coord: float) -> tuple[float, float]:
    """Convert 3D digital-twin coordinates to aligned geographic lat/lon."""
    lat = LAT0 + (-z_coord) * (SCENE_KM_PER_UNIT / 111.32)
    lon = LON0 + x_coord * (SCENE_KM_PER_UNIT / LON_KM_SCALE)
    return round(lat, 6), round(lon, 6)


@dataclass(frozen=True)
class NodeSeed:
    code: str
    label: str
    node_type: str
    x: float
    y: float
    z: float
    zone: str


@dataclass(frozen=True)
class EdgeSeed:
    src: str
    dst: str
    road_name: str
    road_factor: float = 1.15
    traffic: float = 1.0
    toll: float = 0.0
    one_way: bool = False


@dataclass(frozen=True)
class StoreSeed:
    code: str
    name: str
    store_type: str
    address: str
    node_code: str
    dispatch_fee: float


# 32 urban nodes: 3 Retail + 6 Wholesale + 23 Intersections.
# Insertion order ensures DFS naturally explores the low-ID northern corridor
# while A* prunes western decoy nodes using Haversine heuristics.
NODE_SEEDS: tuple[NodeSeed, ...] = (
    # Retail Branches (3)
    NodeSeed("RET-DT", "Downtown Flagship Retail", "RETAIL", -14.0, 0.0, 2.0, "DOWNTOWN"),
    NodeSeed("RET-MID", "Midtown Express Market", "RETAIL", -1.0, 0.0, 12.0, "MIDTOWN"),
    NodeSeed("RET-NR", "Northside Corner Mart", "RETAIL", -9.0, 0.0, -12.0, "NORTH_IND"),
    # Low-ID Northern Scenic Intersections (DFS explores this winding route first)
    NodeSeed("INT-01", "Civic North Gate", "INTERSECTION", -13.0, 0.0, -3.5, "DOWNTOWN"),
    NodeSeed("INT-02", "Foundry Curve", "INTERSECTION", -12.0, 0.0, -8.0, "NORTH_IND"),
    NodeSeed("INT-03", "Rail Yard Crossing", "INTERSECTION", -4.0, 0.0, -12.5, "NORTH_IND"),
    NodeSeed("INT-04", "North Ridge Overpass", "INTERSECTION", 2.0, 0.0, -12.5, "NORTH_IND"),
    # Wholesale Warehouses (6)
    NodeSeed("WH-NORTH", "North Industrial Depot", "WHOLESALE", 8.0, 0.0, -12.0, "NORTH_IND"),
    NodeSeed("WH-WEST", "Westside Regional Wholesale", "WHOLESALE", -8.0, 0.0, 13.0, "MIDTOWN"),
    NodeSeed("WH-CENTRAL", "Central Hub Supply", "WHOLESALE", -2.0, 0.0, -1.0, "MIDTOWN"),
    NodeSeed("WH-BAY", "Bay Logistics Terminal", "WHOLESALE", 10.0, 0.0, 2.0, "HARBOR"),
    NodeSeed("WH-HARBOR", "Harbor Bulk Freight", "WHOLESALE", 15.0, 0.0, 10.0, "HARBOR"),
    NodeSeed("WH-EAST", "Eastgate Fulfillment Park", "WHOLESALE", 18.0, 0.0, -4.0, "HARBOR"),
    # Primary Arterial & Mid-City Intersections
    NodeSeed("INT-05", "Market West", "INTERSECTION", -10.0, 0.0, 1.5, "DOWNTOWN"),
    NodeSeed("INT-06", "Market Central", "INTERSECTION", -6.0, 0.0, 0.5, "MIDTOWN"),
    NodeSeed("INT-07", "Midtown Plaza", "INTERSECTION", 2.0, 0.0, 0.0, "MIDTOWN"),
    NodeSeed("INT-08", "Harbor Approach", "INTERSECTION", 6.0, 0.0, 1.5, "HARBOR"),
    # South Bypass Corridor (Reroute alternative when central arterial is blocked)
    NodeSeed("INT-09", "South Gate", "INTERSECTION", -11.0, 0.0, 7.5, "DOWNTOWN"),
    NodeSeed("INT-10", "Canal Junction", "INTERSECTION", -5.0, 0.0, 7.0, "MIDTOWN"),
    NodeSeed("INT-11", "Dockside Blvd", "INTERSECTION", 4.0, 0.0, 7.0, "HARBOR"),
    NodeSeed("INT-12", "Pier 14 Junction", "INTERSECTION", 10.0, 0.0, 8.5, "HARBOR"),
    NodeSeed("INT-13", "South Basin", "INTERSECTION", 5.0, 0.0, 12.5, "HARBOR"),
    # High-Traffic 2-Hop Congested Express Viaduct (BFS trap from RET-DT -> WH-BAY)
    NodeSeed("INT-14", "Crosstown Skyway", "INTERSECTION", -2.0, 0.6, 3.8, "MIDTOWN"),
    # Eastern & Northern Connectors
    NodeSeed("INT-15", "Bayfront North", "INTERSECTION", 10.0, 0.0, -5.0, "HARBOR"),
    NodeSeed("INT-16", "East Industrial Link", "INTERSECTION", 14.0, 0.0, -8.5, "NORTH_IND"),
    NodeSeed("INT-17", "Port Access Loop", "INTERSECTION", 15.0, 0.0, 3.5, "HARBOR"),
    NodeSeed("INT-18", "Midtown North", "INTERSECTION", 2.0, 0.0, -6.5, "MIDTOWN"),
    NodeSeed("INT-19", "West Park Circle", "INTERSECTION", -7.0, 0.0, -5.5, "MIDTOWN"),
    NodeSeed("INT-20", "Midtown South", "INTERSECTION", -4.0, 0.0, 13.0, "MIDTOWN"),
    # Western Decoy Intersections (explored by UCS, pruned eastward by A*)
    NodeSeed("INT-21", "Sunset Ave", "INTERSECTION", -17.0, 0.0, 2.0, "DOWNTOWN"),
    NodeSeed("INT-22", "Ocean Promenade", "INTERSECTION", -20.5, 0.0, 1.5, "DOWNTOWN"),
    NodeSeed("INT-23", "Cliffside Loop", "INTERSECTION", -22.5, 0.0, -2.0, "DOWNTOWN"),
)


def _bidir_edges(
    src: str,
    dst: str,
    road_name: str,
    *,
    road_factor: float = 1.12,
    traffic: float = 1.0,
    toll: float = 0.0,
) -> tuple[EdgeSeed, EdgeSeed]:
    return (
        EdgeSeed(src, dst, road_name, road_factor=road_factor, traffic=traffic, toll=toll),
        EdgeSeed(dst, src, road_name, road_factor=road_factor, traffic=traffic, toll=toll),
    )


# 64 directed edges (30 bidirectional pairs + 4 explicit one-way avenues)
EDGE_SEEDS: tuple[EdgeSeed, ...] = (
    # Northern winding DFS branch (RET-DT -> INT-01 -> INT-02 -> RET-NR -> INT-03 -> INT-04 -> WH-NORTH)
    *_bidir_edges("RET-DT", "INT-01", "Civic North Ave", road_factor=1.45, traffic=1.35),
    *_bidir_edges("INT-01", "INT-02", "Foundry Rd", road_factor=1.40, traffic=1.30),
    *_bidir_edges("INT-02", "RET-NR", "Northside Parkway", road_factor=1.35, traffic=1.25),
    *_bidir_edges("RET-NR", "INT-03", "Rail Yard Corridor", road_factor=1.40, traffic=1.30),
    *_bidir_edges("INT-03", "INT-04", "Ridge Highway", road_factor=1.35, traffic=1.25),
    *_bidir_edges("INT-04", "WH-NORTH", "Industrial Way", road_factor=1.30, traffic=1.20),
    # Optimal East-West Arterial (RET-DT -> INT-05 -> INT-06 -> WH-CENTRAL -> INT-07 -> INT-08 -> WH-BAY)
    *_bidir_edges("RET-DT", "INT-05", "Market St West", road_factor=1.06, traffic=1.0),
    *_bidir_edges("INT-05", "INT-06", "Market St Mid", road_factor=1.06, traffic=1.0),
    *_bidir_edges("INT-06", "WH-CENTRAL", "Central Hub Spur", road_factor=1.06, traffic=1.0),
    *_bidir_edges("WH-CENTRAL", "INT-07", "Midtown Arterial", road_factor=1.06, traffic=1.0),
    *_bidir_edges("INT-07", "INT-08", "Harbor Arterial", road_factor=1.06, traffic=1.0),
    *_bidir_edges("INT-08", "WH-BAY", "Bay Terminal Rd", road_factor=1.06, traffic=1.0),
    # 2-Hop Congested Skyway (BFS trap: fewest hops from RET-DT to WH-BAY at high cost + toll)
    *_bidir_edges("RET-DT", "INT-14", "Crosstown Skyway W", road_factor=2.35, traffic=2.8, toll=8.5),
    *_bidir_edges("INT-14", "WH-BAY", "Crosstown Skyway E", road_factor=2.35, traffic=2.8, toll=8.5),
    # South Bypass & Midtown / Harbor Loops
    *_bidir_edges("RET-DT", "INT-09", "South Gate Blvd", road_factor=1.18, traffic=1.10),
    *_bidir_edges("INT-09", "WH-WEST", "West Depot Pkwy", road_factor=1.15, traffic=1.05),
    *_bidir_edges("INT-09", "INT-10", "Canal Connector", road_factor=1.15, traffic=1.05),
    *_bidir_edges("INT-05", "INT-10", "Crosstown South", road_factor=1.15, traffic=1.10),
    *_bidir_edges("INT-10", "INT-06", "Plaza Link", road_factor=1.12, traffic=1.05),
    *_bidir_edges("INT-10", "INT-20", "Midtown South Ave", road_factor=1.12, traffic=1.0),
    *_bidir_edges("WH-WEST", "INT-20", "Depot Access Rd", road_factor=1.08, traffic=1.0),
    *_bidir_edges("INT-20", "RET-MID", "Midtown Market St", road_factor=1.08, traffic=1.0),
    *_bidir_edges("RET-MID", "INT-13", "South Basin Rd", road_factor=1.12, traffic=1.05),
    *_bidir_edges("INT-10", "INT-11", "Dockside West", road_factor=1.15, traffic=1.05),
    *_bidir_edges("INT-07", "INT-11", "Harbor South Link", road_factor=1.15, traffic=1.05),
    *_bidir_edges("INT-11", "INT-12", "Dockside East", road_factor=1.10, traffic=1.0),
    *_bidir_edges("INT-13", "WH-HARBOR", "Freight Harbor Way", road_factor=1.10, traffic=1.0),
    *_bidir_edges("INT-12", "WH-HARBOR", "Pier 14 Freight Rd", road_factor=1.08, traffic=1.0),
    *_bidir_edges("WH-BAY", "INT-12", "Bay-Harbor Connector", road_factor=1.10, traffic=1.0),
    # Mid-City, North & East Connectors
    *_bidir_edges("INT-01", "INT-19", "Park Circle West", road_factor=1.18, traffic=1.15),
    *_bidir_edges("INT-19", "WH-CENTRAL", "Park Circle East", road_factor=1.15, traffic=1.10),
    *_bidir_edges("INT-19", "INT-18", "Midtown North Cross", road_factor=1.15, traffic=1.10),
    *_bidir_edges("WH-CENTRAL", "INT-18", "North Hub Connector", road_factor=1.15, traffic=1.05),
    *_bidir_edges("INT-18", "INT-04", "North Ridge Link", road_factor=1.18, traffic=1.10),
    *_bidir_edges("WH-NORTH", "INT-16", "North-East Expressway", road_factor=1.15, traffic=1.05),
    *_bidir_edges("WH-NORTH", "INT-15", "Industrial South Rd", road_factor=1.15, traffic=1.10),
    *_bidir_edges("INT-15", "WH-BAY", "Bayfront Ave", road_factor=1.10, traffic=1.05),
    *_bidir_edges("INT-16", "WH-EAST", "Eastgate Blvd", road_factor=1.12, traffic=1.0),
    *_bidir_edges("WH-EAST", "INT-17", "Port Access North", road_factor=1.12, traffic=1.0),
    *_bidir_edges("INT-17", "WH-HARBOR", "Port Access South", road_factor=1.12, traffic=1.0),
    # Western Decoy Branch (short hops away from goals -> UCS expands, A* prunes)
    *_bidir_edges("RET-DT", "INT-21", "Sunset Ave W", road_factor=1.05, traffic=1.0),
    *_bidir_edges("INT-21", "INT-22", "Ocean Promenade", road_factor=1.05, traffic=1.0),
    *_bidir_edges("INT-22", "INT-23", "Cliffside Loop", road_factor=1.05, traffic=1.0),
    # 4 Intentional One-Way Avenues
    EdgeSeed("INT-08", "INT-17", "Eastbound Express (1-Way)", road_factor=1.08, traffic=1.0, one_way=True),
    EdgeSeed("INT-15", "INT-18", "Westbound Midtown (1-Way)", road_factor=1.10, traffic=1.0, one_way=True),
    EdgeSeed("INT-11", "RET-MID", "Midtown Southbound (1-Way)", road_factor=1.08, traffic=1.0, one_way=True),
    EdgeSeed("INT-05", "INT-09", "Gate Shortcut (1-Way)", road_factor=1.10, traffic=1.0, one_way=True),
)


BASELINE_EDGE_CONDITIONS: dict[tuple[str, str], tuple[float, bool]] = {
    (edge.src, edge.dst): (edge.traffic, False) for edge in EDGE_SEEDS
}


STORE_SEEDS: tuple[StoreSeed, ...] = (
    StoreSeed("RET-DT", "Downtown Flagship Mart", "RETAIL", "100 Market St, Downtown", "RET-DT", 0.0),
    StoreSeed("RET-MID", "Midtown Express Market", "RETAIL", "450 Midtown Blvd", "RET-MID", 0.0),
    StoreSeed("RET-NR", "Northside Corner Mart", "RETAIL", "88 Foundry Way, North", "RET-NR", 0.0),
    StoreSeed("WH-WEST", "Westside Regional Wholesale", "WHOLESALE", "220 Depot Pkwy", "WH-WEST", 20.0),
    StoreSeed("WH-CENTRAL", "Central Hub Supply", "WHOLESALE", "15 Central Plaza", "WH-CENTRAL", 18.0),
    StoreSeed("WH-BAY", "Bay Logistics Terminal", "WHOLESALE", "700 Bay Terminal Rd", "WH-BAY", 25.0),
    StoreSeed("WH-HARBOR", "Harbor Bulk Freight", "WHOLESALE", "910 Pier 14 Rd", "WH-HARBOR", 12.0),
    StoreSeed("WH-NORTH", "North Industrial Depot", "WHOLESALE", "510 Industrial Way", "WH-NORTH", 22.0),
    StoreSeed("WH-EAST", "Eastgate Fulfillment Park", "WHOLESALE", "800 Eastgate Blvd", "WH-EAST", 30.0),
)


# 12 products across 4 categories with (sku, name, category, unit, retail_price, default_reorder)
PRODUCT_SEEDS: tuple[tuple[str, str, str, str, float, int], ...] = (
    ("SKU-BEV-001", "Artisan Cold Brew", "Beverages", "cases", 32.0, 25),
    ("SKU-DAI-002", "Organic Oat Milk", "Dairy", "crates", 28.0, 20),
    ("SKU-PAN-003", "Extra Virgin Olive Oil", "Pantry", "cases", 54.0, 15),
    ("SKU-BEV-004", "Sparkling Mineral Water", "Beverages", "cases", 18.0, 30),
    ("SKU-DAI-005", "Greek Yogurt Multipack", "Dairy", "crates", 24.0, 20),
    ("SKU-PAN-006", "Basmati Reserve Rice 5kg", "Pantry", "bags", 22.0, 25),
    ("SKU-HOU-007", "Eco Dish Detergent", "Household", "cases", 26.0, 18),
    ("SKU-HOU-008", "Recycled Paper Towels", "Household", "bales", 30.0, 20),
    ("SKU-BEV-009", "Matcha Green Tea Cans", "Beverages", "cases", 36.0, 15),
    ("SKU-PAN-010", "Roasted Almond Butter", "Pantry", "cases", 48.0, 12),
    ("SKU-DAI-011", "Aged Cheddar Blocks", "Dairy", "crates", 42.0, 15),
    ("SKU-HOU-012", "HEPA Air Filters 4-Pack", "Household", "boxes", 64.0, 10),
)


def _initial_inventory_map() -> dict[tuple[str, str], tuple[int, int, float]]:
    """Return {(store_code, sku): (quantity, reorder_level, wholesale_unit_price)}."""
    inv: dict[tuple[str, str], tuple[int, int, float]] = {}

    # Scenario 1: Cold Brew (SKU-BEV-001) -> Showcase single-supplier divergence + LANDED_COST switch
    inv[("RET-DT", "SKU-BEV-001")] = (6, 25, 0.0)       # Critical Low Stock
    inv[("RET-MID", "SKU-BEV-001")] = (34, 25, 0.0)
    inv[("RET-NR", "SKU-BEV-001")] = (18, 25, 0.0)      # Low Stock
    inv[("WH-WEST", "SKU-BEV-001")] = (20, 10, 21.0)    # Understocked for qty=50
    inv[("WH-CENTRAL", "SKU-BEV-001")] = (0, 10, 20.0)  # Stockout -> transit node
    inv[("WH-BAY", "SKU-BEV-001")] = (120, 15, 19.5)    # Wins TRAVEL_COST
    inv[("WH-HARBOR", "SKU-BEV-001")] = (160, 15, 13.5) # Cheaper bulk -> wins LANDED_COST
    inv[("WH-NORTH", "SKU-BEV-001")] = (95, 15, 19.0)
    inv[("WH-EAST", "SKU-BEV-001")] = (70, 15, 22.0)

    # Scenario 2: Organic Oat Milk (SKU-DAI-002) -> Showcase Split-Order Restock (qty=80)
    inv[("RET-DT", "SKU-DAI-002")] = (4, 20, 0.0)       # Critical Low Stock
    inv[("RET-MID", "SKU-DAI-002")] = (12, 20, 0.0)     # Low Stock
    inv[("RET-NR", "SKU-DAI-002")] = (28, 20, 0.0)
    inv[("WH-WEST", "SKU-DAI-002")] = (30, 10, 16.0)
    inv[("WH-CENTRAL", "SKU-DAI-002")] = (35, 10, 15.5)
    inv[("WH-BAY", "SKU-DAI-002")] = (40, 10, 15.0)
    inv[("WH-HARBOR", "SKU-DAI-002")] = (25, 10, 14.5)
    inv[("WH-NORTH", "SKU-DAI-002")] = (0, 10, 17.0)
    inv[("WH-EAST", "SKU-DAI-002")] = (30, 10, 16.5)

    # Remaining 10 SKUs with realistic stock & targeted low-stock alerts
    other_skus = PRODUCT_SEEDS[2:]
    retail_stocks = [8, 28, 11, 35, 5, 22, 14, 19, 9, 16]
    wholesale_profiles = {
        "WH-WEST": (45, 0.62),
        "WH-CENTRAL": (55, 0.60),
        "WH-BAY": (90, 0.58),
        "WH-HARBOR": (110, 0.54),
        "WH-NORTH": (75, 0.59),
        "WH-EAST": (85, 0.61),
    }

    for idx, (sku, _name, _cat, _unit, retail_price, reorder) in enumerate(other_skus):
        inv[("RET-DT", sku)] = (retail_stocks[idx], reorder, 0.0)
        inv[("RET-MID", sku)] = ((retail_stocks[(idx + 3) % len(retail_stocks)]), reorder, 0.0)
        inv[("RET-NR", sku)] = ((retail_stocks[(idx + 6) % len(retail_stocks)]), reorder, 0.0)
        for w_idx, (w_code, (base_qty, price_ratio)) in enumerate(wholesale_profiles.items()):
            # Introduce realistic stockouts on rotating SKUs
            qty = 0 if (idx + w_idx) % 7 == 0 else base_qty + (idx * 5)
            unit_price = round(retail_price * price_ratio + (w_idx * 0.4), 2)
            inv[(w_code, sku)] = (qty, 10, unit_price)

    return inv


def seed_database(db: Session) -> dict[str, int]:
    """Idempotently populate nodes, edges, stores, products, inventory, and demo users."""
    nodes_by_code: dict[str, GraphNode] = {}
    for item in NODE_SEEDS:
        existing = db.scalar(select(GraphNode).where(GraphNode.code == item.code))
        if existing is None:
            lat, lon = _scene_to_latlon(item.x, item.z)
            existing = GraphNode(
                code=item.code,
                label=item.label,
                node_type=item.node_type,
                latitude=lat,
                longitude=lon,
                x_coord=item.x,
                y_coord=item.y,
                z_coord=item.z,
                zone=item.zone,
            )
            db.add(existing)
            db.flush()
        nodes_by_code[item.code] = existing

    edges_created = 0
    for edge in EDGE_SEEDS:
        src_node = nodes_by_code[edge.src]
        dst_node = nodes_by_code[edge.dst]
        existing_edge = db.scalar(
            select(GraphEdge).where(
                GraphEdge.from_node_id == src_node.id,
                GraphEdge.to_node_id == dst_node.id,
            )
        )
        if existing_edge is None:
            straight_km = haversine_km(
                src_node.latitude,
                src_node.longitude,
                dst_node.latitude,
                dst_node.longitude,
            )
            distance_km = max(0.35, round(straight_km * edge.road_factor + 0.05, 2))
            db.add(
                GraphEdge(
                    from_node_id=src_node.id,
                    to_node_id=dst_node.id,
                    road_name=edge.road_name,
                    distance_km=distance_km,
                    traffic_multiplier=edge.traffic,
                    toll_cost=edge.toll,
                    is_blocked=False,
                    is_one_way=edge.one_way,
                )
            )
            edges_created += 1
    db.flush()

    stores_by_code: dict[str, Store] = {}
    for item in STORE_SEEDS:
        existing_store = db.scalar(select(Store).where(Store.code == item.code))
        if existing_store is None:
            existing_store = Store(
                code=item.code,
                name=item.name,
                store_type=item.store_type,
                address=item.address,
                node_id=nodes_by_code[item.node_code].id,
                base_dispatch_fee=item.dispatch_fee,
                is_active=True,
            )
            db.add(existing_store)
            db.flush()
        stores_by_code[item.code] = existing_store

    products_by_sku: dict[str, Product] = {}
    for sku, name, category, unit, retail_price, reorder in PRODUCT_SEEDS:
        existing_prod = db.scalar(select(Product).where(Product.sku == sku))
        if existing_prod is None:
            existing_prod = Product(
                sku=sku,
                name=name,
                category=category,
                unit=unit,
                base_retail_price=retail_price,
                default_reorder_level=reorder,
            )
            db.add(existing_prod)
            db.flush()
        products_by_sku[sku] = existing_prod

    inventory_created = 0
    for (store_code, sku), (qty, reorder, wholesale_price) in _initial_inventory_map().items():
        store = stores_by_code[store_code]
        product = products_by_sku[sku]
        existing_inv = db.scalar(
            select(Inventory).where(
                Inventory.store_id == store.id,
                Inventory.product_id == product.id,
            )
        )
        if existing_inv is None:
            db.add(
                Inventory(
                    store_id=store.id,
                    product_id=product.id,
                    quantity=qty,
                    reorder_level=reorder,
                    wholesale_unit_price=wholesale_price,
                )
            )
            inventory_created += 1

    demo_users = (
        (
            "manager@downtown.retail",
            "Alex Rivera (Downtown Manager)",
            "RetailPass123!",
            "RETAIL_MANAGER",
            stores_by_code["RET-DT"].id,
        ),
        (
            "admin@supplytwin.io",
            "Morgan Chen (Supply Admin)",
            "AdminPass123!",
            "SUPPLY_ADMIN",
            None,
        ),
    )
    users_created = 0
    for email, full_name, raw_pwd, role, store_id in demo_users:
        existing_user = db.scalar(select(User).where(User.email == email))
        if existing_user is None:
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(raw_pwd),
                    role=role,
                    assigned_store_id=store_id,
                    is_active=True,
                )
            )
            users_created += 1

    db.commit()
    return {
        "nodes": len(nodes_by_code),
        "edges_created": edges_created,
        "stores": len(stores_by_code),
        "products": len(products_by_sku),
        "inventory_created": inventory_created,
        "users_created": users_created,
    }


def main() -> None:
    with SessionLocal() as db:
        summary = seed_database(db)
        print(f"Seed complete: {summary}")


if __name__ == "__main__":
    main()
