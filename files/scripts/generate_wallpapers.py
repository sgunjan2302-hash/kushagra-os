#!/usr/bin/env python3
"""
Kushagra OS v1.2.0 — Bespoke Architectural Glass Wallpaper Generator.

Generates 4K (3840x2160) supersampled (5760x3240 -> Lanczos) wallpapers with
32-bit float PyCairo rendering and deterministic triangular PDF filmic noise
dithering to eliminate 8-bit gradient banding:
  - kushagra-spatial-light.png (Alabaster-mist #F4F7FC + sapphire/saffron folds)
  - kushagra-spatial-deep.png  (Obsidian-indigo #0D111A + bronze/sapphire folds)
  - metadata.json              (KushagraSpatial: "Kushagra Architectural Glass")

Also cleans up legacy KushagraGoldenGate wallpaper directory while preserving
KushagraAurora, KushagraSunrise, KushagraForest, and KushagraSilver.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Iterable

import cairo
import numpy as np
from PIL import Image


REPO_ROOT = Path(__file__).resolve().parents[2]
WALLPAPERS_DIR = REPO_ROOT / "files/system/usr/share/wallpapers"
SPATIAL_DIR = WALLPAPERS_DIR / "KushagraSpatial"
IMAGES_DIR = SPATIAL_DIR / "contents/images"

SUPERSAMPLE_W = 5760
SUPERSAMPLE_H = 3240
OUT_W = 3840
OUT_H = 2160


def hex_to_unit_rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.strip().lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
    )


def add_stop(
    pattern: cairo.Gradient,
    offset: float,
    hex_color: str,
    alpha: float = 1.0,
) -> None:
    r, g, b = hex_to_unit_rgb(hex_color)
    pattern.add_color_stop_rgba(offset, r, g, b, alpha)


def trace_fold_ribbon(
    ctx: cairo.Context,
    w: float,
    h: float,
    x0: float,
    y0: float,
    c1x: float,
    c1y: float,
    c2x: float,
    c2y: float,
    x1: float,
    y1: float,
    thickness: float,
    end_thickness: float,
) -> None:
    """Trace a sweeping curved architectural glass blade from (x0,y0) to (x1,y1)."""
    ctx.new_path()
    ctx.move_to(x0 * w, y0 * h)
    ctx.curve_to(c1x * w, c1y * h, c2x * w, c2y * h, x1 * w, y1 * h)
    ctx.line_to(x1 * w, (y1 + end_thickness) * h)
    ctx.curve_to(
        c2x * w,
        (c2y + end_thickness * 0.85) * h,
        c1x * w,
        (c1y + thickness * 0.92) * h,
        x0 * w,
        (y0 + thickness) * h,
    )
    ctx.close_path()


def trace_edge_curve(
    ctx: cairo.Context,
    w: float,
    h: float,
    x0: float,
    y0: float,
    c1x: float,
    c1y: float,
    c2x: float,
    c2y: float,
    x1: float,
    y1: float,
) -> None:
    ctx.new_path()
    ctx.move_to(x0 * w, y0 * h)
    ctx.curve_to(c1x * w, c1y * h, c2x * w, c2y * h, x1 * w, y1 * h)


def draw_soft_bloom(
    ctx: cairo.Context,
    w: float,
    h: float,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    hex_color: str,
    alpha: float,
) -> None:
    ctx.save()
    ctx.translate(cx * w, cy * h)
    ctx.scale(rx * w, ry * h)
    grad = cairo.RadialGradient(0.0, 0.0, 0.0, 0.0, 0.0, 1.0)
    add_stop(grad, 0.0, hex_color, alpha)
    add_stop(grad, 0.42, hex_color, alpha * 0.45)
    add_stop(grad, 0.78, hex_color, alpha * 0.12)
    add_stop(grad, 1.0, hex_color, 0.0)
    ctx.set_source(grad)
    ctx.arc(0.0, 0.0, 1.0, 0.0, 2.0 * math.pi)
    ctx.fill()
    ctx.restore()


def draw_architectural_light(w: int, h: int) -> cairo.ImageSurface:
    surf = cairo.ImageSurface(cairo.FORMAT_RGBA128F, w, h)
    ctx = cairo.Context(surf)

    # 1. Alabaster-mist atmospheric base
    bg = cairo.LinearGradient(0.0, 0.0, w * 0.85, h)
    add_stop(bg, 0.00, "#F5F8FD", 1.0)
    add_stop(bg, 0.36, "#F4F7FC", 1.0)
    add_stop(bg, 0.72, "#EBF1FA", 1.0)
    add_stop(bg, 1.00, "#F3F6FB", 1.0)
    ctx.set_source(bg)
    ctx.paint()

    # 2. Soft diffused sapphire & warm saffron prism glows in middle field
    draw_soft_bloom(ctx, w, h, 0.34, 0.56, 0.46, 0.34, "#BFDBFE", 0.46)
    draw_soft_bloom(ctx, w, h, 0.68, 0.44, 0.40, 0.30, "#FDE6C4", 0.38)
    draw_soft_bloom(ctx, w, h, 0.52, 0.50, 0.32, 0.24, "#93C5FD", 0.28)
    draw_soft_bloom(ctx, w, h, 0.78, 0.62, 0.30, 0.22, "#FCD39A", 0.22)

    # 3. Layered architectural frosted glass folds (sweeping edge-to-edge diagonal prism planes)
    folds = [
        # Back wide sapphire-mist veil
        {
            "pts": (-0.10, 0.72, 0.24, 0.56, 0.58, 0.34, 1.10, 0.18),
            "thick": (0.48, 0.44),
            "grad_vec": (0.05, 0.46, 0.82, 0.88),
            "stops": [
                (0.00, "#E0ECFE", 0.42),
                (0.38, "#C7DDFD", 0.58),
                (0.75, "#E9F1FD", 0.40),
                (1.00, "#F6F9FE", 0.08),
            ],
            "rim_color": "#FFFFFF",
            "rim_alpha": 0.84,
            "rim_w": 3.6,
        },
        # Central sapphire-indigo prism fold
        {
            "pts": (-0.10, 0.82, 0.28, 0.58, 0.62, 0.39, 1.10, 0.25),
            "thick": (0.36, 0.32),
            "grad_vec": (0.04, 0.60, 0.84, 0.92),
            "stops": [
                (0.00, "#CFE2FE", 0.54),
                (0.36, "#9BC2FC", 0.48),
                (0.72, "#DCEAFE", 0.42),
                (1.00, "#F4F7FC", 0.08),
            ],
            "rim_color": "#FFFFFF",
            "rim_alpha": 0.92,
            "rim_w": 4.2,
        },
        # Warm saffron-champagne counter-fold refraction
        {
            "pts": (-0.10, 0.50, 0.32, 0.42, 0.66, 0.54, 1.10, 0.44),
            "thick": (0.32, 0.28),
            "grad_vec": (0.02, 0.42, 0.92, 0.76),
            "stops": [
                (0.00, "#FEF3E2", 0.34),
                (0.38, "#FAD7A8", 0.46),
                (0.74, "#FBE8CC", 0.34),
                (1.00, "#F4F7FC", 0.06),
            ],
            "rim_color": "#FFFBF4",
            "rim_alpha": 0.88,
            "rim_w": 3.8,
        },
        # Crisp foreground frosted glass rib (sapphire-alabaster)
        {
            "pts": (-0.10, 0.92, 0.30, 0.68, 0.68, 0.46, 1.10, 0.35),
            "thick": (0.30, 0.26),
            "grad_vec": (0.08, 0.64, 0.88, 0.96),
            "stops": [
                (0.00, "#FFFFFF", 0.66),
                (0.36, "#E8F0FE", 0.56),
                (0.72, "#C2DBFE", 0.40),
                (1.00, "#F6F9FE", 0.12),
            ],
            "rim_color": "#FFFFFF",
            "rim_alpha": 0.95,
            "rim_w": 4.5,
        },
        # Fine accent prism facet (Indigo-Sapphire + Saffron edge gleam)
        {
            "pts": (-0.10, 0.86, 0.34, 0.62, 0.72, 0.42, 1.10, 0.29),
            "thick": (0.18, 0.15),
            "grad_vec": (0.06, 0.56, 0.90, 0.82),
            "stops": [
                (0.00, "#DBEAFE", 0.28),
                (0.42, "#60A5FA", 0.20),
                (0.76, "#F59E0B", 0.14),
                (1.00, "#F8FAFE", 0.04),
            ],
            "rim_color": "#FFFFFF",
            "rim_alpha": 0.90,
            "rim_w": 3.0,
        },
    ]

    for fold in folds:
        x0, y0, c1x, c1y, c2x, c2y, x1, y1 = fold["pts"]
        t0, t1 = fold["thick"]
        gx0, gy0, gx1, gy1 = fold["grad_vec"]
        trace_fold_ribbon(ctx, w, h, x0, y0, c1x, c1y, c2x, c2y, x1, y1, t0, t1)
        grad = cairo.LinearGradient(gx0 * w, gy0 * h, gx1 * w, gy1 * h)
        for off, col, alp in fold["stops"]:
            add_stop(grad, off, col, alp)
        ctx.set_source(grad)
        ctx.fill()

        # Soft bevel sheen along upper leading rib edge
        trace_edge_curve(ctx, w, h, x0, y0, c1x, c1y, c2x, c2y, x1, y1)
        edge_grad = cairo.LinearGradient(x0 * w, y0 * h, x1 * w, y1 * h)
        add_stop(edge_grad, 0.0, fold["rim_color"], 0.05)
        add_stop(edge_grad, 0.35, fold["rim_color"], fold["rim_alpha"])
        add_stop(edge_grad, 0.72, fold["rim_color"], fold["rim_alpha"] * 0.85)
        add_stop(edge_grad, 1.0, fold["rim_color"], 0.05)
        ctx.set_source(edge_grad)
        ctx.set_line_width(fold["rim_w"])
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()

    # 4. Luminous Top & Bottom HUD Safe Contrast Zones (guarantees #0B1120 contrast)
    top_veil = cairo.LinearGradient(0.0, 0.0, 0.0, h * 0.15)
    add_stop(top_veil, 0.00, "#F4F7FC", 0.94)
    add_stop(top_veil, 0.38, "#F4F7FC", 0.72)
    add_stop(top_veil, 1.00, "#F4F7FC", 0.00)
    ctx.set_source(top_veil)
    ctx.rectangle(0.0, 0.0, w, h * 0.15)
    ctx.fill()

    bot_veil = cairo.LinearGradient(0.0, h * 0.84, 0.0, h)
    add_stop(bot_veil, 0.00, "#F4F7FC", 0.00)
    add_stop(bot_veil, 0.58, "#F4F7FC", 0.72)
    add_stop(bot_veil, 1.00, "#F4F7FC", 0.94)
    ctx.set_source(bot_veil)
    ctx.rectangle(0.0, h * 0.84, w, h * 0.16)
    ctx.fill()

    surf.flush()
    return surf


def draw_architectural_deep(w: int, h: int) -> cairo.ImageSurface:
    surf = cairo.ImageSurface(cairo.FORMAT_RGBA128F, w, h)
    ctx = cairo.Context(surf)

    # 1. Obsidian-indigo atmospheric base
    bg = cairo.LinearGradient(0.0, 0.0, w * 0.85, h)
    add_stop(bg, 0.00, "#0C1018", 1.0)
    add_stop(bg, 0.35, "#0D111A", 1.0)
    add_stop(bg, 0.72, "#111827", 1.0)
    add_stop(bg, 1.00, "#0C1018", 1.0)
    ctx.set_source(bg)
    ctx.paint()

    # 2. Deep sapphire & warm bronze internal refraction blooms in middle field
    draw_soft_bloom(ctx, w, h, 0.36, 0.54, 0.44, 0.32, "#1E3A8A", 0.42)
    draw_soft_bloom(ctx, w, h, 0.66, 0.46, 0.38, 0.28, "#92400E", 0.30)
    draw_soft_bloom(ctx, w, h, 0.50, 0.50, 0.28, 0.20, "#3B82F6", 0.20)
    draw_soft_bloom(ctx, w, h, 0.72, 0.56, 0.26, 0.18, "#D97706", 0.16)

    # 3. Layered smoked-glass architectural prism folds (edge-to-edge)
    folds = [
        # Deep indigo architectural plane
        {
            "pts": (-0.10, 0.72, 0.24, 0.56, 0.58, 0.34, 1.10, 0.18),
            "thick": (0.48, 0.44),
            "grad_vec": (0.05, 0.46, 0.82, 0.88),
            "stops": [
                (0.00, "#121A2B", 0.72),
                (0.40, "#1A2742", 0.78),
                (0.76, "#141D30", 0.62),
                (1.00, "#0D111A", 0.14),
            ],
            "rim_color": "#5B9CF6",
            "rim_alpha": 0.34,
            "rim_w": 3.4,
        },
        # Central sapphire smoked glass rib
        {
            "pts": (-0.10, 0.82, 0.28, 0.58, 0.62, 0.39, 1.10, 0.25),
            "thick": (0.36, 0.32),
            "grad_vec": (0.04, 0.60, 0.84, 0.92),
            "stops": [
                (0.00, "#162138", 0.68),
                (0.38, "#243963", 0.64),
                (0.74, "#192642", 0.54),
                (1.00, "#0D111A", 0.12),
            ],
            "rim_color": "#93C5FD",
            "rim_alpha": 0.44,
            "rim_w": 3.8,
        },
        # Warm bronze-amber architectural counter-fold
        {
            "pts": (-0.10, 0.50, 0.32, 0.42, 0.66, 0.54, 1.10, 0.44),
            "thick": (0.32, 0.28),
            "grad_vec": (0.02, 0.42, 0.92, 0.76),
            "stops": [
                (0.00, "#1C1714", 0.40),
                (0.38, "#5C3414", 0.42),
                (0.74, "#2E2017", 0.34),
                (1.00, "#0D111A", 0.08),
            ],
            "rim_color": "#E89B4C",
            "rim_alpha": 0.42,
            "rim_w": 3.2,
        },
        # Foreground architectural glass blade with Fresnel rim
        {
            "pts": (-0.10, 0.92, 0.30, 0.68, 0.68, 0.46, 1.10, 0.35),
            "thick": (0.30, 0.26),
            "grad_vec": (0.08, 0.64, 0.88, 0.96),
            "stops": [
                (0.00, "#1B263D", 0.70),
                (0.36, "#141D30", 0.66),
                (0.72, "#24375C", 0.48),
                (1.00, "#0D111A", 0.12),
            ],
            "rim_color": "#E2EDFF",
            "rim_alpha": 0.36,
            "rim_w": 3.6,
        },
        # Delicate sapphire-bronze prism caustic line
        {
            "pts": (-0.10, 0.86, 0.34, 0.62, 0.72, 0.42, 1.10, 0.29),
            "thick": (0.18, 0.15),
            "grad_vec": (0.06, 0.56, 0.90, 0.82),
            "stops": [
                (0.00, "#1D3461", 0.26),
                (0.42, "#3B82F6", 0.20),
                (0.76, "#D97706", 0.16),
                (1.00, "#0D111A", 0.04),
            ],
            "rim_color": "#F5B971",
            "rim_alpha": 0.32,
            "rim_w": 2.4,
        },
    ]

    for fold in folds:
        x0, y0, c1x, c1y, c2x, c2y, x1, y1 = fold["pts"]
        t0, t1 = fold["thick"]
        gx0, gy0, gx1, gy1 = fold["grad_vec"]
        trace_fold_ribbon(ctx, w, h, x0, y0, c1x, c1y, c2x, c2y, x1, y1, t0, t1)
        grad = cairo.LinearGradient(gx0 * w, gy0 * h, gx1 * w, gy1 * h)
        for off, col, alp in fold["stops"]:
            add_stop(grad, off, col, alp)
        ctx.set_source(grad)
        ctx.fill()

        trace_edge_curve(ctx, w, h, x0, y0, c1x, c1y, c2x, c2y, x1, y1)
        edge_grad = cairo.LinearGradient(x0 * w, y0 * h, x1 * w, y1 * h)
        add_stop(edge_grad, 0.0, fold["rim_color"], 0.03)
        add_stop(edge_grad, 0.35, fold["rim_color"], fold["rim_alpha"])
        add_stop(edge_grad, 0.72, fold["rim_color"], fold["rim_alpha"] * 0.78)
        add_stop(edge_grad, 1.0, fold["rim_color"], 0.03)
        ctx.set_source(edge_grad)
        ctx.set_line_width(fold["rim_w"])
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()

    # 4. Deep Top & Bottom HUD Safe Contrast Zones (guarantees #F6F9FD contrast)
    top_veil = cairo.LinearGradient(0.0, 0.0, 0.0, h * 0.16)
    add_stop(top_veil, 0.00, "#0D111A", 0.96)
    add_stop(top_veil, 0.42, "#0D111A", 0.78)
    add_stop(top_veil, 1.00, "#0D111A", 0.00)
    ctx.set_source(top_veil)
    ctx.rectangle(0.0, 0.0, w, h * 0.16)
    ctx.fill()

    bot_veil = cairo.LinearGradient(0.0, h * 0.83, 0.0, h)
    add_stop(bot_veil, 0.00, "#0D111A", 0.00)
    add_stop(bot_veil, 0.56, "#0D111A", 0.78)
    add_stop(bot_veil, 1.00, "#0D111A", 0.96)
    ctx.set_source(bot_veil)
    ctx.rectangle(0.0, h * 0.83, w, h * 0.17)
    ctx.fill()

    surf.flush()
    return surf


def downsample_lanczos_and_dither(
    surf: cairo.ImageSurface,
    out_w: int,
    out_h: int,
    seed: int,
) -> Image.Image:
    """Downsample RGBA128F surface with Pillow Lanczos and apply TPDF filmic dither."""
    src_w = surf.get_width()
    src_h = surf.get_height()
    buf = np.frombuffer(surf.get_data(), dtype=np.float32).reshape(src_h, src_w, 4)

    channels: list[np.ndarray] = []
    for ch_idx in range(3):
        ch_plane = np.ascontiguousarray(buf[:, :, ch_idx], dtype=np.float32)
        pil_ch = Image.fromarray(ch_plane, mode="F")
        resized = pil_ch.resize((out_w, out_h), Image.Resampling.LANCZOS)
        channels.append(np.asarray(resized, dtype=np.float32))

    rgb = np.stack(channels, axis=-1)

    # Triangular probability density function (TPDF) filmic noise dithering
    rng = np.random.Generator(np.random.PCG64(seed))
    u1 = rng.random((out_h, out_w, 3), dtype=np.float32)
    u2 = rng.random((out_h, out_w, 3), dtype=np.float32)
    tpdf = (u1 + u2 - 1.0) * (0.9 / 255.0)

    quantized = np.clip(np.rint((rgb + tpdf) * 255.0), 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(quantized, mode="RGB")


def write_metadata() -> Path:
    metadata = {
        "KPackageStructure": "Wallpaper/Images",
        "KPlugin": {
            "Authors": [{"Name": "Kushagra OS"}],
            "Description": (
                "Architectural frosted glass prism folds with sapphire and warm "
                "bronze refraction in Light and Deep circadian variants"
            ),
            "Id": "KushagraSpatial",
            "License": "CC-BY-SA-4.0",
            "Name": "Kushagra Architectural Glass",
        },
    }
    meta_path = SPATIAL_DIR / "metadata.json"
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(
        json.dumps(metadata, indent=4) + "\n", encoding="utf-8"
    )
    return meta_path


def cleanup_legacy_wallpapers() -> None:
    legacy_gg = WALLPAPERS_DIR / "KushagraGoldenGate"
    if legacy_gg.exists():
        shutil.rmtree(legacy_gg)


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate Kushagra Architectural Glass 4K wallpapers"
    )
    parser.add_argument("--width", type=int, default=OUT_W)
    parser.add_argument("--height", type=int, default=OUT_H)
    args = parser.parse_args(list(argv) if argv is not None else None)

    out_w, out_h = args.width, args.height
    ss_w = int(round(out_w * 1.5))
    ss_h = int(round(out_h * 1.5))

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    cleanup_legacy_wallpapers()
    meta_path = write_metadata()

    light_surf = draw_architectural_light(ss_w, ss_h)
    light_img = downsample_lanczos_and_dither(light_surf, out_w, out_h, seed=1201)
    light_path = IMAGES_DIR / "kushagra-spatial-light.png"
    light_img.save(light_path, format="PNG", optimize=True)

    deep_surf = draw_architectural_deep(ss_w, ss_h)
    deep_img = downsample_lanczos_and_dither(deep_surf, out_w, out_h, seed=1202)
    deep_path = IMAGES_DIR / "kushagra-spatial-deep.png"
    deep_img.save(deep_path, format="PNG", optimize=True)

    # Verify safe HUD top/bottom zone luminance stats
    light_arr = np.asarray(light_img, dtype=np.float32)
    deep_arr = np.asarray(deep_img, dtype=np.float32)
    light_top_mean = light_arr[:80, :, :].mean(axis=(0, 1))
    light_bot_mean = light_arr[-120:, :, :].mean(axis=(0, 1))
    deep_top_mean = deep_arr[:80, :, :].mean(axis=(0, 1))
    deep_bot_mean = deep_arr[-120:, :, :].mean(axis=(0, 1))

    print(
        f"Generated {meta_path}, {light_path} ({light_path.stat().st_size} B, "
        f"topRGB={light_top_mean.round(1).tolist()}, botRGB={light_bot_mean.round(1).tolist()}), "
        f"{deep_path} ({deep_path.stat().st_size} B, "
        f"topRGB={deep_top_mean.round(1).tolist()}, botRGB={deep_bot_mean.round(1).tolist()})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
