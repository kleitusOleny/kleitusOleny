#!/usr/bin/env python3
"""Generate monochrome-red retro terminal SVG profile cards and README.md."""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import pathlib
import random
import textwrap
import urllib.error
import urllib.request
from typing import Any

try:
    from PIL import Image, ImageOps
except ImportError:
    Image = None
    ImageOps = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile.config.json"
CARDS_DIR = ROOT / "assets" / "cards"
README_PATH = ROOT / "README.md"

FONT_FAMILY = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "bg": "#0d1117",
        "surface": "#131922",
        "border": "#30363d",
        "border_accent": "#ff4d2e",
        "accent_primary": "#ff4d2e",
        "accent_alt": "#ff6b35",
        "accent_secondary": "#ff9e64",
        "text_bright": "#e6edf3",
        "text_muted": "#8b949e",
        "track": "#1c2128",
        "heatmap": ["#161b22", "#3b1712", "#7a2318", "#cf3b24", "#ff6b35"],
        "portrait_ramp": ["#1a1214", "#4a1914", "#8c2619", "#d93d26", "#ff6b35", "#ff9e64", "#e6edf3"],
        "ascii_shadow": "#7a2318",
        "scanline": "rgba(255, 77, 46, 0.14)",
        "lang_colors": {
            "Java": "#ff4d2e",
            "Kotlin": "#ff6b35",
            "Python": "#ff874d",
            "Shell": "#ff9e64",
            "Dockerfile": "#e05a3a",
            "SQL": "#c93b29",
            "TypeScript": "#ff7648",
            "JavaScript": "#ffab73",
            "Go": "#d94e34",
            "Other": "#8b949e",
        },
    },
    "light": {
        "bg": "#ffffff",
        "surface": "#f6f8fa",
        "border": "#d0d7de",
        "border_accent": "#cf222e",
        "accent_primary": "#cf222e",
        "accent_alt": "#e34c26",
        "accent_secondary": "#d96b27",
        "text_bright": "#1f2328",
        "text_muted": "#57606a",
        "track": "#eaeef2",
        "heatmap": ["#ebedf0", "#ffd7cc", "#f5a593", "#e34c26", "#a40e26"],
        "portrait_ramp": ["#f6f8fa", "#f2d6d0", "#e8a598", "#df6a52", "#e34c26", "#cf222e", "#1f2328"],
        "ascii_shadow": "#f3c7be",
        "scanline": "rgba(207, 34, 46, 0.10)",
        "lang_colors": {
            "Java": "#cf222e",
            "Kotlin": "#e34c26",
            "Python": "#d96b27",
            "Shell": "#b53624",
            "Dockerfile": "#c7432a",
            "SQL": "#9a1d22",
            "TypeScript": "#dc5834",
            "JavaScript": "#e67e45",
            "Go": "#b83a28",
            "Other": "#57606a",
        },
    },
}

PIXEL_FONT: dict[str, list[str]] = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    " ": ["000", "000", "000", "000", "000", "000", "000"],
}


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def github_graphql(query: str, variables: dict[str, Any], token: str) -> dict[str, Any]:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "oleny-profile-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def github_rest(path: str, token: str) -> Any:
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "oleny-profile-generator",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_streaks(days: list[dict[str, Any]]) -> tuple[int, int, int]:
    total = sum(d["count"] for d in days)
    longest = 0
    running = 0
    for d in days:
        if d["count"] > 0:
            running += 1
            if running > longest:
                longest = running
        else:
            running = 0

    current = 0
    # Allow today to be zero if yesterday had contributions
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["count"] > 0:
        current += 1
        idx -= 1
    return total, current, longest


def generate_mock_data(config: dict[str, Any]) -> dict[str, Any]:
    rng = random.Random(42)
    today = dt.date.today()
    start = today - dt.timedelta(days=364)
    # Align start back to Sunday
    start = start - dt.timedelta(days=(start.weekday() + 1) % 7)

    days: list[dict[str, Any]] = []
    cur = start
    while cur <= today:
        is_weekday = cur.weekday() < 5
        wave = 0.55 + 0.45 * math.sin((cur - start).days / 21.0)
        base_prob = 0.78 if is_weekday else 0.42
        if rng.random() < base_prob * wave + 0.14:
            count = rng.choices([1, 2, 3, 5, 7, 10], weights=[26, 24, 20, 15, 10, 5])[0]
        else:
            count = 0
        # Ensure a realistic recent streak
        if (today - cur).days <= 9:
            count = max(count, rng.randint(1, 6))
        days.append({"date": cur.isoformat(), "count": count})
        cur += dt.timedelta(days=1)

    total, current, longest = compute_streaks(days)

    return {
        "source": "mock",
        "stats": {
            "Commits": total,
            "PRs": 86,
            "Issues": 42,
            "Stars": sum(int(p.get("stars", 0)) for p in config.get("featured_projects", [])),
            "Repos": 28,
        },
        "languages": [
            {"name": "Java", "percent": 52.4},
            {"name": "Kotlin", "percent": 14.8},
            {"name": "SQL", "percent": 11.2},
            {"name": "Shell", "percent": 9.6},
            {"name": "Dockerfile", "percent": 6.4},
            {"name": "Python", "percent": 5.6},
        ],
        "contributions": {
            "days": days,
            "total": total,
            "current_streak": current,
            "longest_streak": longest,
        },
        "projects": config.get("featured_projects", [])[:4],
    }


