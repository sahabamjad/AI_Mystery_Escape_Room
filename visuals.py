"""Matplotlib figures for the analysis tabs and the report."""
from __future__ import annotations

import textwrap

import matplotlib

matplotlib.use("Agg")                        # no window: figures are shown in the browser
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from .caretaker import Question, build_brain
from .navigation import grid_astar, grid_bfs

DARK = {"surface": "#131a2e", "ink": "#efefef", "soft": "#a9b2c8", "grid": "#26304a",
        "blue": "#338ced", "orange": "#e76624", "aqua": "#00a888", "yellow": "#d28e05",
        "violet": "#9887ef", "red": "#eb6263", "green": "#0aac23"}
LIGHT = {"surface": "#ffffff", "ink": "#191919", "soft": "#666666", "grid": "#e7e7e7",
         "blue": "#257de0", "orange": "#f47230", "aqua": "#00b894", "yellow": "#f2a600",
         "violet": "#6a4ce2", "red": "#ec4647", "green": "#008a17"}

# choice type -> (group shown in the legend, colour name)
GROUPS = {"move": ("walk", "blue"), "search": ("search or look", "aqua"), "look": ("search or look", "aqua"),
          "puzzle": ("puzzle or riddle", "yellow"), "riddle": ("puzzle or riddle", "yellow"),
          "answer": ("puzzle or riddle", "yellow"), "open": ("unlock", "violet"),
          "risky": ("risky", "red"), "trap": ("risky", "red"), "caught": ("risky", "red"),
          "ending": ("ending", "green")}


def _axes(theme: dict, *args, **kwargs):
    fig, ax = plt.subplots(*args, **kwargs)
    fig.patch.set_facecolor(theme["surface"])
    for a in np.atleast_1d(ax).ravel():
        a.set_facecolor(theme["surface"])
        a.spines[["top", "right"]].set_visible(False)
        a.spines[["left", "bottom"]].set_color(theme["grid"])
        a.tick_params(colors=theme["soft"], labelsize=9, length=0)
        a._left_title.set_color(theme["ink"])
        a.xaxis.label.set_color(theme["soft"])
        a.yaxis.label.set_color(theme["soft"])
    return fig, ax


def _group_legend(ax, types, theme, **kwargs):
    seen = {}
    for t in types:
        name, color = GROUPS[t]
        seen[name] = theme[color]
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=c, ms=8, label=n) for n, c in seen.items()],
              frameon=False, labelcolor=theme["soft"], fontsize=9, **kwargs)


# --------------------------------------------------------------- story tree
def plot_decision_tree(tree, room_name: str, theme: dict = DARK):
    """You are here -> your choices -> what each choice makes possible."""
    kids = [tree.nodes[c] for c in tree.root().children]
    n = max(1, len(kids))
    fig, ax = _axes(theme, figsize=(11, max(3.2, 0.62 * n + 1)))
    ax.set_axis_off()
    middle = (n - 1) / 2
    ax.scatter([0], [middle], s=420, color=theme["soft"], zorder=3)
    ax.text(0, middle - 0.42, room_name, ha="center", va="top", fontsize=10, color=theme["ink"], weight="bold")
    for i, kid in enumerate(kids):
        y = n - 1 - i
        ax.plot([0, 1.5], [middle, y], color=theme["grid"], lw=2, zorder=1)
        ax.scatter([1.5], [y], s=150, marker="*" if kid.is_ending else "o", color=theme[GROUPS[kid.action.type][1]], zorder=3)
        ax.text(1.66, y, textwrap.shorten(kid.action.label, 52), va="center", fontsize=10, color=theme["ink"])
        grand = [tree.nodes[c] for c in kid.children]
        for j, g in enumerate(grand):
            x = 5.6 + j * 0.17
            ax.scatter([x], [y], s=60, marker="*" if g.is_ending else "o", color=theme[GROUPS[g.action.type][1]], zorder=3)
        if grand:
            ax.text(5.6 + len(grand) * 0.17 + 0.05, y, f"{len(grand)} next choices", va="center", fontsize=9, color=theme["soft"])
    _group_legend(ax, [node.action.type for node in tree.nodes.values() if node.action], theme,
                  loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=6)
    ax.set_xlim(-0.9, 9.4)
    ax.set_ylim(-0.9, n - 0.4)
    fig.tight_layout()
    return fig


