#!/usr/bin/env python3
"""Kushagra OS v1.3.0 Super Command HUD backend engine.

Provides:
  - Safe AST arithmetic, Indian GST / discount, and static unit evaluator
    (strict AST node whitelist, zero dynamic code execution).
  - Fast fuzzy search across XDG .desktop applications, Kushagra Control Center
    pages, and system quick actions.
  - Strictly on-demand offline RAG client for k-ai-ragd (127.0.0.1:11437)
    triggered ONLY when `--mode rag` is explicitly requested (`? <query>` or
    explicit `Files (Offline RAG)` submission). Never probes or wakes AI daemons
    at idle, on HUD open, or during app/command/math queries.
"""

from __future__ import annotations

import argparse
import ast
import decimal
from decimal import Decimal, InvalidOperation, localcontext
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.request


RAGD_QUERY_URL = "http://127.0.0.1:11437/v1/query"
MAX_EXPR_LEN = 256
MAX_AST_NODES = 128
MAX_POW_EXP = 1000
MAX_MAGNITUDE_LOG10 = 300.0

_ALLOWED_BINOPS: dict[type[ast.operator], Any] = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.FloorDiv: lambda a, b: a // b,
    ast.Mod: lambda a, b: a % b,
    ast.Pow: lambda a, b: a ** b,
}

_ALLOWED_UNARYOPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: lambda a: +a,
    ast.USub: lambda a: -a,
}


class _UnsafeExpressionError(ValueError):
    """Raised internally when an expression violates the safe AST policy."""


CONTROL_CENTER_PAGES: list[dict[str, Any]] = [
    {
        "id": "cc:overview",
        "kind": "control_center",
        "page": "overview",
        "title": "Control Center: Overview",
        "subtitle": "8-Pillar System Dashboard & Status",
        "icon": "kushagra-control-center",
        "exec_cmd": "/usr/bin/kushagra-control-center --page overview",
        "keywords": ["overview", "dashboard", "control center", "settings", "home", "status"],
    },
    {
        "id": "cc:desktop",
        "kind": "control_center",
        "page": "desktop",
        "title": "Control Center: Desktop & Glass",
        "subtitle": "UI Mode, Liquid Glass, Mica, Wallpapers & Accessibility",
        "icon": "preferences-desktop-theme",
        "exec_cmd": "/usr/bin/kushagra-control-center --page desktop",
        "keywords": [
            "desktop", "glass", "liquid glass", "mica", "wallpaper",
            "theme", "light", "deep", "circadian", "accessibility", "layout",
        ],
    },
    {
        "id": "cc:kai",
        "kind": "control_center",
        "page": "kai",
        "title": "Control Center: Ai साथी (K-AI)",
        "subtitle": "Hardware Tier, Local Models, RAM & Offline RAG",
        "icon": "k-ai-assistant",
        "exec_cmd": "/usr/bin/kushagra-control-center --page kai",
        "keywords": ["kai", "ai", "sathi", "साथी", "rag", "models", "benchmark", "vram", "ram", "docs"],
    },
    {
        "id": "cc:apps",
        "kind": "control_center",
        "page": "apps",
        "title": "Control Center: Apps & Flathub",
        "subtitle": "Bazaar App Store, Flatpak Remotes & Permissions",
        "icon": "system-software-install",
        "exec_cmd": "/usr/bin/kushagra-control-center --page apps",
        "keywords": ["apps", "flathub", "bazaar", "flatpak", "software", "install", "store"],
    },
    {
        "id": "cc:continuity",
        "kind": "control_center",
        "page": "continuity",
        "title": "Control Center: Android Continuity",
        "subtitle": "Pair Android Phone, QR Pair, File Share & Zero-Log OTP",
        "icon": "phone",
        "exec_cmd": "/usr/bin/kushagra-control-center --page continuity",
        "keywords": ["continuity", "phone", "android", "mirror", "scrcpy", "otp", "pair", "qr", "mobile"],
    },
    {
        "id": "cc:india",
        "kind": "control_center",
        "page": "india",
        "title": "Control Center: India DPI & Tally",
        "subtitle": "DSC Tokens, DigiLocker, Tally & GST Business Tools",
        "icon": "security-high",
        "exec_cmd": "/usr/bin/kushagra-control-center --page india",
        "keywords": ["india", "dpi", "tally", "dsc", "gst", "aadhaar", "digilocker", "business"],
    },
    {
        "id": "cc:containers",
        "kind": "control_center",
        "page": "containers",
        "title": "Control Center: Containers",
        "subtitle": "Podman, Distrobox & Developer Workspaces",
        "icon": "utilities-terminal",
        "exec_cmd": "/usr/bin/kushagra-control-center --page containers",
        "keywords": ["containers", "podman", "distrobox", "docker", "dev", "toolbox"],
    },
    {
        "id": "cc:system",
        "kind": "control_center",
        "page": "system",
        "title": "Control Center: System & Health",
        "subtitle": "bootc Updates, System Health Checks & Dual-Boot",
        "icon": "system-upgrade",
        "exec_cmd": "/usr/bin/kushagra-control-center --page system",
        "keywords": ["system", "health", "bootc", "updates", "dualboot", "check", "diagnostics"],
    },
]