def fetch_github_data(config: dict[str, Any]) -> dict[str, Any]:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    username = str(config.get("github_username", "")).strip()
    if not token or not username or username.startswith("YOUR_") or "<" in username:
        print("Info: Using mock profile data (no live GITHUB_TOKEN or placeholder username).")
        return generate_mock_data(config)

    query = """
    query($login: String!) {
      user(login: $login) {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: UPDATED_AT, direction: DESC}) {
          totalCount
          nodes {
            name
            nameWithOwner
            description
            stargazerCount
            updatedAt
            primaryLanguage { name }
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
        pullRequests(states: [OPEN, MERGED, CLOSED]) { totalCount }
        issues(states: [OPEN, CLOSED]) { totalCount }
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """

    try:
        res = github_graphql(query, {"login": username}, token)
        user = res["data"]["user"]
        repos = user["repositories"]
        stars = sum(node["stargazerCount"] for node in repos["nodes"])
        commits = (
            user["contributionsCollection"]["totalCommitContributions"]
            + user["contributionsCollection"]["restrictedContributionsCount"]
        )

        lang_bytes: dict[str, int] = {}
        for node in repos["nodes"]:
            for edge in node["languages"]["edges"]:
                name = edge["node"]["name"]
                lang_bytes[name] = lang_bytes.get(name, 0) + int(edge["size"])

        total_bytes = sum(lang_bytes.values()) or 1
        top_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:6]
        languages = [
            {"name": name, "percent": round((size / total_bytes) * 100, 1)}
            for name, size in top_langs
        ]

        days: list[dict[str, Any]] = []
        for week in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in week["contributionDays"]:
                days.append({"date": d["date"], "count": int(d["contributionCount"])})

        total, current, longest = compute_streaks(days)

        configured_projects = config.get("featured_projects", [])[:4]
        has_placeholders = (not configured_projects) or all(
            str(p.get("repo", "")).startswith("owner/repo-") for p in configured_projects
        )
        projects: list[dict[str, Any]] = []
        if has_placeholders:
            candidates = [
                n for n in repos["nodes"]
                if str(n.get("name", "")).lower() != username.lower()
            ]
            candidates.sort(
                key=lambda n: (int(n.get("stargazerCount", 0)), str(n.get("updatedAt", ""))),
                reverse=True,
            )
            for node in candidates[:4]:
                pl = node.get("primaryLanguage") or {}
                projects.append(
                    {
                        "repo": node.get("nameWithOwner") or f"{username}/{node.get('name', 'repo')}",
                        "description": node.get("description") or "No description provided.",
                        "language": pl.get("name") or "Other",
                        "stars": int(node.get("stargazerCount", 0)),
                    }
                )
        else:
            for item in configured_projects:
                repo_full = str(item.get("repo", "")).strip()
                if "/" in repo_full and not repo_full.startswith("owner/repo-"):
                    try:
                        info = github_rest(f"/repos/{repo_full}", token)
                        projects.append(
                            {
                                "repo": info.get("full_name", repo_full),
                                "description": info.get("description") or item.get("description", ""),
                                "language": info.get("language") or item.get("language", "Java"),
                                "stars": int(info.get("stargazers_count", 0)),
                            }
                        )
                        continue
                    except (urllib.error.URLError, KeyError, ValueError):
                        pass
                projects.append(item)

        return {
            "source": "github-api",
            "stats": {
                "Commits": commits,
                "PRs": int(user["pullRequests"]["totalCount"]),
                "Issues": int(user["issues"]["totalCount"]),
                "Stars": stars,
                "Repos": int(repos["totalCount"]),
            },
            "languages": languages,
            "contributions": {
                "days": days,
                "total": total,
                "current_streak": current,
                "longest_streak": longest,
            },
            "projects": projects,
        }
    except Exception as exc:
        print(f"Warning: GitHub API fetch failed ({exc}). Falling back to mock data.")
        return generate_mock_data(config)


def card_frame(
    width: int,
    height: int,
    theme: dict[str, Any],
    command: str | None = None,
    right_label: str | None = None,
    border_accent: bool = False,
) -> list[str]:
    border_color = theme["border_accent"] if border_accent else theme["border"]
    parts = [
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" fill="{theme["bg"]}" stroke="{border_color}" stroke-width="1"/>',
    ]
    if command:
        parts.extend(
            [
                f'<circle cx="22" cy="22" r="4.5" fill="{theme["accent_primary"]}"/>',
                f'<circle cx="37" cy="22" r="4.5" fill="{theme["accent_alt"]}" fill-opacity="0.75"/>',
                f'<circle cx="52" cy="22" r="4.5" fill="{theme["accent_secondary"]}" fill-opacity="0.55"/>',
                f'<text x="70" y="26" font-family="{FONT_FAMILY}" font-size="13" font-weight="600" fill="{theme["accent_primary"]}">$ <tspan fill="{theme["text_bright"]}">{esc(command)}</tspan></text>',
                f'<line x1="16" y1="40" x2="{width - 16}" y2="40" stroke="{theme["border"]}" stroke-width="1"/>',
            ]
        )
        if right_label:
            parts.append(
                f'<text x="{width - 20}" y="26" text-anchor="end" font-family="{FONT_FAMILY}" font-size="11" fill="{theme["text_muted"]}">{esc(right_label)}</text>'
            )
    return parts


def portrait_matrix(avatar_path: pathlib.Path, cols: int = 46, rows: int = 38) -> tuple[list[list[float]], bool]:
    """Return normalized ink/tone matrix (-1 for transparent bg, 0..1 for subject)."""
    if avatar_path.exists() and Image is not None and ImageOps is not None:
        rgb = Image.open(avatar_path).convert("RGB")
        rgb = ImageOps.fit(rgb, (cols, rows), method=Image.Resampling.LANCZOS)
        gray = ImageOps.autocontrast(rgb.convert("L"), cutoff=1)
        px_rgb = rgb.load()
        px_gray = gray.load()

        # Detect if image corners are predominantly pure white (illustration cutout)
        corners = [
            px_rgb[0, 0],
            px_rgb[cols - 1, 0],
            px_rgb[0, rows - 1],
            px_rgb[cols - 1, rows - 1],
        ]
        white_corners = sum(1 for r, g, b in corners if r > 240 and g > 240 and b > 240)
        is_white_bg = white_corners >= 2

        mat: list[list[float]] = []
        for y in range(rows):
            row: list[float] = []
            for x in range(cols):
                r, g, b = px_rgb[x, y]
                lum = px_gray[x, y] / 255.0
                sat = (max(r, g, b) - min(r, g, b)) / 255.0
                if is_white_bg and r > 242 and g > 242 and b > 242 and sat < 0.06:
                    row.append(-1.0)
                else:
                    # Emphasize midtones and dark linework nicely
                    ink = 1.0 - lum
                    row.append(max(0.05, min(1.0, ink ** 0.85)))
            mat.append(row)
        return mat, True

    # Procedural halftone terminal portrait fallback when assets/avatar.jpg is missing
    mat = []
    cx = (cols - 1) / 2.0
    for y in range(rows):
        row = []
        ny = y / (rows - 1)
        for x in range(cols):
            nx = (x - cx) / cx
            # Head silhouette
            head = ((nx / 0.38) ** 2 + ((ny - 0.35) / 0.24) ** 2) <= 1.0
            # Shoulders silhouette
            shoulders = ((nx / 0.72) ** 2 + ((ny - 1.02) / 0.42) ** 2) <= 1.0 and ny >= 0.62
            # Subtle collar / visor highlight
            visor = head and (0.28 <= ny <= 0.38) and (abs(nx) <= 0.24)
            halo = math.exp(-((nx / 0.62) ** 2 + ((ny - 0.42) / 0.42) ** 2) * 1.9)
            if visor:
                val = 0.96 - 0.25 * abs(nx)
            elif head:
                val = 0.72 - 0.25 * math.hypot(nx * 1.2, (ny - 0.30) * 1.6)
            elif shoulders:
                val = 0.56 - 0.28 * abs(nx)
                if abs(nx) < 0.08 and ny < 0.78:
                    val = 0.82
            else:
                # Faint scanline halftone grid
                grid_pulse = 0.14 if (x + y) % 2 == 0 else 0.05
                val = grid_pulse + halo * 0.20
            row.append(max(0.0, min(1.0, val)))
        mat.append(row)
    return mat, False


