from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

import pandas as pd
import random
from dash import Dash, dcc, html, Input, Output, dash_table
import plotly.graph_objects as go


def resolve_clean_csv_path() -> Optional[Path]:
    candidates = [
        Path("jumia_products_clean.csv"),
        Path(__file__).resolve().parent / "jumia_products_clean.csv",
        Path(__file__).resolve().parent.parent / "jumia_products_clean.csv",
        Path("Projet") / "jumia_products_clean.csv",
    ]
    for p in candidates:
        try:
            if p.exists():
                return p
        except Exception:
            continue
    return None


def load_rows() -> Tuple[List[Dict[str, Any]], List[str]]:
    path = resolve_clean_csv_path()
    rows: List[Dict[str, Any]] = []
    if path is None:
        return rows, []
    df = pd.read_csv(path, encoding="utf-8-sig")
    for _, r in df.iterrows():
        rows.append({
            "category": r.get("Category") or "Unknown",
            "name": r.get("Product Name") or "",
            "price": r.get("Price (DH)"),
            "url": r.get("Product URL") or "",
        })
    cats = sorted({(r.get("category") or "Unknown") for r in rows})
    return rows, cats


def filter_rows(rows: List[Dict[str, Any]], price_range: Tuple[float, float], category: str, name_query: str) -> List[Dict[str, Any]]:
    name_q = (name_query or "").strip().lower()
    lo, hi = price_range
    out = []
    for r in rows:
        p = r.get("price")
        if p is None:
            continue
        if p < lo or p > hi:
            continue
        if category and category != "All" and r.get("category") != category:
            continue
        if name_q and name_q not in (r.get("name") or "").lower():
            continue
        out.append(r)
    return out


def price_to_band(p: float) -> str:
    if p < 1000:
        return "0–1k"
    elif p < 2000:
        return "1k–2k"
    elif p < 3000:
        return "2k–3k"
    elif p < 6000:
        return "3k–6k"
    elif p <= 10000:
        return "6k–10k"
    else:
        return ">10k"


def fig_scatter(rows: List[Dict[str, Any]]) -> go.Figure:
    # Build banded traces for clearer segmentation
    band_colors = {"0–1k": "#1f77b4", "1k–2k": "#ff7f0e", "2k–3k": "#2ca02c", "3k–6k": "#9467bd", "6k–10k": "#8c564b", ">10k": "#d62728"}
    bands = {b: {"x": [], "y": []} for b in band_colors.keys()}
    for i, r in enumerate(rows):
        p = r.get("price")
        if p is None:
            continue
        b = price_to_band(float(p))
        bands[b]["x"].append(i)
        bands[b]["y"].append(float(p))
    fig = go.Figure()
    for b, pts in bands.items():
        if not pts["x"]:
            continue
        fig.add_trace(go.Scattergl(
            x=pts["x"], y=pts["y"], mode="markers",
            name=b, marker=dict(color=band_colors[b], size=6)
        ))
    fig.update_layout(title="Product Prices by Band", xaxis_title="Product Index", yaxis_title="Price (DH)", plot_bgcolor="#F5F6FA")
    return fig


def fig_hist(rows: List[Dict[str, Any]]) -> go.Figure:
    # Overlay histograms per band for distribution insight
    band_colors = {"0–1k": "#1f77b4", "1k–2k": "#ff7f0e", "2k–3k": "#2ca02c", "3k–6k": "#9467bd", "6k–10k": "#8c564b", ">10k": "#d62728"}
    prices_by_band = {b: [] for b in band_colors.keys()}
    for r in rows:
        p = r.get("price")
        if p is None:
            continue
        b = price_to_band(float(p))
        prices_by_band[b].append(float(p))
    fig = go.Figure()
    for b, vals in prices_by_band.items():
        if not vals:
            continue
        fig.add_trace(go.Histogram(x=vals, nbinsx=50, name=b, marker_color=band_colors[b], opacity=0.65))
    fig.update_layout(title="Price Distribution by Band", xaxis_title="Price (DH)", yaxis_title="Count", plot_bgcolor="#F5F6FA", barmode="overlay")
    return fig


