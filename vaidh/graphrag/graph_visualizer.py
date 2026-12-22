"""Lightweight zero-extra-dependency visualization for the public VAIDH knowledge graph.

Uses NetworkX spring_layout + pure SVG export + Pillow PNG rendering (no matplotlib required).
Strictly displays ONLY public legal entities (cases, statutes, statutory sections, courts).
"""

from __future__ import annotations

import html
import math
from pathlib import Path

import networkx as nx
from PIL import Image, ImageDraw, ImageFont

from vaidh.graphrag.knowledge_graph import LegalKnowledgeGraph
from vaidh.utils.paths import assert_not_inside_data_root

_DISPLAY_TYPES = ("LegalCase", "Statute", "StatutorySection", "Court")
_STYLE_MAP = {
    "LegalCase": ("#1f4e78", "circle", 24),
    "Statute": ("#8b1e24", "square", 26),
    "StatutorySection": ("#d97706", "diamond", 20),
    "Court": ("#2f855a", "triangle", 22),
}
_EDGE_COLORS = {
    "CASE_CITES_CASE": "#2b6cb0",
    "CASE_APPLIES_SECTION": "#d97706",
    "CASE_INTERPRETS_STATUTE": "#9b2c2c",
    "STATUTE_CONTAINS_SECTION": "#744210",
    "CASE_DECIDED_BY_COURT": "#2f855a",
}


def _short_label(node_id: str, data: dict[str, object]) -> str:
    name = str(data.get("canonical_name") or node_id)
    ntype = str(data.get("entity_type") or "")
    if ntype == "LegalCase":
        if "Saw Pipes" in name and "Gujarat" in name:
            return "State of Gujarat v. Saw Pipes (2023)"
        if "Saw Pipes" in name:
            return "ONGC v. Saw Pipes (2003)"
        short = name.split(" vs ")[0].replace("M/S. ", "").replace("Major (Retd.) ", "")
        short = short.replace("National Insurance Co. Ltd", "Nat. Insurance")
        short = short.replace("Bharat Sanchar Nigam Limited", "BSNL")
        return short[:26]
    if ntype == "Statute":
        if "Contract" in name:
            return "Contract Act 1872"
        if "Arbitration" in name:
            return "Arbitration Act 1996"
        if "Limitation" in name:
            return "Limitation Act 1963"
    if ntype == "StatutorySection":
        return name.replace(" (Contract Act)", " (ICA)").replace(" (Arbitration Act)", " (ACA)").replace(" (Limitation Act)", " (LA)")
    return name[:22]


def _load_font(size: int) -> ImageFont.ImageFont:
    for candidate in (
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
    ):
        if Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _draw_arrow(
    draw: ImageDraw.ImageDraw,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str,
    width: int = 2,
) -> None:
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 1:
        return
    ux, uy = dx / dist, dy / dist
    # Pull arrow tip back so it stops at the node boundary
    sx, sy = x1 + ux * 24, y1 + uy * 24
    ex, ey = x2 - ux * 28, y2 - uy * 28
    draw.line([(sx, sy), (ex, ey)], fill=color, width=width)
    # Arrowhead
    ah = 10
    aw = 5
    px, py = -uy, ux
    tip = (ex, ey)
    left = (ex - ux * ah + px * aw, ey - uy * ah + py * aw)
    right = (ex - ux * ah - px * aw, ey - uy * ah - py * aw)
    draw.polygon([tip, left, right], fill=color)