def render_banner(config: dict[str, Any], theme_name: str, theme: dict[str, Any]) -> str:
    width, height = 900, 268
    display_name = str(config.get("display_name", "Oleny")).upper()
    bio = str(config.get("bio", "Java Developer building backend systems and developer tools."))
    avatar_rel = str(config.get("avatar_path", "assets/avatar.jpg"))
    cols, rows = 46, 38
    mat, has_real_avatar = portrait_matrix(ROOT / avatar_rel, cols=cols, rows=rows)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(display_name)} profile banner">',
        "<defs>",
        f'<clipPath id="portrait-clip-{theme_name}"><rect x="24" y="24" width="244" height="220" rx="8"/></clipPath>',
        f'<linearGradient id="accent-bar-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">',
        f'<stop offset="0%" stop-color="{theme["accent_primary"]}"/>',
        f'<stop offset="60%" stop-color="{theme["accent_alt"]}"/>',
        f'<stop offset="100%" stop-color="{theme["accent_secondary"]}"/>',
        "</linearGradient>",
        f'<linearGradient id="scan-grad-{theme_name}" x1="0%" y1="0%" x2="0%" y2="100%">',
        f'<stop offset="0%" stop-color="{theme["accent_primary"]}" stop-opacity="0"/>',
        f'<stop offset="50%" stop-color="{theme["accent_primary"]}" stop-opacity="0.22"/>',
        f'<stop offset="100%" stop-color="{theme["accent_primary"]}" stop-opacity="0"/>',
        "</linearGradient>",
        "<style>",
        f".glitch-name-{theme_name} {{ animation: settle-{theme_name} 2.6s ease-out 1 forwards; }}",
        f"@keyframes settle-{theme_name} {{",
        "  0% { opacity: 0.25; transform: translateX(-6px); }",
        "  18% { opacity: 0.9; transform: translateX(4px); }",
        "  32% { opacity: 0.6; transform: translateX(-2px); }",
        "  50% { opacity: 1; transform: translateX(1px); }",
        "  100% { opacity: 1; transform: translateX(0px); }",
        "}",
        f".cursor-{theme_name} {{ animation: blink-{theme_name} 1.1s steps(2, start) infinite; }}",
        f"@keyframes blink-{theme_name} {{ to {{ opacity: 0; }} }}",
        "</style>",
        "</defs>",
    ]
    parts.extend(card_frame(width, height, theme))

    # Subtle top accent bar
    parts.append(f'<rect x="1" y="1" width="{width - 2}" height="3" rx="1.5" fill="url(#accent-bar-{theme_name})"/>')

    # Portrait box
    parts.append(f'<rect x="24" y="24" width="244" height="220" rx="8" fill="{theme["surface"]}" stroke="{theme["border"]}" stroke-width="1"/>')
    ascii_chars = " .:-=+*#%@"
    ramp = theme["portrait_ramp"]
    px0, py0 = 28, 28
    cell_w = 236.0 / cols
    cell_h = 200.0 / rows
    parts.append(f'<g clip-path="url(#portrait-clip-{theme_name})">')
    for y, row in enumerate(mat):
        for x, raw in enumerate(row):
            if raw < 0:
                continue
            tone = raw
            # Dark mode: high ink (dark lines/horns/eyes) glows brighter in red-orange-white;
            # Light mode: high ink renders darker crimson/charcoal.
            if theme_name == "dark":
                idx = min(len(ramp) - 1, max(1, int(tone * (len(ramp) - 1)) + 1))
            else:
                idx = min(len(ramp) - 1, max(1, int(tone * (len(ramp) - 1)) + 1))
            ch_idx = min(len(ascii_chars) - 1, int(tone * (len(ascii_chars) - 1)))
            cx = px0 + x * cell_w + cell_w / 2
            cy = py0 + y * cell_h + cell_h / 2
            radius = 0.65 + tone * 1.95
            color = ramp[idx]
            if tone > 0.78:
                parts.append(
                    f'<text x="{cx:.1f}" y="{cy + 2.2:.1f}" text-anchor="middle" font-family="{FONT_FAMILY}" font-size="6.5" font-weight="700" fill="{color}">{esc(ascii_chars[ch_idx])}</text>'
                )
            elif tone > 0.08:
                parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.2f}" fill="{color}"/>')
    # Subtle animated scanline sweeping the portrait once
    parts.append(
        f'<rect x="24" y="24" width="244" height="26" fill="url(#scan-grad-{theme_name})">'
        '<animate attributeName="y" from="-20" to="250" dur="3.4s" repeatCount="indefinite"/>'
        "</rect>"
    )
    parts.append("</g>")

    tag = "avatar.jpg" if has_real_avatar else "avatar.halftone"
    parts.append(
        f'<text x="34" y="236" font-family="{FONT_FAMILY}" font-size="9.5" fill="{theme["text_muted"]}">[{esc(tag)}]</text>'
    )

    # Right panel header prompt
    rx = 296
    parts.append(
        f'<text x="{rx}" y="48" font-family="{FONT_FAMILY}" font-size="12.5" fill="{theme["text_muted"]}">'
        f'<tspan fill="{theme["accent_primary"]}" font-weight="700">oleny@terminal</tspan>:<tspan fill="{theme["accent_secondary"]}">~</tspan>$ whoami --banner'
        '<tspan class="cursor-' + theme_name + f'" fill="{theme["accent_primary"]}"> _</tspan>'
        "</text>"
    )

    # Block-pixel ASCII art for display name
    px_size = 12
    px_gap = 2
    step = px_size + px_gap
    cursor_x = rx
    start_y = 74
    glyph_shadow: list[str] = []
    glyph_main: list[str] = []

    for ch in display_name:
        grid = PIXEL_FONT.get(ch, PIXEL_FONT[" "])
        cols_count = len(grid[0])
        for gy, line in enumerate(grid):
            for gx, bit in enumerate(line):
                if bit == "1":
                    bx = cursor_x + gx * step
                    by = start_y + gy * step
                    # Row gradient from primary red to warm orange
                    if gy <= 1:
                        fill = theme["accent_primary"]
                    elif gy <= 4:
                        fill = theme["accent_alt"]
                    else:
                        fill = theme["accent_secondary"]
                    glyph_shadow.append(
                        f'<rect x="{bx + 3}" y="{by + 3}" width="{px_size}" height="{px_size}" rx="2" fill="{theme["ascii_shadow"]}"/>'
                    )
                    glyph_main.append(
                        f'<rect x="{bx}" y="{by}" width="{px_size}" height="{px_size}" rx="2" fill="{fill}"/>'
                    )
        cursor_x += (cols_count + 1) * step + 4

    parts.append(f'<g opacity="0.55">{"".join(glyph_shadow)}</g>')
    parts.append(f'<g class="glitch-name-{theme_name}">{"".join(glyph_main)}</g>')

    # Horizontal divider below name
    parts.append(f'<line x1="{rx}" y1="188" x2="{width - 28}" y2="188" stroke="{theme["border"]}" stroke-width="1"/>')

    # Bio tagline (wrapped cleanly)
    bio_lines = textwrap.wrap(bio, width=62)[:2]
    for i, line in enumerate(bio_lines):
        parts.append(
            f'<text x="{rx}" y="{212 + i * 20}" font-family="{FONT_FAMILY}" font-size="13.5" fill="{theme["text_bright"]}">'
            f'{esc(line)}</text>'
        )

    parts.append(
        f'<text x="{width - 28}" y="246" text-anchor="end" font-family="{FONT_FAMILY}" font-size="10.5" fill="{theme["text_muted"]}">'
        "MODE: MONOCHROME-RED // UTF-8"
        "</text>"
    )
    parts.append("</svg>")
    return "\n".join(parts)