SYSTEM_ACTIONS: list[dict[str, Any]] = [
    {
        "id": "action:toggle-theme",
        "kind": "action",
        "action": "toggle-theme",
        "title": "Switch Light/Deep Mode",
        "subtitle": "Flip Kushagra Light and Deep polarity via kushagra-glass-toggle",
        "icon": "weather-clear-night",
        "exec_cmd": "/usr/libexec/kushagra-hud-cli --action toggle-theme",
        "keywords": ["switch", "light", "deep", "dark", "mode", "theme", "polarity", "appearance", "flip"],
    },
    {
        "id": "action:lock-screen",
        "kind": "action",
        "action": "lock-screen",
        "title": "Lock Screen",
        "subtitle": "Lock current Plasma Wayland session",
        "icon": "system-lock-screen",
        "exec_cmd": "loginctl lock-session",
        "keywords": ["lock", "screen", "session", "loginctl", "security"],
    },
    {
        "id": "action:toggle-glass",
        "kind": "action",
        "action": "toggle-glass",
        "title": "Toggle Glass",
        "subtitle": "Toggle Liquid Glass compositor blur (on / Tier 3 opaque)",
        "icon": "preferences-desktop-effects",
        "exec_cmd": "/usr/libexec/kushagra-hud-cli --action toggle-glass",
        "keywords": ["toggle", "glass", "liquid glass", "blur", "transparency", "mica", "effects"],
    },
    {
        "id": "action:health-check",
        "kind": "action",
        "action": "health-check",
        "title": "Health Check",
        "subtitle": "Open System & Health diagnostics in Control Center",
        "icon": "utilities-system-monitor",
        "exec_cmd": "/usr/bin/kushagra-control-center --page system",
        "keywords": ["health", "check", "diagnostics", "audit", "system", "status"],
    },
    {
        "id": "action:pair-phone",
        "kind": "action",
        "action": "pair-phone",
        "title": "Pair Android Phone",
        "subtitle": "Open Phone Mirror & Zero-Log OTP setup in Control Center",
        "icon": "smartphone",
        "exec_cmd": "/usr/bin/kushagra-control-center --page continuity",
        "keywords": ["pair", "android", "phone", "mirror", "scrcpy", "otp", "continuity", "connect"],
    },
]

# Static unit conversion tables (multiplier relative to canonical base unit)
_STORAGE_UNITS: dict[str, tuple[str, Decimal, bool]] = {
    "b": ("B", Decimal("1"), False),
    "byte": ("B", Decimal("1"), False),
    "bytes": ("B", Decimal("1"), False),
    "kb": ("KB", Decimal("1000"), True),
    "mb": ("MB", Decimal("1000000"), True),
    "gb": ("GB", Decimal("1000000000"), True),
    "tb": ("TB", Decimal("1000000000000"), True),
    "pb": ("PB", Decimal("1000000000000000"), True),
    "kib": ("KiB", Decimal(1024), False),
    "mib": ("MiB", Decimal(1024 ** 2), False),
    "gib": ("GiB", Decimal(1024 ** 3), False),
    "tib": ("TiB", Decimal(1024 ** 4), False),
    "pib": ("PiB", Decimal(1024 ** 5), False),
}

_LENGTH_UNITS: dict[str, tuple[str, Decimal]] = {
    "mm": ("mm", Decimal("0.001")),
    "cm": ("cm", Decimal("0.01")),
    "m": ("m", Decimal("1")),
    "meter": ("m", Decimal("1")),
    "meters": ("m", Decimal("1")),
    "km": ("km", Decimal("1000")),
    "in": ("in", Decimal("0.0254")),
    "inch": ("in", Decimal("0.0254")),
    "inches": ("in", Decimal("0.0254")),
    "ft": ("ft", Decimal("0.3048")),
    "foot": ("ft", Decimal("0.3048")),
    "feet": ("ft", Decimal("0.3048")),
    "yd": ("yd", Decimal("0.9144")),
    "yard": ("yd", Decimal("0.9144")),
    "yards": ("yd", Decimal("0.9144")),
    "mi": ("mi", Decimal("1609.344")),
    "mile": ("mi", Decimal("1609.344")),
    "miles": ("mi", Decimal("1609.344")),
}

_MASS_UNITS: dict[str, tuple[str, Decimal]] = {
    "mg": ("mg", Decimal("0.000001")),
    "g": ("g", Decimal("0.001")),
    "gram": ("g", Decimal("0.001")),
    "grams": ("g", Decimal("0.001")),
    "kg": ("kg", Decimal("1")),
    "kilogram": ("kg", Decimal("1")),
    "kilograms": ("kg", Decimal("1")),
    "t": ("t", Decimal("1000")),
    "tonne": ("t", Decimal("1000")),
    "tonnes": ("t", Decimal("1000")),
    "oz": ("oz", Decimal("0.028349523125")),
    "ounce": ("oz", Decimal("0.028349523125")),
    "ounces": ("oz", Decimal("0.028349523125")),
    "lb": ("lb", Decimal("0.45359237")),
    "lbs": ("lb", Decimal("0.45359237")),
    "pound": ("lb", Decimal("0.45359237")),
    "pounds": ("lb", Decimal("0.45359237")),
}

_INR_UNITS: dict[str, tuple[str, Decimal]] = {
    "paise": ("paise", Decimal("1")),
    "paisa": ("paise", Decimal("1")),
    "inr": ("INR", Decimal("100")),
    "rs": ("INR", Decimal("100")),
    "rupee": ("INR", Decimal("100")),
    "rupees": ("INR", Decimal("100")),
    "lakh": ("lakh", Decimal("10000000")),
    "lakhs": ("lakh", Decimal("10000000")),
    "crore": ("crore", Decimal("1000000000")),
    "crores": ("crore", Decimal("1000000000")),
}

_TIME_UNITS: dict[str, tuple[str, Decimal]] = {
    "ms": ("ms", Decimal("0.001")),
    "s": ("s", Decimal("1")),
    "sec": ("s", Decimal("1")),
    "secs": ("s", Decimal("1")),
    "second": ("s", Decimal("1")),
    "seconds": ("s", Decimal("1")),
    "min": ("min", Decimal("60")),
    "mins": ("min", Decimal("60")),
    "minute": ("min", Decimal("60")),
    "minutes": ("min", Decimal("60")),
    "h": ("hr", Decimal("3600")),
    "hr": ("hr", Decimal("3600")),
    "hrs": ("hr", Decimal("3600")),
    "hour": ("hr", Decimal("3600")),
    "hours": ("hr", Decimal("3600")),
    "d": ("day", Decimal("86400")),
    "day": ("day", Decimal("86400")),
    "days": ("day", Decimal("86400")),
}