def render_graph_png(
    kg: LegalKnowledgeGraph,
    output_path: str | Path,
) -> Path:
    """Render both a crisp Pillow PNG and sibling SVG showing the public knowledge graph."""
    target = assert_not_inside_data_root(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    svg_target = target.with_suffix(".svg")

    keep_nodes = [
        n for n, d in kg.graph.nodes(data=True) if d.get("entity_type") in _DISPLAY_TYPES
    ]
    sub = nx.DiGraph()
    for n in keep_nodes:
        sub.add_node(n, **kg.graph.nodes[n])
    for u, v, data in kg.graph.edges(data=True):
        rt = str(data.get("relation_type"))
        if u in sub and v in sub and rt in _EDGE_COLORS and not sub.has_edge(u, v):
            sub.add_edge(u, v, relation_type=rt)

    width, height = 1600, 1080
    pad_x, pad_y = 140, 130
    pos = nx.spring_layout(sub, seed=42, k=1.55, iterations=180)
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    def to_xy(n: str) -> tuple[float, float]:
        nx_x, nx_y = pos[n]
        x = pad_x + (nx_x - min_x) / max(max_x - min_x, 1e-6) * (width - 2 * pad_x - 210) + 210
        y = pad_y + (nx_y - min_y) / max(max_y - min_y, 1e-6) * (height - 2 * pad_y)
        return x, y

    coords = {n: to_xy(n) for n in sub.nodes()}

    # 1. Pillow PNG
    img = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(img)
    title_font = _load_font(26)
    label_font = _load_font(14)
    legend_font = _load_font(14)

    draw.text(
        (36, 24),
        "VAIDH Public Legal Knowledge Graph (13 Public Records — Zero Private Client Data)",
        fill="#111827",
        font=title_font,
    )

    for u, v, d in sub.edges(data=True):
        rt = str(d.get("relation_type"))
        _draw_arrow(draw, *coords[u], *coords[v], color=_EDGE_COLORS.get(rt, "#6b7280"), width=2)

    for n, d in sub.nodes(data=True):
        etype = str(d.get("entity_type"))
        color, shape, r = _STYLE_MAP.get(etype, ("#4b5563", "circle", 18))
        x, y = coords[n]
        if shape == "circle":
            draw.ellipse([x - r, y - r, x + r, y + r], fill=color, outline="white", width=3)
        elif shape == "square":
            draw.rectangle([x - r, y - r, x + r, y + r], fill=color, outline="white", width=3)
        elif shape == "diamond":
            draw.polygon([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], fill=color, outline="white")
        else:  # triangle
            draw.polygon([(x, y - r), (x + r, y + r), (x - r, y + r)], fill=color, outline="white")

    for n, d in sub.nodes(data=True):
        x, y = coords[n]
        lbl = _short_label(n, d)
        bbox = draw.textbbox((0, 0), lbl, font=label_font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        lx, ly = x - tw / 2, y + 26
        draw.rectangle([lx - 4, ly - 2, lx + tw + 4, ly + th + 2], fill="#ffffff", outline="#e5e7eb")
        draw.text((lx, ly), lbl, fill="#111827", font=label_font)

    # Legend box
    draw.rectangle([28, 84, 295, 392], fill="#f9fafb", outline="#d1d5db", width=2)
    ly = 98
    draw.text((42, ly), "Node Types", fill="#111827", font=legend_font)
    ly += 24
    for etype, (color, _, _) in _STYLE_MAP.items():
        draw.rectangle([42, ly + 2, 58, ly + 18], fill=color)
        draw.text((68, ly), etype, fill="#1f2937", font=legend_font)
        ly += 24
    ly += 10
    draw.text((42, ly), "Relationships", fill="#111827", font=legend_font)
    ly += 24
    for rt, color in _EDGE_COLORS.items():
        draw.line([(42, ly + 9), (62, ly + 9)], fill=color, width=3)
        draw.text((68, ly), rt, fill="#1f2937", font=legend_font)
        ly += 24

    img.save(target, format="PNG")

    # 2. Vector SVG sibling (ideal for crisp embedding in Streamlit or report)
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<defs><marker id="arr" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">'
        '<path d="M0,0 L0,6 L8,3 z" fill="#4b5563"/></marker></defs>',
        '<text x="36" y="48" font-family="Segoe UI, Arial" font-size="24" font-weight="bold" fill="#111827">'
        'VAIDH Public Legal Knowledge Graph (13 Public Records - Zero Private Client Data)</text>',
    ]
    for u, v, d in sub.edges(data=True):
        rt = str(d.get("relation_type"))
        x1, y1 = coords[u]
        x2, y2 = coords[v]
        svg_parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{_EDGE_COLORS.get(rt, "#6b7280")}" stroke-width="2" stroke-opacity="0.75" marker-end="url(#arr)"/>'
        )
    for n, d in sub.nodes(data=True):
        etype = str(d.get("entity_type"))
        color, shape, r = _STYLE_MAP.get(etype, ("#4b5563", "circle", 18))
        x, y = coords[n]
        lbl = html.escape(_short_label(n, d))
        if shape == "square":
            svg_parts.append(f'<rect x="{x-r:.1f}" y="{y-r:.1f}" width="{2*r}" height="{2*r}" fill="{color}" stroke="#fff" stroke-width="2"/>')
        elif shape == "diamond":
            svg_parts.append(f'<polygon points="{x:.1f},{y-r:.1f} {x+r:.1f},{y:.1f} {x:.1f},{y+r:.1f} {x-r:.1f},{y:.1f}" fill="{color}" stroke="#fff" stroke-width="2"/>')
        elif shape == "triangle":
            svg_parts.append(f'<polygon points="{x:.1f},{y-r:.1f} {x+r:.1f},{y+r:.1f} {x-r:.1f},{y+r:.1f}" fill="{color}" stroke="#fff" stroke-width="2"/>')
        else:
            svg_parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}" stroke="#fff" stroke-width="2"/>')
        svg_parts.append(
            f'<text x="{x:.1f}" y="{y+r+18:.1f}" text-anchor="middle" font-family="Segoe UI, Arial" '
            f'font-size="13" font-weight="bold" fill="#111827">{lbl}</text>'
        )
    svg_parts.append("</svg>")
    svg_target.write_text("\n".join(svg_parts), encoding="utf-8")
    return target