def render_git_log(config: dict[str, Any], theme_name: str, theme: dict[str, Any]) -> str:
    entries = config.get("timeline", [])
    width = 900
    row_h = 62
    height = 66 + len(entries) * row_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Career timeline git log">',
    ]
    parts.extend(card_frame(width, height, theme, command="git log --graph", right_label=f"{len(entries)} commits"))

    line_x = 46
    top_y = 76
    bottom_y = top_y + (len(entries) - 1) * row_h if len(entries) > 1 else top_y
    if len(entries) > 1:
        parts.append(
            f'<line x1="{line_x}" y1="{top_y}" x2="{line_x}" y2="{bottom_y}" stroke="{theme["accent_alt"]}" stroke-width="2" stroke-opacity="0.55"/>'
        )

    accent_map = {
        "primary": theme["accent_primary"],
        "secondary": theme["accent_secondary"],
        "muted": theme["text_muted"],
    }

    for i, entry in enumerate(entries):
        cy = top_y + i * row_h
        dot_color = accent_map.get(entry.get("accent", "primary"), theme["accent_primary"])
        branch = str(entry.get("branch", "main"))
        commit_hash = str(entry.get("hash", "0000000"))
        title = str(entry.get("title", ""))
        detail = str(entry.get("detail", ""))
        date = str(entry.get("date", ""))

        # Outer halo for HEAD commit
        if i == 0:
            parts.append(f'<circle cx="{line_x}" cy="{cy}" r="11" fill="{dot_color}" fill-opacity="0.22"/>')
        parts.append(f'<circle cx="{line_x}" cy="{cy}" r="6" fill="{dot_color}" stroke="{theme["bg"]}" stroke-width="2"/>')

        # Commit hash
        parts.append(
            f'<text x="74" y="{cy + 4}" font-family="{FONT_FAMILY}" font-size="12.5" font-weight="600" fill="{theme["accent_secondary"]}">{esc(commit_hash)}</text>'
        )

        # Branch badge
        badge_x = 142
        badge_w = max(56, len(branch) * 8 + 18)
        parts.append(
            f'<rect x="{badge_x}" y="{cy - 11}" width="{badge_w}" height="20" rx="4" fill="{dot_color}" fill-opacity="0.16" stroke="{dot_color}" stroke-opacity="0.55" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{badge_x + badge_w / 2}" y="{cy + 3}" text-anchor="middle" font-family="{FONT_FAMILY}" font-size="11" font-weight="600" fill="{dot_color}">{esc(branch)}</text>'
        )

        # Title + detail
        tx = badge_x + badge_w + 16
        parts.append(
            f'<text x="{tx}" y="{cy - 1}" font-family="{FONT_FAMILY}" font-size="13.5" font-weight="700" fill="{theme["text_bright"]}">{esc(title)}</text>'
        )
        parts.append(
            f'<text x="{tx}" y="{cy + 17}" font-family="{FONT_FAMILY}" font-size="11.5" fill="{theme["text_muted"]}">{esc(detail)}</text>'
        )

        if date:
            parts.append(
                f'<text x="{width - 26}" y="{cy + 4}" text-anchor="end" font-family="{FONT_FAMILY}" font-size="12" fill="{theme["text_muted"]}">{esc(date)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def stack_icon_svg(name: str, cx: float, cy: float, color: str) -> str:
    key = name.lower()
    if "java" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M5 12h14v5a5 5 0 0 1-5 5H10a5 5 0 0 1-5-5v-5z"/>'
            '<path d="M19 13h2a2.5 2.5 0 0 1 0 5h-2"/>'
            '<path d="M9 8c0-2 2-2 2-4"/>'
            '<path d="M14 8c0-2 2-2 2-4"/>'
            '<line x1="4" y1="25" x2="22" y2="25"/>'
            "</g>"
        )
    if "spring" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M22 5C11 5 5 11 5 22c11 0 17-6 17-17z"/>'
            '<path d="M5 22L16 11"/>'
            "</g>"
        )
    if "maven" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M4 22V6l10 8 10-8v16"/>'
            '<path d="M9 22v-6"/>'
            '<path d="M19 22v-6"/>'
            "</g>"
        )
    if "gradle" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M6 19a8 8 0 0 1 13-6l3-3 2 2-3 3a8 8 0 0 1-2 4H6z"/>'
            '<line x1="9" y1="19" x2="9" y2="23"/>'
            '<line x1="17" y1="19" x2="17" y2="23"/>'
            "</g>"
        )
    if "postgres" in key or "mysql" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<ellipse cx="14" cy="7" rx="9" ry="3.5"/>'
            '<path d="M5 7v14c0 1.9 4 3.5 9 3.5s9-1.6 9-3.5V7"/>'
            '<path d="M5 14c0 1.9 4 3.5 9 3.5s9-1.6 9-3.5"/>'
            "</g>"
        )
    if "python" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M14 3c-4 0-4.5 1.8-4.5 4v2h9v1.5H7.5C4.5 10.5 3 12 3 15s1.5 4.5 4.5 4.5H9v-3c0-2 1.5-3.5 3.5-3.5h5c2 0 3.5-1.5 3.5-3.5V7c0-2.2-1.5-4-7-4z"/>'
            '<path d="M14 25c4 0 4.5-1.8 4.5-4v-2h-9v-1.5h11c3 0 4.5-1.5 4.5-4.5s-1.5-4.5-4.5-4.5H19v3c0 2-1.5 3.5-3.5 3.5h-5c-2 0-3.5 1.5-3.5 3.5V21c0 2.2 1.5 4 7 4z"/>'
            f'<circle cx="11.5" cy="6.2" r="0.9" fill="{color}" stroke="none"/>'
            f'<circle cx="16.5" cy="21.8" r="0.9" fill="{color}" stroke="none"/>'
            "</g>"
        )
    if "redis" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<polygon points="14,4 25,9.5 14,15 3,9.5"/>'
            '<polyline points="3,14.5 14,20 25,14.5"/>'
            '<polyline points="3,19.5 14,25 25,19.5"/>'
            "</g>"
        )
    if "docker" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<rect x="5" y="10" width="4" height="4"/>'
            '<rect x="10" y="10" width="4" height="4"/>'
            '<rect x="15" y="10" width="4" height="4"/>'
            '<rect x="10" y="5" width="4" height="4"/>'
            '<path d="M3 15h19c0 5-4 8-10 8S3 20 3 15z"/>'
            '<circle cx="24" cy="14" r="1.5"/>'
            "</g>"
        )
    if "kubernetes" in key or "k8s" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<polygon points="14,3 23,8 25,18 18,25 10,25 3,18 5,8"/>'
            '<circle cx="14" cy="14" r="4"/>'
            '<line x1="14" y1="3" x2="14" y2="10"/>'
            '<line x1="14" y1="18" x2="14" y2="25"/>'
            '<line x1="5" y1="8" x2="10.5" y2="12"/>'
            '<line x1="23" y1="8" x2="17.5" y2="12"/>'
            "</g>"
        )
    if key == "git":
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="8" cy="7" r="2.5"/>'
            '<circle cx="8" cy="21" r="2.5"/>'
            '<circle cx="20" cy="11" r="2.5"/>'
            '<line x1="8" y1="9.5" x2="8" y2="18.5"/>'
            '<path d="M20 13.5c0 4-6 3-12 5"/>'
            "</g>"
        )
    if "linux" in key:
        return (
            f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<rect x="3" y="5" width="22" height="18" rx="3"/>'
            '<polyline points="8,11 12,14 8,17"/>'
            '<line x1="14" y1="17" x2="20" y2="17"/>'
            "</g>"
        )
    return (
        f'<g transform="translate({cx - 14},{cy - 14})" fill="none" stroke="{color}" stroke-width="1.8">'
        '<rect x="4" y="4" width="20" height="20" rx="4"/>'
        "</g>"
    )