# ----------------------------------------------------------- caretaker brain
def plot_brain(active=None, theme: dict = DARK):
    """The caretaker's decision tree. ``active`` is his last [question, answer] path."""
    active = [tuple(step) for step in (active or [])]
    fig, ax = _axes(theme, figsize=(11, 4.6))
    ax.set_axis_off()

    def leaves(node):
        return leaves(node.yes) + leaves(node.no) if isinstance(node, Question) else 1

    def draw(node, x0, x1, depth, path):
        on = bool(active) and path == active[:len(path)]
        x = x0 + (x1 - x0) * (leaves(node.yes) / leaves(node) if isinstance(node, Question) else 0.5)
        if not isinstance(node, Question):
            on = on and path == active
            ax.text(x, -depth, node.behaviour.replace("_", " ").upper(), ha="center", va="center", fontsize=9.5, weight="bold",
                    color=theme["surface"] if on else theme["ink"],
                    bbox=dict(boxstyle="round,pad=0.55", fc=theme["yellow"] if on else theme["surface"], ec=theme["yellow"], lw=1.5))
            return x
        split = x0 + (x1 - x0) * leaves(node.yes) / leaves(node)
        for child, answer, lo, hi in ((node.yes, True, x0, split), (node.no, False, split, x1)):
            step = path + [(node.text, answer)]
            lit = bool(active) and step == active[:len(step)]
            cx = draw(child, lo, hi, depth + 1, step)
            ax.plot([x, cx], [-depth, -depth - 1], color=theme["yellow"] if lit else theme["grid"], lw=2.6 if lit else 1.6, zorder=0)
            ax.text((x + cx) / 2, -depth - 0.5, "yes" if answer else "no", ha="center", va="center", fontsize=9,
                    color=theme["soft"], bbox=dict(fc=theme["surface"], ec="none", pad=1.5))
        ax.text(x, -depth, node.text, ha="center", va="center", fontsize=10, color=theme["ink"],
                bbox=dict(boxstyle="round,pad=0.5", fc=theme["surface"], ec=theme["yellow"] if on else theme["blue"], lw=1.5))
        return x

    draw(build_brain(), 0, 10, 0, [])
    ax.set_xlim(-0.2, 10.2)
    ax.set_ylim(-4.5, 0.5)
    fig.tight_layout()
    return fig


# ------------------------------------------------------------- path finding
def plot_grid_search(mansion, facts, start, goals, theme: dict = DARK):
    """The same walk solved by BFS and by A*: which tiles did each one open?"""
    grid = mansion.walkable(facts)
    results = [("BFS", grid_bfs(grid, start, goals)), ("A*", grid_astar(grid, start, goals))]
    fig, axes = _axes(theme, 1, 2, figsize=(12, 4.8))
    base = np.where(mansion.tiles == 0, 0.0, 1.0)
    base[mansion.solid] = 0.55
    dark = theme is DARK
    for ax, (name, r) in zip(axes, results):
        ax.imshow(base, cmap="gray", vmin=-0.05 if dark else -1.2, vmax=6 if dark else 1.05, interpolation="nearest")
        xs, ys = zip(*r.expanded)
        ax.scatter(xs, ys, s=15, marker="s", color=theme["blue"], linewidths=0)
        if r.found:
            px, py = zip(*r.path)
            ax.plot(px, py, color=theme["orange"], lw=2.6)
            ax.scatter([px[0]], [py[0]], s=60, color=theme["ink"], zorder=4)
            ax.scatter([px[-1]], [py[-1]], s=130, marker="*", color=theme["ink"], zorder=4)
        ax.set_title(f"{name}: {len(r.expanded)} tiles opened", fontsize=11, loc="left")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.spines[:].set_visible(False)
    fig.legend(handles=[Line2D([], [], marker="s", ls="", color=theme["blue"], label="opened tile"),
                        Line2D([], [], color=theme["orange"], lw=2.6, label="path"),
                        Line2D([], [], marker="o", ls="", color=theme["ink"], label="start"),
                        Line2D([], [], marker="*", ls="", ms=10, color=theme["ink"], label="goal")],
               loc="lower center", ncol=4, frameon=False, labelcolor=theme["soft"], fontsize=9)
    fig.tight_layout(rect=(0, 0.06, 1, 0.97))
    return fig, results