def kmeans(points: List[Tuple[float, float]], k: int, max_iter: int = 50) -> Tuple[List[int], List[Tuple[float, float]]]:
    if not points or k <= 0:
        return [], []
    rng = random.Random(123)
    centers = [points[rng.randrange(0, len(points))] for _ in range(k)]
    labels = [0] * len(points)
    for _ in range(max_iter):
        changed = False
        for i, p in enumerate(points):
            ci = min(range(k), key=lambda j: (p[0] - centers[j][0]) ** 2 + (p[1] - centers[j][1]) ** 2)
            if ci != labels[i]:
                labels[i] = ci
                changed = True
        new_centers: List[Tuple[float, float]] = []
        for j in range(k):
            cluster_pts = [points[i] for i, lab in enumerate(labels) if lab == j]
            if cluster_pts:
                sx = sum(p[0] for p in cluster_pts) / len(cluster_pts)
                sy = sum(p[1] for p in cluster_pts) / len(cluster_pts)
                new_centers.append((sx, sy))
            else:
                new_centers.append(points[rng.randrange(0, len(points))])
        centers = new_centers
        if not changed:
            break
    return labels, centers


def fig_clusters(rows: List[Dict[str, Any]]) -> go.Figure:
    valid = [(float(r.get("price")), len((r.get("name") or "").strip())) for r in rows if r.get("price") is not None]
    if not valid:
        return go.Figure()
    px = [p for p, _ in valid]
    py = [q for _, q in valid]
    mx = sum(px) / len(px)
    sx = (sum((v - mx) ** 2 for v in px) / len(px)) ** 0.5 or 1.0
    my = sum(py) / len(py)
    sy = (sum((v - my) ** 2 for v in py) / len(py)) ** 0.5 or 1.0
    points = [((p - mx) / sx, (q - my) / sy) for p, q in valid]
    k = max(2, min(6, int(len(points) ** 0.5)))
    labels, centers = kmeans(points, k)
    colors = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b", "#d62728"]
    fig = go.Figure()
    for j in range(k):
        xs = [px[i] for i, lab in enumerate(labels) if lab == j]
        ys = [py[i] for i, lab in enumerate(labels) if lab == j]
        if not xs:
            continue
        fig.add_trace(go.Scattergl(x=xs, y=ys, mode="markers", name=f"Cluster {j+1}", marker=dict(color=colors[j % len(colors)], size=6)))
    cx = [mx + c[0] * sx for c in centers]
    cy = [my + c[1] * sy for c in centers]
    fig.add_trace(go.Scatter(x=cx, y=cy, mode="markers", name="Centroids", marker=dict(color="#000000", size=10, symbol="x")))
    fig.update_layout(title="Clustering des produits (Prix vs Longueur du nom)", xaxis_title="Prix (DH)", yaxis_title="Longueur du nom", plot_bgcolor="#F5F6FA")
    return fig