def render_icpc(config: dict[str, Any], theme_name: str, theme: dict[str, Any]) -> str:
    icpc = config.get("icpc", {})
    width, height = 900, 368
    role = str(icpc.get("role", "ICPC Contestant"))
    handle_name = str(icpc.get("handle_name", config.get("display_name", "Oleny")))
    university = str(icpc.get("university", ""))
    contests_count = str(icpc.get("contests_count", "8"))
    main_lang = str(icpc.get("main_lang", "Java / Python"))
    focus = str(icpc.get("focus", "Segment Tree, DP, Math"))
    best_regional = str(icpc.get("best_regional", ""))
    practice_repo = str(icpc.get("practice_repo", ""))
    seasons = icpc.get("seasons", [])
    topics = icpc.get("topics", [])[:3]

    right_hdr = f"{handle_name} // {university}" if university else handle_name

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="ICPC competitive programming profile">',
        "<defs>",
        f'<linearGradient id="icpc-bar-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">',
        f'<stop offset="0%" stop-color="{theme["accent_primary"]}"/>',
        f'<stop offset="60%" stop-color="{theme["accent_alt"]}"/>',
        f'<stop offset="100%" stop-color="{theme["accent_secondary"]}"/>',
        "</linearGradient>",
        "</defs>",
    ]
    parts.extend(card_frame(width, height, theme, command="./icpc --profile", right_label=right_hdr))

    # Top KPI strip (4 compact terminal boxes)
    kpis = [
        ("ROLE", role, 12.2),
        ("CONTESTS", contests_count, 12.2),
        ("MAIN LANG", main_lang, 12.2),
        ("FOCUS", focus, 11.0),
    ]
    kpi_w = 204
    kpi_gap = 12
    kpi_x0 = 24
    kpi_y = 54
    for i, (label, val, fs) in enumerate(kpis):
        kx = kpi_x0 + i * (kpi_w + kpi_gap)
        parts.append(
            f'<rect x="{kx}" y="{kpi_y}" width="{kpi_w}" height="48" rx="6" fill="{theme["surface"]}" stroke="{theme["border"]}" stroke-width="1"/>'
        )
        parts.append(
            f'<rect x="{kx}" y="{kpi_y}" width="3" height="48" rx="1.5" fill="{theme["accent_primary"] if i % 2 == 0 else theme["accent_secondary"]}"/>'
        )
        parts.append(
            f'<text x="{kx + 14}" y="{kpi_y + 18}" font-family="{FONT_FAMILY}" font-size="9.5" font-weight="600" fill="{theme["text_muted"]}">{esc(label)}</text>'
        )
        parts.append(
            f'<text x="{kx + 14}" y="{kpi_y + 37}" font-family="{FONT_FAMILY}" font-size="{fs}" font-weight="700" fill="{theme["text_bright"]}">{esc(val)}</text>'
        )

    def draw_contest_row(rx: int, y: int, rw: int, entry: dict[str, Any]) -> None:
        tag = str(entry.get("tag", "CON"))
        event = str(entry.get("event", ""))
        rank = str(entry.get("rank", ""))
        note = str(entry.get("note", ""))
        if tag == "REG":
            tag_color = theme["accent_primary"]
        elif tag == "NAT":
            tag_color = theme["accent_alt"]
        else:
            tag_color = theme["accent_secondary"]

        parts.append(
            f'<rect x="{rx}" y="{y}" width="{rw}" height="28" rx="5" fill="{theme["surface"]}" stroke="{theme["border"]}" stroke-width="1"/>'
        )
        parts.append(
            f'<rect x="{rx + 6}" y="{y + 5.5}" width="38" height="17" rx="3" fill="{tag_color}" fill-opacity="0.16" stroke="{tag_color}" stroke-opacity="0.55" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{rx + 25}" y="{y + 17.5}" text-anchor="middle" font-family="{FONT_FAMILY}" font-size="9.5" font-weight="700" fill="{tag_color}">{esc(tag)}</text>'
        )
        parts.append(
            f'<text x="{rx + 54}" y="{y + 17.5}" font-family="{FONT_FAMILY}" font-size="11.2" font-weight="600" fill="{theme["text_bright"]}">{esc(event)}</text>'
        )
        rank_text = f"{rank} | {note}" if note else rank
        parts.append(
            f'<text x="{rx + rw - 10}" y="{y + 17.5}" text-anchor="end" font-family="{FONT_FAMILY}" font-size="10.2" font-weight="600" fill="{tag_color if tag == "REG" else theme["text_muted"]}">{esc(rank_text)}</text>'
        )

    # Vertical divider between seasons
    parts.append(f'<line x1="450" y1="118" x2="450" y2="322" stroke="{theme["border"]}" stroke-width="1" stroke-dasharray="3,4"/>')

    # Left column: 2026-2027 Season + Core Focus bars
    col_l_x = 24
    col_w = 408
    if len(seasons) >= 1:
        s1 = seasons[0]
        parts.append(
            f'<text x="{col_l_x}" y="132" font-family="{FONT_FAMILY}" font-size="11" font-weight="700" fill="{theme["accent_secondary"]}">// {esc(s1.get("label", "2026-2027"))}</text>'
        )
        parts.append(
            f'<text x="{col_l_x + col_w}" y="132" text-anchor="end" font-family="{FONT_FAMILY}" font-size="9.5" fill="{theme["text_muted"]}">{esc(s1.get("team_note", ""))}</text>'
        )
        for idx, entry in enumerate(s1.get("entries", [])[:3]):
            draw_contest_row(col_l_x, 144 + idx * 34, col_w, entry)

    # Left bottom: Core Focus bars
    parts.append(
        f'<text x="{col_l_x}" y="264" font-family="{FONT_FAMILY}" font-size="10.5" font-weight="700" fill="{theme["accent_secondary"]}">// CORE FOCUS</text>'
    )
    ty0 = 276
    for i, item in enumerate(topics):
        name = str(item.get("name", ""))
        detail = str(item.get("detail", ""))
        lvl = max(0, min(100, int(item.get("level", 75))))
        y = ty0 + i * 19
        parts.append(
            f'<text x="{col_l_x}" y="{y + 6}" font-family="{FONT_FAMILY}" font-size="10" font-weight="600" fill="{theme["text_bright"]}">{esc(name)}'
            f' <tspan font-weight="400" font-size="9" fill="{theme["text_muted"]}">({esc(detail)})</tspan></text>'
        )
        bar_x = col_l_x + 258
        bar_w = col_w - 258
        fill_w = max(8.0, (lvl / 100.0) * bar_w)
        parts.append(f'<rect x="{bar_x}" y="{y - 1}" width="{bar_w}" height="6" rx="3" fill="{theme["track"]}"/>')
        parts.append(f'<rect x="{bar_x}" y="{y - 1}" width="{fill_w:.1f}" height="6" rx="3" fill="url(#icpc-bar-{theme_name})"/>')

    # Right column: 2025-2026 Season (all 5 contests)
    col_r_x = 468
    if len(seasons) >= 2:
        s2 = seasons[1]
        parts.append(
            f'<text x="{col_r_x}" y="132" font-family="{FONT_FAMILY}" font-size="11" font-weight="700" fill="{theme["accent_secondary"]}">// {esc(s2.get("label", "2025-2026"))}</text>'
        )
        parts.append(
            f'<text x="{col_r_x + col_w}" y="132" text-anchor="end" font-family="{FONT_FAMILY}" font-size="9.5" fill="{theme["text_muted"]}">Team: {esc(s2.get("team_note", ""))}</text>'
        )
        for idx, entry in enumerate(s2.get("entries", [])[:5]):
            draw_contest_row(col_r_x, 144 + idx * 34, col_w, entry)

    # Bottom status line
    parts.append(f'<line x1="24" y1="334" x2="{width - 24}" y2="334" stroke="{theme["border"]}" stroke-width="1"/>')
    parts.append(
        f'<text x="26" y="353" font-family="{FONT_FAMILY}" font-size="11" fill="{theme["text_muted"]}">'
        f'verdict: <tspan fill="{theme["accent_primary"]}" font-weight="700">[AC]</tspan>'
        f'   |   lang: <tspan fill="{theme["text_bright"]}">{esc(main_lang)}</tspan>'
        + (f'   |   best regional: <tspan fill="{theme["accent_secondary"]}" font-weight="600">{esc(best_regional)}</tspan>' if best_regional else "")
        + "</text>"
    )
    if practice_repo:
        parts.append(
            f'<text x="{width - 26}" y="353" text-anchor="end" font-family="{FONT_FAMILY}" font-size="10.5" fill="{theme["text_muted"]}">'
            f'practice: <tspan fill="{theme["accent_secondary"]}" font-weight="600">{esc(practice_repo)}</tspan>'
            "</text>"
        )

    parts.append("</svg>")
    return "\n".join(parts)