_TEMP_ALIASES: dict[str, str] = {
    "c": "°C",
    "°c": "°C",
    "celsius": "°C",
    "centigrade": "°C",
    "f": "°F",
    "°f": "°F",
    "fahrenheit": "°F",
    "k": "K",
    "kelvin": "K",
}

_SI_TO_IEC_LABEL = {
    "KB": ("KiB", Decimal(1024)),
    "MB": ("MiB", Decimal(1024 ** 2)),
    "GB": ("GiB", Decimal(1024 ** 3)),
    "TB": ("TiB", Decimal(1024 ** 4)),
    "PB": ("PiB", Decimal(1024 ** 5)),
}

_UNIT_CONV_RE = re.compile(
    r"^(?:(?P<num>.+?)\s+)?(?P<src>[a-zA-Z°]+)\s+(?:to|in|->|=>)\s+(?P<dst>[a-zA-Z°]+)\s*$",
    re.IGNORECASE,
)

_GST_OP_RE = re.compile(
    r"^(?P<base>.+?)\s*(?P<op>[+-])\s*(?P<pct>\d+(?:\.\d+)?)\s*%(?:\s*(?P<gst>gst))?\s*$",
    re.IGNORECASE,
)

_PCT_OF_RE = re.compile(
    r"^(?P<pct>\d+(?:\.\d+)?)\s*%(?:\s*(?P<gst>gst))?\s+of\s+(?P<base>.+?)\s*$",
    re.IGNORECASE,
)


def _strip_numeric_commas(text: str) -> str:
    return re.sub(
        r"(?<=\d),(?=(?:\d{2},)*\d{3}(?:\.\d+)?(?:\s|$|[+\-*/%)]))",
        "",
        text,
    )


def _normalize_expr(expr: str) -> str:
    s = expr.strip()
    if s.startswith("="):
        s = s[1:].strip()
    s = s.replace("×", "*").replace("÷", "/").replace("−", "-").replace("–", "-")
    s = re.sub(r"^(?:₹|rs\.?\s+)", "", s, flags=re.IGNORECASE)
    s = re.sub(r"(?<=[+\-*/(\s])(?:₹|rs\.?\s+)", "", s, flags=re.IGNORECASE)
    return _strip_numeric_commas(s).strip()


def _count_ast_nodes(node: ast.AST) -> int:
    count = 0
    for _ in ast.walk(node):
        count += 1
        if count > MAX_AST_NODES:
            raise _UnsafeExpressionError("Expression exceeds AST node limit")
    return count


def _eval_ast_node(node: ast.AST) -> tuple[Decimal, bool]:
    """Evaluate a strictly whitelisted AST node into (Decimal, has_binop)."""
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body)

    if isinstance(node, ast.Constant):
        val = node.value
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise _UnsafeExpressionError("Only numeric constants are allowed")
        if isinstance(val, float) and not math.isfinite(val):
            raise _UnsafeExpressionError("Non-finite constant")
        try:
            return Decimal(str(val)), False
        except (InvalidOperation, ValueError) as exc:
            raise _UnsafeExpressionError("Invalid numeric constant") from exc

    if isinstance(node, ast.UnaryOp):
        op_fn = _ALLOWED_UNARYOPS.get(type(node.op))
        if op_fn is None:
            raise _UnsafeExpressionError(f"Disallowed unary operator: {type(node.op).__name__}")
        operand, has_binop = _eval_ast_node(node.operand)
        return op_fn(operand), has_binop

    if isinstance(node, ast.BinOp):
        op_fn = _ALLOWED_BINOPS.get(type(node.op))
        if op_fn is None:
            raise _UnsafeExpressionError(f"Disallowed binary operator: {type(node.op).__name__}")
        left, _ = _eval_ast_node(node.left)
        right, _ = _eval_ast_node(node.right)

        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise _UnsafeExpressionError("Division by zero")

        if isinstance(node.op, ast.Pow):
            if abs(right) > MAX_POW_EXP:
                raise _UnsafeExpressionError("Exponent exceeds safe limit")
            if left == 0 and right < 0:
                raise _UnsafeExpressionError("Zero to negative power")
            if left < 0 and right != right.to_integral_value():
                raise _UnsafeExpressionError("Negative base with fractional exponent")
            if abs(left) > 1:
                try:
                    est = float(abs(right)) * math.log10(float(abs(left)))
                except (OverflowError, ValueError) as exc:
                    raise _UnsafeExpressionError("Exponent overflow") from exc
                if est > MAX_MAGNITUDE_LOG10:
                    raise _UnsafeExpressionError("Power magnitude exceeds safe limit")

        try:
            with localcontext() as ctx:
                ctx.prec = 28
                res = op_fn(left, right)
        except (ZeroDivisionError, InvalidOperation, decimal.Overflow, OverflowError, ValueError) as exc:
            raise _UnsafeExpressionError("Arithmetic failure") from exc

        if not res.is_finite():
            raise _UnsafeExpressionError("Non-finite result")
        return res, True

    raise _UnsafeExpressionError(f"Disallowed AST node: {type(node).__name__}")


def _safe_eval_decimal(expr: str, *, require_binop: bool) -> Decimal | None:
    clean = expr.strip()
    if not clean or len(clean) > MAX_EXPR_LEN:
        return None
    try:
        tree = ast.parse(clean, mode="eval")
    except SyntaxError:
        return None

    try:
        _count_ast_nodes(tree)
        val, has_binop = _eval_ast_node(tree)
    except _UnsafeExpressionError:
        return None

    if require_binop and not has_binop:
        return None
    return val