def plot_expanded(names, values, title: str, theme: dict = DARK):
    """Horizontal bars with the value written at the end."""
    fig, ax = _axes(theme, figsize=(7, 0.55 * len(names) + 0.9))
    y = np.arange(len(names))[::-1]
    ax.barh(y, values, height=0.5, color=theme["blue"])
    for yi, v in zip(y, values):
        ax.text(v, yi, f"  {v:,.0f}", va="center", fontsize=10, color=theme["ink"])
    ax.set_yticks(y, names, fontsize=10)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.set_xlim(0, max(max(values), 1) * 1.2)
    ax.set_title(title, fontsize=11, loc="left")
    fig.tight_layout()
    return fig


# ----------------------------------------------------------- night report
def history_frame(engine) -> pd.DataFrame:
    df = pd.DataFrame(engine.history)
    if not df.empty:
        df["room"] = df["room"].map(lambda r: engine.data.rooms[r].name)
    return df


def plot_timeline(engine, theme: dict = DARK):
    """Where the player was, minute by minute, and what they did there."""
    df = history_frame(engine)
    fig, ax = _axes(theme, figsize=(11, 3.9))
    rooms = [r.name for r in engine.data.rooms.values()]
    level = {name: len(rooms) - 1 - i for i, name in enumerate(rooms)}
    moves = df[df["type"].isin(["move", "caught"])]
    where, times, here = [], [0.0], level["Grand Foyer"]
    where.append(here)
    for r in moves.itertuples():
        if r.type == "caught":
            here = level["Grand Foyer"]
        else:
            here = level[engine.data.rooms[engine.data.base_actions[r.action_id].dest].name]
        times.append(r.time / 60)
        where.append(here)
    times.append(engine.player.elapsed / 60)
    where.append(here)
    ax.step(times, where, where="post", color=theme["soft"], lw=1.6, zorder=1)
    acts = df[df["type"] != "move"]
    for r in acts.itertuples():
        ax.scatter([r.time / 60], [level[r.room]], s=95 if r.type != "ending" else 230,
                   marker="*" if r.type == "ending" else "X" if r.type == "caught" else "o",
                   color=theme[GROUPS[r.type][1]], edgecolors=theme["surface"], linewidths=1.5, zorder=3)
    ax.set_yticks(list(level.values()), list(level), fontsize=9.5)
    ax.set_ylim(-0.6, len(rooms) - 0.4)
    ax.grid(axis="y", color=theme["grid"], lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("minutes in the house")
    ax.set_title("Your night: the line is your route, the dots are your choices", fontsize=11, loc="left")
    if len(acts):
        _group_legend(ax, acts["type"], theme, loc="upper left", bbox_to_anchor=(0, -0.2), ncol=6)
    fig.tight_layout()
    return fig


def plot_progress(engine, theme: dict = DARK):
    """Mistakes and hints on the left, the difficulty level they caused on the right."""
    df = pd.DataFrame(engine.history)
    fig, (left, right) = _axes(theme, 1, 2, figsize=(11, 2.9))
    end = max(engine.player.elapsed / 60, 0.1)
    x = [0, *(df["time"] / 60), end]
    lines = [("wrong answers", "wrong_attempts", "orange"), ("hints", "hints_used", "blue"), ("strikes", "alarms", "red")]
    for name, col, color in lines:
        left.step(x, [0, *df[col], df[col].iloc[-1]], where="post", lw=2, color=theme[color], label=name)
    left.legend(frameon=False, fontsize=9, labelcolor=theme["soft"], loc="upper left")
    left.set_title("Mistakes, hints and strikes", fontsize=11, loc="left")
    left.yaxis.get_major_locator().set_params(integer=True)
    left.set_ylim(0, max(4, df[["wrong_attempts", "hints_used", "alarms"]].to_numpy().max() * 1.4))
    right.step(x, [engine.start_level, *df["level"], engine.difficulty.level], where="post", lw=2, color=theme["blue"])
    right.set_yticks([1, 2, 3], ["Easy", "Normal", "Hard"])
    right.set_ylim(0.7, 3.3)
    right.set_title("Adaptive difficulty", fontsize=11, loc="left")
    for ax in (left, right):
        ax.set_xlabel("minutes")
        ax.grid(axis="y", color=theme["grid"], lw=0.8)
    fig.tight_layout()
    return fig