def render_stack(config: dict[str, Any], theme_name: str, theme: dict[str, Any]) -> str:
    items = list(config.get("tech_stack", []))
    cols = 5
    rows = max(1, math.ceil(len(items) / cols))
    width = 900
    cell_w = 162
    cell_h = 84
    gap_x = 12
    gap_y = 12
    start_x = (width - (cols * cell_w + (cols - 1) * gap_x)) / 2
    start_y = 58
    height = int(start_y + rows * cell_h + (rows - 1) * gap_y + 22)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Technology stack grid">',
    ]
    parts.extend(card_frame(width, height, theme, command="ls stack/", right_label=f"{len(items)} items"))

    for i, name in enumerate(items):
        r = i // cols
        c = i % cols
        x = start_x + c * (cell_w + gap_x)
        y = start_y + r * (cell_h + gap_y)
        cx = x + cell_w / 2
        icon_color = theme["accent_primary"] if i % 2 == 0 else theme["accent_alt"]
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_w}" height="{cell_h}" rx="7" fill="{theme["surface"]}" stroke="{theme["border"]}" stroke-width="1"/>'
        )
        parts.append(stack_icon_svg(name, cx, y + 32, icon_color))
        parts.append(
            f'<text x="{cx:.1f}" y="{y + 68:.1f}" text-anchor="middle" font-family="{FONT_FAMILY}" font-size="12" font-weight="600" fill="{theme["text_bright"]}">{esc(name)}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def render_stats(data: dict[str, Any], theme_name: str, theme: dict[str, Any]) -> str:
    width, height = 442, 246
    stats: dict[str, int] = data["stats"]
    keys = ["Commits", "PRs", "Issues", "Stars", "Repos"]
    values = [int(stats.get(k, 0)) for k in keys]
    max_val = max(values) if values and max(values) > 0 else 1

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="GitHub statistics bar chart">',
        "<defs>",
        f'<linearGradient id="vbar-{theme_name}" x1="0%" y1="0%" x2="0%" y2="100%">',
        f'<stop offset="0%" stop-color="{theme["accent_secondary"]}"/>',
        f'<stop offset="50%" stop-color="{theme["accent_alt"]}"/>',
        f'<stop offset="100%" stop-color="{theme["accent_primary"]}"/>',
        "</linearGradient>",
        "</defs>",
    ]
    parts.extend(card_frame(width, height, theme, command="git stats", right_label=data["source"]))

    base_y = 198
    chart_h = 118
    bar_w = 46
    spacing = 32
    total_w = len(keys) * bar_w + (len(keys) - 1) * spacing
    start_x = (width - total_w) / 2

    # Horizontal baseline & guide lines
    for frac in (0.33, 0.66, 1.0):
        gy = base_y - chart_h * frac
        parts.append(
            f'<line x1="28" y1="{gy:.1f}" x2="{width - 28}" y2="{gy:.1f}" stroke="{theme["border"]}" stroke-width="1" stroke-dasharray="3,4" stroke-opacity="0.7"/>'
        )
    parts.append(f'<line x1="28" y1="{base_y}" x2="{width - 28}" y2="{base_y}" stroke="{theme["border"]}" stroke-width="1"/>')

    for i, (label, val) in enumerate(zip(keys, values)):
        x = start_x + i * (bar_w + spacing)
        bh = max(6.0, (val / max_val) * chart_h)
        by = base_y - bh
        parts.append(f'<rect x="{x:.1f}" y="{by:.1f}" width="{bar_w}" height="{bh:.1f}" rx="4" fill="url(#vbar-{theme_name})"/>')
        parts.append(
            f'<text x="{x + bar_w / 2:.1f}" y="{by - 8:.1f}" text-anchor="middle" font-family="{FONT_FAMILY}" font-size="11.5" font-weight="700" fill="{theme["text_bright"]}">{val:,}</text>'
        )
        parts.append(
            f'<text x="{x + bar_w / 2:.1f}" y="{base_y + 20}" text-anchor="middle" font-family="{FONT_FAMILY}" font-size="11" fill="{theme["text_muted"]}">{esc(label)}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def render_languages(data: dict[str, Any], theme_name: str, theme: dict[str, Any]) -> str:
    width, height = 442, 246
    languages = data.get("languages", [])[:6]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Top programming languages">',
    ]
    parts.extend(card_frame(width, height, theme, command="cloc --languages", right_label="by bytes"))

    start_y = 66
    row_h = 28
    label_x = 24
    bar_x = 126
    bar_max_w = 236
    palette_cycle = [
        theme["accent_primary"],
        theme["accent_alt"],
        theme["accent_secondary"],
        theme["accent_primary"],
        theme["accent_alt"],
        theme["text_muted"],
    ]

    for i, item in enumerate(languages):
        name = str(item.get("name", "Other"))
        pct = float(item.get("percent", 0.0))
        y = start_y + i * row_h
        color = palette_cycle[i % len(palette_cycle)]
        bw = max(4.0, (min(100.0, pct) / 100.0) * bar_max_w)

        parts.append(
            f'<text x="{label_x}" y="{y + 11}" font-family="{FONT_FAMILY}" font-size="11.5" font-weight="600" fill="{theme["text_bright"]}">{esc(name)}</text>'
        )
        parts.append(f'<rect x="{bar_x}" y="{y}" width="{bar_max_w}" height="14" rx="4" fill="{theme["track"]}"/>')
        parts.append(f'<rect x="{bar_x}" y="{y}" width="{bw:.1f}" height="14" rx="4" fill="{color}"/>')
        parts.append(
            f'<text x="{width - 24}" y="{y + 11}" text-anchor="end" font-family="{FONT_FAMILY}" font-size="11.5" fill="{theme["text_muted"]}">{pct:.1f}%</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def render_heatmap(data: dict[str, Any], theme_name: str, theme: dict[str, Any]) -> str:
    contrib = data["contributions"]
    days: list[dict[str, Any]] = contrib["days"]
    total = int(contrib["total"])
    current_streak = int(contrib["current_streak"])
    longest_streak = int(contrib["longest_streak"])

    # Group into 52-53 columns (weeks)
    weeks: list[list[dict[str, Any]]] = []
    week: list[dict[str, Any]] = []
    for d in days:
        week.append(d)
        if len(week) == 7:
            weeks.append(week)
            week = []
    if week:
        weeks.append(week)
    weeks = weeks[-52:]

    width, height = 900, 226
    cell = 12
    gap = 3
    step = cell + gap
    grid_x = 58
    grid_y = 74
    ramp = theme["heatmap"]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Contribution heatmap">',
    ]
    parts.extend(
        card_frame(
            width,
            height,
            theme,
            command='git log --since="1 year ago"',
            right_label=f"{total:,} contributions",
        )
    )

    # Month labels
    last_month = ""
    for wi, wk in enumerate(weeks):
        first_date = dt.date.fromisoformat(wk[0]["date"])
        m_label = first_date.strftime("%b")
        if m_label != last_month:
            mx = grid_x + wi * step
            parts.append(
                f'<text x="{mx}" y="{grid_y - 10}" font-family="{FONT_FAMILY}" font-size="10.5" fill="{theme["text_muted"]}">{esc(m_label)}</text>'
            )
            last_month = m_label

    # Weekday labels
    for di, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        ly = grid_y + di * step + 10
        parts.append(
            f'<text x="{grid_x - 10}" y="{ly}" text-anchor="end" font-family="{FONT_FAMILY}" font-size="10" fill="{theme["text_muted"]}">{label}</text>'
        )

    # Cells
    max_count = max((d["count"] for wk in weeks for d in wk), default=1) or 1
    for wi, wk in enumerate(weeks):
        for di, d in enumerate(wk):
            cnt = int(d["count"])
            if cnt == 0:
                lvl = 0
            else:
                ratio = cnt / max_count
                if ratio <= 0.25:
                    lvl = 1
                elif ratio <= 0.50:
                    lvl = 2
                elif ratio <= 0.78:
                    lvl = 3
                else:
                    lvl = 4
            cx = grid_x + wi * step
            cy = grid_y + di * step
            parts.append(
                f'<rect x="{cx}" y="{cy}" width="{cell}" height="{cell}" rx="2.5" fill="{ramp[lvl]}">'
                f'<title>{esc(d["date"])}: {cnt} contributions</title></rect>'
            )

    # Bottom summary row
    sy = 202
    parts.append(
        f'<text x="26" y="{sy}" font-family="{FONT_FAMILY}" font-size="11.5" fill="{theme["text_muted"]}">'
        f'Total: <tspan fill="{theme["text_bright"]}" font-weight="700">{total:,}</tspan>'
        f'   |   Current streak: <tspan fill="{theme["accent_primary"]}" font-weight="700">{current_streak}d</tspan>'
        f'   |   Longest streak: <tspan fill="{theme["accent_secondary"]}" font-weight="700">{longest_streak}d</tspan>'
        "</text>"
    )

    # Legend
    lx = width - 160
    parts.append(
        f'<text x="{lx - 8}" y="{sy}" text-anchor="end" font-family="{FONT_FAMILY}" font-size="10.5" fill="{theme["text_muted"]}">Less</text>'
    )
    for idx, col in enumerate(ramp):
        parts.append(
            f'<rect x="{lx + idx * 15}" y="{sy - 10}" width="11" height="11" rx="2" fill="{col}"/>'
        )
    parts.append(
        f'<text x="{lx + len(ramp) * 15 + 6}" y="{sy}" font-family="{FONT_FAMILY}" font-size="10.5" fill="{theme["text_muted"]}">More</text>'
    )

    parts.append("</svg>")
    return "\n".join(parts)