def _clean_decimal(d: Decimal, places: int = 6) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 28
        if d == d.to_integral_value():
            return d.quantize(Decimal("1")) if abs(d) < Decimal("1e20") else d.normalize()
        q = Decimal("1." + ("0" * places))
        rounded = d.quantize(q)
        if rounded == rounded.to_integral_value():
            return rounded.quantize(Decimal("1"))
        return rounded.normalize()


def _format_decimal_raw(d: Decimal, places: int = 6) -> str:
    c = _clean_decimal(d, places=places)
    s = format(c, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def _format_decimal_display(d: Decimal, places: int = 6) -> str:
    raw = _format_decimal_raw(d, places=places)
    neg = raw.startswith("-")
    unsigned = raw[1:] if neg else raw
    if "." in unsigned:
        int_part, frac_part = unsigned.split(".", 1)
        grouped = f"{int(int_part):,}.{frac_part}"
    else:
        grouped = f"{int(unsigned):,}"
    return f"-{grouped}" if neg else grouped


def _to_json_number(d: Decimal, places: int = 6) -> int | float:
    raw = _format_decimal_raw(d, places=places)
    if "." not in raw and "e" not in raw.lower():
        try:
            return int(raw)
        except ValueError:
            pass
    return float(raw)


def _eval_unit_conversion(expr: str) -> dict[str, Any] | None:
    m = _UNIT_CONV_RE.match(expr)
    if not m:
        return None

    src_key = m.group("src").lower()
    dst_key = m.group("dst").lower()
    num_raw = (m.group("num") or "").strip()

    if num_raw:
        qty = _safe_eval_decimal(num_raw, require_binop=False)
        if qty is None:
            return None
    else:
        qty = Decimal("1")

    with localcontext() as ctx:
        ctx.prec = 28

        # 1. Storage units (SI decimal + IEC binary note)
        if src_key in _STORAGE_UNITS and dst_key in _STORAGE_UNITS:
            src_lbl, src_mul, src_si = _STORAGE_UNITS[src_key]
            dst_lbl, dst_mul, dst_si = _STORAGE_UNITS[dst_key]
            base_bytes = qty * src_mul
            out_val = base_bytes / dst_mul
            raw_str = _format_decimal_raw(out_val, places=6)
            disp_str = _format_decimal_display(out_val, places=6)
            qty_disp = _format_decimal_display(qty, places=4)

            title = f"{raw_str} {dst_lbl}"
            subtitle = f"{qty_disp} {src_lbl} = {disp_str} {dst_lbl}"

            if src_si and dst_si and dst_lbl in _SI_TO_IEC_LABEL:
                iec_lbl, iec_div = _SI_TO_IEC_LABEL[dst_lbl]
                if src_lbl in _SI_TO_IEC_LABEL:
                    _, src_iec_mul = _SI_TO_IEC_LABEL[src_lbl]
                    iec_val = (qty * src_iec_mul) / iec_div
                    iec_raw = _format_decimal_raw(iec_val, places=4)
                    iec_disp = _format_decimal_display(iec_val, places=4)
                    title = f"{raw_str} {dst_lbl} ({iec_raw} {iec_lbl})"
                    subtitle = (
                        f"{qty_disp} {src_lbl} = {disp_str} {dst_lbl} (SI)"
                        f" · {iec_disp} {iec_lbl} (IEC binary)"
                    )

            return {
                "ok": True,
                "kind": "unit",
                "expression": expr,
                "value": raw_str,
                "numeric_value": _to_json_number(out_val, places=6),
                "formatted": disp_str,
                "title": title,
                "subtitle": subtitle,
                "breakdown": {
                    "input": _to_json_number(qty, places=4),
                    "from_unit": src_lbl,
                    "to_unit": dst_lbl,
                },
            }

        # 2. Temperature
        if src_key in _TEMP_ALIASES and dst_key in _TEMP_ALIASES:
            src_lbl = _TEMP_ALIASES[src_key]
            dst_lbl = _TEMP_ALIASES[dst_key]
            if src_lbl == "°C":
                celsius = qty
            elif src_lbl == "°F":
                celsius = (qty - Decimal("32")) * Decimal("5") / Decimal("9")
            else:
                celsius = qty - Decimal("273.15")

            if dst_lbl == "°C":
                out_val = celsius
            elif dst_lbl == "°F":
                out_val = (celsius * Decimal("9") / Decimal("5")) + Decimal("32")
            else:
                out_val = celsius + Decimal("273.15")

            raw_str = _format_decimal_raw(out_val, places=4)
            disp_str = _format_decimal_display(out_val, places=4)
            qty_disp = _format_decimal_display(qty, places=4)
            return {
                "ok": True,
                "kind": "unit",
                "expression": expr,
                "value": raw_str,
                "numeric_value": _to_json_number(out_val, places=4),
                "formatted": disp_str,
                "title": f"{raw_str} {dst_lbl}",
                "subtitle": f"{qty_disp} {src_lbl} = {disp_str} {dst_lbl}",
                "breakdown": {
                    "input": _to_json_number(qty, places=4),
                    "from_unit": src_lbl,
                    "to_unit": dst_lbl,
                },
            }

        # 3. Linear dimension tables
        for table in (_LENGTH_UNITS, _MASS_UNITS, _INR_UNITS, _TIME_UNITS):
            if src_key in table and dst_key in table:
                src_lbl, src_mul = table[src_key]
                dst_lbl, dst_mul = table[dst_key]
                out_val = (qty * src_mul) / dst_mul
                raw_str = _format_decimal_raw(out_val, places=6)
                disp_str = _format_decimal_display(out_val, places=6)
                qty_disp = _format_decimal_display(qty, places=4)
                return {
                    "ok": True,
                    "kind": "unit",
                    "expression": expr,
                    "value": raw_str,
                    "numeric_value": _to_json_number(out_val, places=6),
                    "formatted": disp_str,
                    "title": f"{raw_str} {dst_lbl}",
                    "subtitle": f"{qty_disp} {src_lbl} = {disp_str} {dst_lbl}",
                    "breakdown": {
                        "input": _to_json_number(qty, places=4),
                        "from_unit": src_lbl,
                        "to_unit": dst_lbl,
                    },
                }

    return None


def _eval_gst_or_pct(expr: str) -> dict[str, Any] | None:
    m_op = _GST_OP_RE.match(expr)
    if m_op:
        base_str = m_op.group("base").strip()
        op = m_op.group("op")
        pct_str = m_op.group("pct")
        has_gst = bool(m_op.group("gst"))

        base_val = _safe_eval_decimal(base_str, require_binop=False)
        if base_val is None:
            return None
        try:
            pct = Decimal(pct_str)
        except InvalidOperation:
            return None

        with localcontext() as ctx:
            ctx.prec = 28
            pct_disp = _format_decimal_raw(pct, places=4)
            if op == "+":
                gst_amt = (base_val * pct) / Decimal("100")
                total = base_val + gst_amt
                half_gst = gst_amt / Decimal("2")
                raw_str = _format_decimal_raw(total, places=2)
                disp_str = _format_decimal_display(total, places=2)
                gst_fmt = _format_decimal_display(gst_amt, places=2)
                half_fmt = _format_decimal_display(half_gst, places=2)
                return {
                    "ok": True,
                    "kind": "gst_add",
                    "expression": expr,
                    "value": raw_str,
                    "numeric_value": _to_json_number(total, places=2),
                    "formatted": disp_str,
                    "title": disp_str,
                    "subtitle": (
                        f"GST ({pct_disp}%): {gst_fmt} · CGST {half_fmt} + SGST {half_fmt}"
                    ),
                    "breakdown": {
                        "base": _to_json_number(base_val, places=2),
                        "rate_pct": _to_json_number(pct, places=4),
                        "gst": _to_json_number(gst_amt, places=2),
                        "cgst": _to_json_number(half_gst, places=2),
                        "sgst": _to_json_number(half_gst, places=2),
                        "total": _to_json_number(total, places=2),
                    },
                }

            if has_gst:
                divisor = Decimal("1") + (pct / Decimal("100"))
                if divisor == 0:
                    return None
                base_out = base_val / divisor
                gst_amt = base_val - base_out
                half_gst = gst_amt / Decimal("2")
                raw_str = _format_decimal_raw(base_out, places=2)
                disp_str = _format_decimal_display(base_out, places=2)
                gst_fmt = _format_decimal_display(gst_amt, places=2)
                half_fmt = _format_decimal_display(half_gst, places=2)
                return {
                    "ok": True,
                    "kind": "gst_reverse",
                    "expression": expr,
                    "value": raw_str,
                    "numeric_value": _to_json_number(base_out, places=2),
                    "formatted": disp_str,
                    "title": disp_str,
                    "subtitle": (
                        f"Base: {disp_str} · GST ({pct_disp}%): {gst_fmt}"
                        f" (CGST {half_fmt} + SGST {half_fmt})"
                    ),
                    "breakdown": {
                        "gross": _to_json_number(base_val, places=2),
                        "base": _to_json_number(base_out, places=2),
                        "rate_pct": _to_json_number(pct, places=4),
                        "gst": _to_json_number(gst_amt, places=2),
                        "cgst": _to_json_number(half_gst, places=2),
                        "sgst": _to_json_number(half_gst, places=2),
                    },
                }

            discount = (base_val * pct) / Decimal("100")
            final_val = base_val - discount
            raw_str = _format_decimal_raw(final_val, places=2)
            disp_str = _format_decimal_display(final_val, places=2)
            disc_fmt = _format_decimal_display(discount, places=2)
            base_fmt = _format_decimal_display(base_val, places=2)
            return {
                "ok": True,
                "kind": "discount",
                "expression": expr,
                "value": raw_str,
                "numeric_value": _to_json_number(final_val, places=2),
                "formatted": disp_str,
                "title": disp_str,
                "subtitle": f"Discount ({pct_disp}%): {disc_fmt} off {base_fmt}",
                "breakdown": {
                    "original": _to_json_number(base_val, places=2),
                    "discount_pct": _to_json_number(pct, places=4),
                    "discount": _to_json_number(discount, places=2),
                    "final": _to_json_number(final_val, places=2),
                },
            }

    m_of = _PCT_OF_RE.match(expr)
    if m_of:
        pct_str = m_of.group("pct")
        has_gst = bool(m_of.group("gst"))
        base_str = m_of.group("base").strip()
        base_val = _safe_eval_decimal(base_str, require_binop=False)
        if base_val is None:
            return None
        try:
            pct = Decimal(pct_str)
        except InvalidOperation:
            return None
        with localcontext() as ctx:
            ctx.prec = 28
            amt = (base_val * pct) / Decimal("100")
            raw_str = _format_decimal_raw(amt, places=2)
            disp_str = _format_decimal_display(amt, places=2)
            pct_disp = _format_decimal_raw(pct, places=4)
            base_fmt = _format_decimal_display(base_val, places=2)
            if has_gst:
                half_gst = amt / Decimal("2")
                half_fmt = _format_decimal_display(half_gst, places=2)
                sub = f"GST ({pct_disp}%) on {base_fmt} · CGST {half_fmt} + SGST {half_fmt}"
            else:
                sub = f"{pct_disp}% of {base_fmt}"
            return {
                "ok": True,
                "kind": "gst_add" if has_gst else "math",
                "expression": expr,
                "value": raw_str,
                "numeric_value": _to_json_number(amt, places=2),
                "formatted": disp_str,
                "title": disp_str,
                "subtitle": sub,
                "breakdown": {
                    "base": _to_json_number(base_val, places=2),
                    "rate_pct": _to_json_number(pct, places=4),
                    "amount": _to_json_number(amt, places=2),
                },
            }

    return None


def evaluate_expression(expr: str) -> dict[str, Any] | None:
    """Safely evaluate math, Indian GST/discount, or static unit conversions.

    Returns a structured dict on valid expressions, or None if the input is
    not a supported expression or violates AST security constraints.
    Never raises unhandled exceptions.
    """
    if not isinstance(expr, str):
        return None
    clean = _normalize_expr(expr)
    if not clean or len(clean) > MAX_EXPR_LEN:
        return None

    unit_res = _eval_unit_conversion(clean)
    if unit_res is not None:
        return unit_res

    gst_res = _eval_gst_or_pct(clean)
    if gst_res is not None:
        return gst_res

    val = _safe_eval_decimal(clean, require_binop=True)
    if val is None:
        return None

    raw_str = _format_decimal_raw(val, places=8)
    disp_str = _format_decimal_display(val, places=8)
    return {
        "ok": True,
        "kind": "math",
        "expression": clean,
        "value": raw_str,
        "numeric_value": _to_json_number(val, places=8),
        "formatted": disp_str,
        "title": disp_str,
        "subtitle": f"= {disp_str}",
        "breakdown": {},
    }


def _clean_exec_line(raw_exec: str, *, terminal: bool = False) -> str:
    tokens = shlex.split(raw_exec, posix=True) if raw_exec else []
    field_codes = ("%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%i", "%c", "%k", "%v", "%m")
    flatpak_markers = {"--file-forwarding", "@@", "@@u", "@@U", "@@f", "@@F"}
    cleaned = [
        tok
        for tok in tokens
        if tok not in field_codes
        and tok not in flatpak_markers
        and not any(code in tok for code in ("%f", "%F", "%u", "%U"))
    ]
    if not cleaned:
        return ""
    cmd_str = shlex.join(cleaned)
    if terminal:
        return f"konsole -e {cmd_str}"
    return cmd_str


def _parse_desktop_file(path: Path) -> dict[str, Any] | None:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    in_entry = False
    fields: dict[str, str] = {}
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("["):
            in_entry = stripped == "[Desktop Entry]"
            continue
        if not in_entry or "=" not in stripped:
            continue
        k, v = stripped.split("=", 1)
        k = k.strip()
        if "[" in k:
            continue  # Keep canonical base locale entry to match fast English/neutral names
        fields.setdefault(k, v.strip())

    if fields.get("Type") != "Application":
        return None
    if fields.get("NoDisplay", "").lower() == "true":
        return None
    if fields.get("Hidden", "").lower() == "true":
        return None

    not_show = [x.strip() for x in fields.get("NotShowIn", "").split(";") if x.strip()]
    if "KDE" in not_show:
        return None
    only_show = [x.strip() for x in fields.get("OnlyShowIn", "").split(";") if x.strip()]
    if only_show and "KDE" not in only_show and "Plasma" not in only_show:
        return None

    try_exec = fields.get("TryExec", "").strip()
    if try_exec:
        if os.path.isabs(try_exec):
            if not os.path.exists(try_exec):
                return None
        elif not shutil.which(try_exec):
            return None

    name = fields.get("Name", "").strip()
    raw_exec = fields.get("Exec", "").strip()
    if not name or not raw_exec:
        return None

    is_terminal = fields.get("Terminal", "").lower() == "true"
    exec_cmd = _clean_exec_line(raw_exec, terminal=is_terminal)
    if not exec_cmd:
        return None

    keywords = [k.strip() for k in fields.get("Keywords", "").split(";") if k.strip()]
    generic_name = fields.get("GenericName", "").strip()
    comment = fields.get("Comment", "").strip()
    icon = fields.get("Icon", "").strip() or "application-x-executable"

    return {
        "id": f"app:{path.name}",
        "kind": "app",
        "desktop_id": path.name,
        "desktop_path": str(path),
        "title": name,
        "subtitle": generic_name or comment or path.name,
        "icon": icon,
        "exec_cmd": exec_cmd,
        "keywords": keywords + ([generic_name] if generic_name else []) + ([comment] if comment else []),
    }


def _default_app_dirs() -> list[Path]:
    env_override = os.environ.get("KUSHAGRA_HUD_APP_DIRS", "").strip()
    if env_override:
        return [Path(p) for p in env_override.split(os.pathsep) if p]

    home = Path(os.environ.get("HOME") or os.path.expanduser("~"))
    data_home = Path(os.environ.get("XDG_DATA_HOME") or (home / ".local" / "share"))
    dirs = [
        data_home / "applications",
        home / ".local" / "share" / "flatpak" / "exports" / "share" / "applications",
        Path("/var/lib/flatpak/exports/share/applications"),
        Path("/usr/share/applications"),
    ]
    for d in os.environ.get("XDG_DATA_DIRS", "").split(os.pathsep):
        if d:
            cand = Path(d) / "applications"
            if cand not in dirs:
                dirs.append(cand)
    return dirs


def scan_desktop_apps(app_dirs: list[Path] | None = None) -> list[dict[str, Any]]:
    """Scan standard XDG application directories into normalized HUD app records."""
    dirs = app_dirs if app_dirs is not None else _default_app_dirs()
    seen_ids: set[str] = set()
    apps: list[dict[str, Any]] = []

    for root in dirs:
        if not root.is_dir():
            continue
        try:
            entries = sorted(root.glob("*.desktop"))
        except OSError:
            continue
        for desktop_file in entries:
            if desktop_file.name in seen_ids:
                continue
            seen_ids.add(desktop_file.name)
            parsed = _parse_desktop_file(desktop_file)
            if parsed is not None:
                apps.append(parsed)

    apps.sort(key=lambda item: item["title"].lower())
    return apps


def _subsequence_score(needle: str, haystack: str) -> int:
    if not needle or not haystack:
        return 0
    pos = -1
    gaps = 0
    first_pos = -1
    for ch in needle:
        nxt = haystack.find(ch, pos + 1)
        if nxt == -1:
            return 0
        if first_pos == -1:
            first_pos = nxt
        elif nxt > pos + 1:
            gaps += nxt - pos - 1
        pos = nxt
    score = 460 - gaps * 8 - first_pos * 4 - max(0, len(haystack) - len(needle))
    return max(120, score)


def _score_single_token(token: str, title_l: str, sub_l: str, kw_list: list[str]) -> int:
    if title_l == token:
        return 1200
    if title_l.startswith(token):
        return 1000 - min(200, len(title_l) - len(token))
    for word in re.split(r"[\s\-_:/]+", title_l):
        if word.startswith(token):
            return 880 - min(150, len(title_l))
    idx = title_l.find(token)
    if idx != -1:
        return 740 - min(150, idx * 8)
    for kw in kw_list:
        if kw == token:
            return 680
        if kw.startswith(token):
            return 620
        if token in kw:
            return 520
    if token in sub_l:
        return 480
    subseq = _subsequence_score(token, title_l)
    if subseq > 0:
        return subseq
    return 0


def fuzzy_score(query: str, item: dict[str, Any]) -> int:
    """Compute fuzzy relevance score (>0 means match) for an application/action/page."""
    q = query.strip().lower()
    if not q:
        return 100
    title_l = str(item.get("title", "")).lower()
    sub_l = str(item.get("subtitle", "")).lower()
    kw_list = [str(k).lower() for k in item.get("keywords", [])]
    if item.get("desktop_id"):
        kw_list.append(str(item["desktop_id"]).lower())

    tokens = [t for t in q.split() if t]
    if len(tokens) <= 1:
        return _score_single_token(q, title_l, sub_l, kw_list)

    total = 0
    for tok in tokens:
        sc = _score_single_token(tok, title_l, sub_l, kw_list)
        if sc <= 0:
            return 0
        total += sc
    return total // len(tokens) + 80


def query_rag(query: str, *, top_k: int = 6, timeout: float = 4.0) -> dict[str, Any]:
    """Query k-ai-ragd over HTTP POST /v1/query on explicit user RAG trigger ONLY."""
    clean_q = query.strip()
    if clean_q.startswith("?"):
        clean_q = clean_q[1:].strip()

    if not clean_q:
        return {
            "ok": True,
            "mode": "rag",
            "available": True,
            "query": "",
            "results": [],
            "hint": "Type ? <keywords> to search indexed ~/Documents & ~/Notes.",
        }

    payload = json.dumps({"query": clean_q, "top_k": max(1, min(int(top_k), 20))}).encode("utf-8")
    req = urllib.request.Request(
        RAGD_QUERY_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {
            "ok": False,
            "mode": "rag",
            "available": False,
            "query": clean_q,
            "results": [],
            "error": str(exc),
            "hint": "Offline RAG is inactive or not indexed yet. Enable & index docs in AI साथी (/docs).",
        }

    raw_results = data.get("results") or []
    mapped: list[dict[str, Any]] = []
    for item in raw_results:
        fpath = str(item.get("path") or "")
        fname = str(item.get("filename") or (os.path.basename(fpath) if fpath else "Document"))
        page = int(item.get("page") or 1)
        snippet = str(item.get("snippet") or "").strip()
        score = float(item.get("score") or 0.0)
        mapped.append(
            {
                "id": f"rag:{item.get('doc_id', '')}:{item.get('chunk_id', '')}",
                "kind": "file",
                "title": fname,
                "subtitle": f"p.{page} · {snippet}" if snippet else fpath,
                "path": fpath,
                "page": page,
                "snippet": snippet,
                "score": score,
                "icon": "text-x-generic",
                "exec_cmd": f"xdg-open {shlex.quote(fpath)}" if fpath else "",
            }
        )

    hint = ""
    if not mapped:
        hint = "No matching indexed passages found. Index ~/Documents or ~/Notes in AI साथी (/docs)."

    return {
        "ok": bool(data.get("ok", True)),
        "mode": "rag",
        "available": True,
        "rag_mode": data.get("mode", "fts5_only"),
        "vector_ready": bool(data.get("vector_ready", False)),
        "query": clean_q,
        "results": mapped,
        "hint": hint,
    }


def _make_ai_handoff_item(prompt: str) -> dict[str, Any]:
    clean_p = prompt.strip()
    if clean_p:
        return {
            "id": "ai:handoff",
            "kind": "ai",
            "title": f"Ask AI साथी: {clean_p}",
            "subtitle": "Opens AI साथी Side Drawer on demand (0 MB idle until submitted)",
            "icon": "k-ai-assistant",
            "prompt": clean_p,
            "exec_cmd": f"/usr/bin/k-ai-drawer --prompt {shlex.quote(clean_p)}",
            "score": 1500,
        }
    return {
        "id": "ai:open",
        "kind": "ai",
        "title": "Open AI साथी",
        "subtitle": "Launch privacy-first local/hybrid AI Side Drawer (0 MB idle)",
        "icon": "k-ai-assistant",
        "prompt": "",
        "exec_cmd": "/usr/bin/k-ai-drawer",
        "score": 1500,
    }


def search(
    query: str,
    *,
    top_k: int = 10,
    app_dirs: list[Path] | None = None,
) -> dict[str, Any]:
    """Run local Command HUD search (math/GST/units + fuzzy apps/CC/actions + @ai handoff).

    Strictly 0 MB idle AI: NEVER contacts k-ai-ragd or k-ai-engine.
    """
    raw_q = query if isinstance(query, str) else ""
    stripped = raw_q.strip()

    # Handle explicit @ai prompt handoff without waking AI daemon
    if stripped.lower() == "@ai" or stripped.lower().startswith("@ai "):
        ai_prompt = stripped[3:].strip()
        ai_item = _make_ai_handoff_item(ai_prompt)
        return {
            "ok": True,
            "mode": "search",
            "query": raw_q,
            "intent": "ai",
            "math": None,
            "results": [ai_item],
        }

    # Explicit `?` prefix signals RAG intent to UI without making any network call here
    if stripped.startswith("?"):
        return {
            "ok": True,
            "mode": "search",
            "query": raw_q,
            "intent": "rag",
            "math": None,
            "results": [],
        }

    math_res = evaluate_expression(stripped) if stripped else None

    if not stripped:
        suggested = [dict(a, score=100) for a in SYSTEM_ACTIONS] + [
            dict(p, score=80) for p in CONTROL_CENTER_PAGES[:4]
        ]
        return {
            "ok": True,
            "mode": "search",
            "query": raw_q,
            "intent": "empty",
            "math": None,
            "results": suggested[: max(1, top_k)],
        }

    candidates: list[dict[str, Any]] = []
    for item in SYSTEM_ACTIONS:
        sc = fuzzy_score(stripped, item)
        if sc > 0:
            candidates.append(dict(item, score=sc + 40))

    for item in CONTROL_CENTER_PAGES:
        sc = fuzzy_score(stripped, item)
        if sc > 0:
            candidates.append(dict(item, score=sc + 20))

    for item in scan_desktop_apps(app_dirs=app_dirs):
        sc = fuzzy_score(stripped, item)
        if sc > 0:
            candidates.append(dict(item, score=sc))

    candidates.sort(key=lambda r: (-int(r.get("score", 0)), str(r.get("title", "")).lower()))
    limit = max(1, min(int(top_k), 50))
    results = candidates[:limit]

    return {
        "ok": True,
        "mode": "search",
        "query": raw_q,
        "intent": "math" if math_res else "search",
        "math": math_res,
        "results": results,
    }


def run_system_action(action: str) -> dict[str, Any]:
    """Execute a built-in HUD system action safely."""
    glass_bin = shutil.which("kushagra-glass-toggle") or "/usr/bin/kushagra-glass-toggle"
    ui_mode_bin = shutil.which("kushagra-ui-mode") or "/usr/bin/kushagra-ui-mode"
    cc_bin = shutil.which("kushagra-control-center") or "/usr/bin/kushagra-control-center"

    if action == "toggle-theme":
        is_light = True
        try:
            proc = subprocess.run(
                [glass_bin, "status", "--json"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                info = json.loads(proc.stdout)
                scheme = str(info.get("color_scheme", "")).lower()
                is_light = "light" in scheme
        except Exception:
            pass
        target = "deep" if is_light else "light"
        subprocess.Popen(
            [ui_mode_bin, "theme", target],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {"ok": True, "action": action, "target_theme": target}

    if action == "toggle-glass":
        enabled = True
        try:
            proc = subprocess.run(
                [glass_bin, "status", "--json"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                info = json.loads(proc.stdout)
                enabled = bool(info.get("enabled", True))
        except Exception:
            pass
        target = "off" if enabled else "on"
        subprocess.Popen(
            [glass_bin, target],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {"ok": True, "action": action, "target_glass": target}

    if action == "lock-screen":
        subprocess.Popen(
            ["loginctl", "lock-session"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {"ok": True, "action": action}

    if action == "health-check":
        subprocess.Popen(
            [cc_bin, "--page", "system"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {"ok": True, "action": action}

    if action == "pair-phone":
        subprocess.Popen(
            [cc_bin, "--page", "continuity"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {"ok": True, "action": action}

    return {"ok": False, "error": f"Unknown action: {action}"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kushagra-hud-cli",
        description="Kushagra OS v1.3.0 Super Command HUD CLI engine.",
    )
    parser.add_argument(
        "--mode",
        choices=["search", "math", "rag"],
        default="search",
        help="Execution mode: search (default), math (AST/GST/unit only), or rag (explicit on-demand k-ai-ragd query).",
    )
    parser.add_argument("--query", default="", help="Search query, expression, or RAG query.")
    parser.add_argument("--top-k", type=int, default=10, help="Maximum results to return.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    parser.add_argument(
        "--action",
        default="",
        choices=["", "toggle-theme", "toggle-glass", "lock-screen", "health-check", "pair-phone"],
        help="Execute a HUD system action.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.action:
        res = run_system_action(args.action)
        if args.json:
            print(json.dumps(res, ensure_ascii=False))
        else:
            print(res)
        return 0 if res.get("ok") else 1

    if args.mode == "math":
        res_math = evaluate_expression(args.query)
        payload: dict[str, Any] = (
            res_math
            if res_math is not None
            else {"ok": False, "kind": "invalid", "expression": args.query, "error": "Invalid or unsafe expression"}
        )
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        elif res_math is not None:
            print(f"{res_math['title']} ({res_math['subtitle']})")
        else:
            print("Invalid or unsafe expression")
        return 0

    if args.mode == "rag":
        res_rag = query_rag(args.query, top_k=args.top_k)
        if args.json:
            print(json.dumps(res_rag, ensure_ascii=False))
        else:
            for item in res_rag.get("results", []):
                print(f"[{item['kind']}] {item['title']} — {item['subtitle']}")
            if res_rag.get("hint"):
                print(res_rag["hint"])
        return 0

    res_search = search(args.query, top_k=args.top_k)
    if args.json:
        print(json.dumps(res_search, ensure_ascii=False))
    else:
        if res_search.get("math"):
            m = res_search["math"]
            print(f"[math] {m['title']} — {m['subtitle']}")
        for item in res_search.get("results", []):
            print(f"[{item['kind']}] {item['title']} — {item['subtitle']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