def sample_rows(rows: List[Dict[str, Any]], max_points: int = 800, bins: int = 40) -> List[Dict[str, Any]]:
    valid = [r for r in rows if r.get("price") is not None]
    n = len(valid)
    if n <= max_points:
        return valid
    prices = [r["price"] for r in valid]
    lo = min(prices)
    hi = max(prices)
    if hi <= lo:
        return random.sample(valid, max_points)
    bin_width = (hi - lo) / bins if bins > 0 else (hi - lo)
    buckets: List[List[Dict[str, Any]]] = [[] for _ in range(bins if bins > 0 else 1)]
    for r in valid:
        idx = int((r["price"] - lo) / bin_width) if bin_width > 0 else 0
        if idx >= len(buckets):
            idx = len(buckets) - 1
        buckets[idx].append(r)
    target_per_bin = max(1, max_points // len(buckets))
    rng = random.Random(42)
    out: List[Dict[str, Any]] = []
    for b in buckets:
        if len(b) <= target_per_bin:
            out.extend(b)
        else:
            out.extend(rng.sample(b, target_per_bin))
    if len(out) < max_points:
        remaining = [r for r in valid if r not in out]
        need = max_points - len(out)
        if remaining:
            out.extend(rng.sample(remaining, min(need, len(remaining))))
    # Ensure extremes included
    try:
        min_row = min(valid, key=lambda r: r["price"])  # type: ignore
        max_row = max(valid, key=lambda r: r["price"])  # type: ignore
        if min_row not in out:
            out.append(min_row)
        if max_row not in out:
            out.append(max_row)
    except Exception:
        pass
    return out


def make_app() -> Dash:
    rows, cats = load_rows()
    app = Dash(__name__)
    app.title = "Jumia Price Dashboard"

    prices = [r.get("price") for r in rows if r.get("price") is not None]
    min_price = float(min(prices)) if prices else 0.0
    max_price = float(max(prices)) if prices else 1000.0
    categories = ["All"] + cats

    app.layout = html.Div([
        html.H2("Interactive Price Dashboard", style={"color": "#37474F"}),
        html.Div([
            html.Div([
                html.Label("Price Range"),
                dcc.RangeSlider(min=min_price, max=max_price, value=[min_price, max_price], step=1, id="price-range", updatemode="mouseup"),
                html.Div(id="price-range-label", style={"marginTop": "8px", "color": "#555"}),
            ], style={"flex": "2", "padding": "8px", "background": "#FAFAFA", "borderRadius": "8px"}),
            html.Div([
                html.Label("Category"),
                dcc.RadioItems(options=[{"label": c, "value": c} for c in categories], value="All", id="category-radio", style={"display": "flex", "flexDirection": "column", "gap": "6px"}),
            ], style={"flex": "1", "padding": "8px", "background": "#FAFAFA", "borderRadius": "8px"}),
            html.Div([
                html.Label("Search name"),
                dcc.Input(id="name-query", type="text", placeholder="Type to filter...", style={"width": "100%"}),
            ], style={"flex": "1", "padding": "8px", "background": "#FAFAFA", "borderRadius": "8px"}),
        ], style={"display": "flex", "gap": "12px", "marginBottom": "16px"}),

        html.Div([
            dcc.Graph(id="scatter"),
            dcc.Graph(id="hist"),
        ], style={"display": "grid", "gridTemplateColumns": "2fr 1fr", "gap": "12px"}),

        dcc.Graph(id="cluster"),

        dcc.Graph(id="pie"),
        html.Div(id="stats-card", style={"marginTop": "16px", "padding": "12px", "background": "#E8F5E9", "borderRadius": "8px", "fontFamily": "Arial"}),

        html.H3("Products", style={"color": "#37474F"}),
        dash_table.DataTable(
            id="products-table",
            columns=[
                {"name": "category", "id": "category"},
                {"name": "name", "id": "name"},
                {"name": "price", "id": "price"},
                {"name": "url", "id": "url"},
            ],
            page_size=20,
            sort_action="native",
            style_table={"overflowX": "auto"},
        ),
    ], style={"padding": "16px", "fontFamily": "Arial, sans-serif", "background": "#FFFFFF"})

    @app.callback(
        Output("price-range-label", "children"),
        Output("scatter", "figure"),
        Output("hist", "figure"),
        Output("cluster", "figure"),
        Output("stats-card", "children"),
        Output("products-table", "data"),
        Output("pie", "figure"),
        Input("price-range", "value"),
        Input("category-radio", "value"),
        Input("name-query", "value"),
    )
    def update(price_range, category_value, name_query):
        pr = tuple(price_range or [min_price, max_price])
        filtered = filter_rows(rows, pr, category_value or "All", name_query or "")
        sampled = sample_rows(filtered, max_points=800, bins=40)
        scatter_fig = fig_scatter(sampled)
        hist_fig = fig_hist(sampled)
        cluster_fig = fig_clusters(sampled)

        total = len(rows)
        shown = len(filtered)
        avg = (sum(r.get("price") for r in filtered) / shown) if shown else 0
        cheapest = min([r.get("price") for r in filtered]) if shown else 0
        expensive = max([r.get("price") for r in filtered]) if shown else 0
        stats = f"Total {total} | Shown {shown} | Range {pr[0]:.0f}–{pr[1]:.0f} DH | Avg {avg:.0f} DH | Min {cheapest:.0f} | Max {expensive:.0f} | Category {category_value}"
        table_data = [{"category": r.get("category"), "name": r.get("name"), "price": r.get("price"), "url": r.get("url")} for r in filtered[:200]]

        # Pie chart showing clusters (fixed bands)
        from collections import Counter
        cluster_counts = Counter([price_to_band(float(r.get("price"))) for r in filtered if r.get("price") is not None])
        if cluster_counts:
            pie_fig = go.Figure(go.Pie(labels=list(cluster_counts.keys()), values=list(cluster_counts.values()), hole=0.4))
            pie_fig.update_layout(title="Products by Price Band (Clusters)", plot_bgcolor="#F5F6FA")
        else:
            pie_fig = go.Figure(go.Pie(labels=["No data"], values=[1]))
            pie_fig.update_layout(title="Products by Price Band (Clusters)", plot_bgcolor="#F5F6FA")

        return f"{pr[0]:.0f} – {pr[1]:.0f} DH", scatter_fig, hist_fig, cluster_fig, stats, table_data, pie_fig

    return app


if __name__ == "__main__":
    app = make_app()
    app.run(host="127.0.0.1", port=8050, debug=False)