def render_projects_header(count: int, theme_name: str, theme: dict[str, Any]) -> str:
    width, height = 900, 48
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Featured projects header">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" fill="{theme["bg"]}" stroke="{theme["border"]}" stroke-width="1"/>',
        f'<circle cx="22" cy="24" r="4.5" fill="{theme["accent_primary"]}"/>',
        f'<circle cx="37" cy="24" r="4.5" fill="{theme["accent_alt"]}" fill-opacity="0.75"/>',
        f'<circle cx="52" cy="24" r="4.5" fill="{theme["accent_secondary"]}" fill-opacity="0.55"/>',
        f'<text x="70" y="28" font-family="{FONT_FAMILY}" font-size="13" font-weight="600" fill="{theme["accent_primary"]}">$ <tspan fill="{theme["text_bright"]}">ls projects/</tspan></text>',
        f'<text x="{width - 20}" y="28" text-anchor="end" font-family="{FONT_FAMILY}" font-size="11" fill="{theme["text_muted"]}">{count} repositories</text>',
        "</svg>",
    ]
    return "\n".join(parts)


def render_project_card(project: dict[str, Any], theme_name: str, theme: dict[str, Any]) -> str:
    width, height = 442, 134
    repo = str(project.get("repo", "owner/repo"))
    desc = str(project.get("description", ""))
    lang = str(project.get("language", "Java"))
    stars = int(project.get("stars", 0))
    lang_color = theme["lang_colors"].get(lang, theme["accent_primary"])

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(repo)} repository card">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="9" fill="{theme["bg"]}" stroke="{theme["border"]}" stroke-width="1"/>',
        f'<rect x="0.5" y="0.5" width="4" height="{height - 1}" rx="2" fill="{theme["accent_primary"]}"/>',
        f'<text x="24" y="34" font-family="{FONT_FAMILY}" font-size="14" font-weight="700" fill="{theme["text_bright"]}">{esc(repo)}</text>',
        f'<text x="{width - 20}" y="34" text-anchor="end" font-family="{FONT_FAMILY}" font-size="11" fill="{theme["text_muted"]}">[repo]</text>',
    ]

    desc_lines = textwrap.wrap(desc, width=50)[:2]
    for i, line in enumerate(desc_lines):
        parts.append(
            f'<text x="24" y="{60 + i * 19}" font-family="{FONT_FAMILY}" font-size="12" fill="{theme["text_muted"]}">{esc(line)}</text>'
        )

    parts.append(f'<line x1="24" y1="98" x2="{width - 20}" y2="98" stroke="{theme["border"]}" stroke-width="1" stroke-opacity="0.7"/>')
    parts.append(f'<circle cx="30" cy="116" r="5" fill="{lang_color}"/>')
    parts.append(
        f'<text x="42" y="120" font-family="{FONT_FAMILY}" font-size="11.5" font-weight="600" fill="{theme["text_bright"]}">{esc(lang)}</text>'
    )
    # Minimal 5-point vector star
    parts.append(
        f'<g transform="translate({width - 80}, 109)" fill="{theme["accent_secondary"]}">'
        '<polygon points="6,0.8 7.7,4.2 11.5,4.8 8.7,7.5 9.4,11.2 6,9.4 2.6,11.2 3.3,7.5 0.5,4.8 4.3,4.2"/>'
        "</g>"
    )
    parts.append(
        f'<text x="{width - 20}" y="120" text-anchor="end" font-family="{FONT_FAMILY}" font-size="11.5" font-weight="600" fill="{theme["text_bright"]}">{stars:,}</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def render_social_button(social: dict[str, Any], theme_name: str, theme: dict[str, Any]) -> str:
    width, height = 212, 46
    label = str(social.get("label", "Link"))
    handle = str(social.get("handle", ""))
    short_handle = handle if len(handle) <= 22 else handle[:19] + "..."

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(label)} link button">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="7" fill="{theme["surface"]}" stroke="{theme["border"]}" stroke-width="1"/>',
        f'<rect x="10" y="13" width="3" height="20" rx="1.5" fill="{theme["accent_primary"]}"/>',
        f'<text x="22" y="21" font-family="{FONT_FAMILY}" font-size="11.5" font-weight="700" fill="{theme["text_bright"]}">{esc(label)}</text>',
        f'<text x="22" y="36" font-family="{FONT_FAMILY}" font-size="10" fill="{theme["text_muted"]}">{esc(short_handle)}</text>',
        f'<text x="{width - 14}" y="27" text-anchor="end" font-family="{FONT_FAMILY}" font-size="12" fill="{theme["accent_secondary"]}">&gt;</text>',
        "</svg>",
    ]
    return "\n".join(parts)


def render_footer(theme_name: str, theme: dict[str, Any]) -> str:
    width, height = 900, 92
    updated = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Footer git push status">',
        "<defs>",
        f'<linearGradient id="progress-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">',
        f'<stop offset="0%" stop-color="{theme["accent_primary"]}"/>',
        f'<stop offset="55%" stop-color="{theme["accent_alt"]}"/>',
        f'<stop offset="100%" stop-color="{theme["accent_secondary"]}"/>',
        "</linearGradient>",
        "</defs>",
    ]
    parts.extend(card_frame(width, height, theme, command="git push origin main", right_label=f"updated {updated}"))

    bar_x, bar_y, bar_w, bar_h = 24, 56, 620, 12
    parts.append(f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" fill="{theme["track"]}"/>')
    parts.append(
        f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" fill="url(#progress-{theme_name})">'
        f'<animate attributeName="width" from="0" to="{bar_w}" dur="1.4s" fill="freeze"/>'
        "</rect>"
    )
    parts.append(
        f'<text x="{width - 24}" y="{bar_y + 10}" text-anchor="end" font-family="{FONT_FAMILY}" font-size="12" font-weight="600" fill="{theme["text_bright"]}">'
        f'<tspan fill="{theme["accent_primary"]}">[OK]</tspan> Everything up-to-date'
        "</text>"
    )
    parts.append("</svg>")
    return "\n".join(parts)


def picture_tag(base_name: str, alt: str, width: str | None = None) -> str:
    w_attr = f' width="{width}"' if width else ""
    return (
        "<picture>\n"
        f'  <source media="(prefers-color-scheme: dark)" srcset="assets/cards/{base_name}-dark.svg">\n'
        f'  <source media="(prefers-color-scheme: light)" srcset="assets/cards/{base_name}-light.svg">\n'
        f'  <img alt="{esc(alt)}" src="assets/cards/{base_name}-dark.svg"{w_attr}>\n'
        "</picture>"
    )


def build_readme(config: dict[str, Any], data: dict[str, Any]) -> str:
    name = str(config.get("display_name", "Oleny"))
    projects = data["projects"][:4]
    socials = config.get("socials", [])

    p_cells: list[str] = []
    for idx, proj in enumerate(projects, start=1):
        repo = str(proj.get("repo", f"owner/repo-{idx}"))
        url = f"https://github.com/{repo}"
        p_cells.append(
            f'      <td width="50%" valign="top"><a href="{esc(url)}">{picture_tag(f"project-{idx}", repo)}</a></td>'
        )
    while len(p_cells) % 2 != 0:
        p_cells.append('      <td width="50%"></td>')

    project_rows = []
    for i in range(0, len(p_cells), 2):
        project_rows.append("    <tr>\n" + "\n".join(p_cells[i : i + 2]) + "\n    </tr>")

    social_cells = []
    for social in socials:
        sid = str(social.get("id", "link"))
        url = str(social.get("url", "#"))
        label = str(social.get("label", sid))
        social_cells.append(
            f'      <td align="center"><a href="{esc(url)}">{picture_tag(f"social-{sid}", label)}</a></td>'
        )

    readme = f"""<div align="center">

{picture_tag("banner", f"{name} header banner")}

<br/>

{picture_tag("git-log", "Career timeline git log")}

<br/>

{picture_tag("stack", "Technology stack grid")}

<br/>

{picture_tag("icpc", "ICPC competitive programming profile")}

<br/>

<table>
  <tr>
    <td width="50%" align="center">{picture_tag("stats", "GitHub stats")}</td>
    <td width="50%" align="center">{picture_tag("languages", "Top languages")}</td>
  </tr>
</table>

<br/>

{picture_tag("heatmap", "Contribution heatmap")}

<br/>

<!-- Featured Projects section (hidden; remove comment markers to re-enable)
{picture_tag("projects-header", "Featured projects header")}

<table>
{chr(10).join(project_rows)}
</table>

<br/>
-->

<table>
  <tr>
{chr(10).join(social_cells)}
  </tr>
</table>

<br/>

{picture_tag("footer", "Everything up-to-date footer")}

</div>
"""
    return readme


def write_card(name: str, content: str) -> None:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    path = CARDS_DIR / name
    path.write_text(content, encoding="utf-8")


def main() -> None:
    config = load_config()
    data = fetch_github_data(config)

    for theme_name, theme in THEMES.items():
        write_card(f"banner-{theme_name}.svg", render_banner(config, theme_name, theme))
        write_card(f"git-log-{theme_name}.svg", render_git_log(config, theme_name, theme))
        write_card(f"stack-{theme_name}.svg", render_stack(config, theme_name, theme))
        if config.get("icpc"):
            write_card(f"icpc-{theme_name}.svg", render_icpc(config, theme_name, theme))
        write_card(f"stats-{theme_name}.svg", render_stats(data, theme_name, theme))
        write_card(f"languages-{theme_name}.svg", render_languages(data, theme_name, theme))
        write_card(f"heatmap-{theme_name}.svg", render_heatmap(data, theme_name, theme))
        write_card(f"projects-header-{theme_name}.svg", render_projects_header(len(data["projects"][:4]), theme_name, theme))
        for idx, proj in enumerate(data["projects"][:4], start=1):
            write_card(f"project-{idx}-{theme_name}.svg", render_project_card(proj, theme_name, theme))
        for social in config.get("socials", []):
            sid = str(social.get("id", "link"))
            write_card(f"social-{sid}-{theme_name}.svg", render_social_button(social, theme_name, theme))
        write_card(f"footer-{theme_name}.svg", render_footer(theme_name, theme))

    README_PATH.write_text(build_readme(config, data), encoding="utf-8")
    svg_count = len(list(CARDS_DIR.glob("*.svg")))
    print(f"Generated {svg_count} SVG cards in {CARDS_DIR} and updated {README_PATH}.")


if __name__ == "__main__":
    main()
