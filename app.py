"""AI Mystery Escape Room: the Streamlit page.

Run with:   streamlit run app.py

The first tab is the real-time game. Its picture is drawn by the files in
``frontend/`` (a Streamlit component); every decision comes from the Python
package ``escape_room``. The other tabs open the AI up and explain it.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from escape_room import visuals
from escape_room.bridge import GameBridge
from escape_room.data_loader import DataValidationError, load_game_data
from escape_room.decision_tree import DecisionTree
from escape_room.engine import GameEngine
from escape_room.save_load import (SaveError, delete_save, engine_from_text, list_saves,
                                   load_game, save_game)
from escape_room.search import analyse_endings, astar, bfs
from escape_room.world import WorldGenerationError, generate_world

st.set_page_config(page_title="AI Mystery Escape Room", page_icon="🕯️", layout="wide",
                   initial_sidebar_state="collapsed")
st.html("""<style>
.block-container{padding:3.9rem 1.4rem 1rem;max-width:1500px}
iframe{border-radius:10px;display:block}
[data-testid=stStatusWidget]{display:none}
[data-stale=true]{opacity:1!important}
button[kind=primary] p{color:#241606}
</style>""")

game_component = components.declare_component("escape_room_game", path=str(Path(__file__).parent / "frontend"))
state = st.session_state


# ------------------------------------------------------------ data and state
@st.cache_resource
def get_data():
    return load_game_data()


try:
    DATA = get_data()
except DataValidationError as exc:
    st.error(f"The game data could not be loaded: {exc}")
    st.stop()


def use_engine(engine: GameEngine) -> None:
    """Make this the current game. A new id tells the browser to start over."""
    state.game_id = state.get("game_id", 0) + 1
    state.bridge = GameBridge(engine, state.game_id)
    state.pop("lab", None)


def new_game(level: int = 2, seed: int | None = None) -> None:
    if seed is None:
        seed = int(np.random.default_rng().integers(0, 1_000_000))
    use_engine(GameEngine(generate_world(DATA, seed), level))


if "bridge" not in state:
    new_game()


def handle_requests(bridge: GameBridge) -> bool:
    """New game / save / load asked for inside the game. True if the page must refresh."""
    refresh = False
    for request in bridge.requests:
        try:
            if request["type"] == "new":
                level = request.get("level") if request.get("level") in (1, 2, 3) else 2
                seed = request.get("seed")
                new_game(level, seed if isinstance(seed, int) and 0 <= seed <= 999_999 else None)
            elif request["type"] == "load":
                use_engine(load_game(DATA, str(request.get("name"))))
            elif request["type"] == "save":
                save_game(bridge.engine, "quicksave")
        except (SaveError, WorldGenerationError) as exc:
            bridge.engine._say("warning", str(exc))
        refresh = True
    bridge.requests = []
    return refresh


# ---------------------------------------------------------------------- play
@st.fragment
def play() -> None:
    """Runs again for every message from the browser (about twice per second).
    Being a fragment, it does not redraw the rest of the page."""
    bridge: GameBridge = state.bridge
    was_over = bridge.engine.ending is not None
    bridge.receive(state.get("game"))
    refresh = handle_requests(bridge)
    bridge = state.bridge
    game_component(view=bridge.view(), map=bridge.static_view(), saves=list_saves(), key="game", default=None)
    if refresh or (bridge.engine.ending and not was_over):
        st.rerun()                                    # update report, tree and sidebar too


# ---------------------------------------------------------------- story tree
@st.fragment
def story_tree() -> None:
    engine = state.bridge.engine
    st.subheader("The story as a decision tree")
    st.write("Every situation is a node: the room you are in plus everything you own and know. Every choice is a "
             "branch. The tree below grows from **where you are in the game right now**.")
    st.button("Update from the game", key="tree_update", icon=":material/refresh:")
    tree = DecisionTree(engine.world, *engine.player.search_state(), max_depth=2)
    if engine.ending or not tree.root().children:
        st.info("The night is over, so there are no more branches. Start a new one in the game.")
    else:
        st.pyplot(visuals.plot_decision_tree(tree, engine.room.name))
        c1, c2, c3 = st.columns(3)
        c1.metric("Choices now", len(tree.root().children))
        c2.metric("Situations two steps ahead", len(tree.leaves()))
        c3.metric("Endings within two steps", len(tree.endings()))
    st.subheader("The caretaker's decision tree")
    st.write("About twice per second Mr. Harrow answers these questions from the top. The highlighted path is his "
             "last thought. Press **V** in the game to watch it live.")
    st.pyplot(visuals.plot_brain(engine.orders.get("trail")))


# ---------------------------------------------------------------- search lab
@st.fragment
def search_lab() -> None:
    engine = state.bridge.engine
    st.subheader("Search lab: BFS against A*")
    st.success(f"BFS proved that mansion #{engine.world.seed} can be completed. The shortest plan through the "
               f"main door needs {engine.par_steps} actions.", icon=":material/verified:")
    st.write("The game searches on two levels. **What to do** is a search through story states and gives the hint. "
             "**How to walk** is a search over floor tiles and moves the caretaker.")
    if st.button("Run both searches from my current situation", type="primary", key="lab_run"):
        start = engine.player.search_state()
        state.lab = {"found": [bfs(engine.world, start), astar(engine.world, start)],
                     "endings": analyse_endings(engine.world, start)}
    lab = state.get("lab")
    if not lab:
        return
    st.markdown("#### What to do")
    st.dataframe(pd.DataFrame([{"Algorithm": r.algorithm, "Way out found": "yes" if r.found else "no", "Actions": r.steps,
                                "Cost (risk counts more)": r.cost, "States opened": r.expanded,
                                "Time (ms)": round(r.seconds * 1000, 1)} for r in lab["found"]]),
                 hide_index=True, width="stretch")
    left, right = st.columns([3, 2])
    left.pyplot(visuals.plot_expanded([r.algorithm for r in lab["found"]], [r.expanded for r in lab["found"]],
                                      "States opened before a way out was found"))
    right.dataframe(pd.DataFrame([{"Ending": DATA.endings[k]["title"], "Cheapest cost": r.cost if r.found else "not reachable"}
                                  for k, r in lab["endings"].items()]), hide_index=True, width="stretch")
    if st.toggle("Show the A* plan (spoiler)", key="lab_plan"):
        for i, a in enumerate(lab["found"][1].path, 1):
            st.write(f"{i}. **{DATA.rooms[a.room].name}**: {a.label}")
    st.markdown("#### How to walk")
    target = st.selectbox("From your position to", [o.object_id for o in DATA.objects.values() if o.solid and o.story],
                          format_func=lambda k: DATA.objects[k].name, key="lab_target")
    mansion, facts = engine.mansion, engine.player.facts
    fig, results = visuals.plot_grid_search(mansion, facts, mansion.nearest_free(engine.player.x, engine.player.y, facts),
                                            mansion.access_tiles(target, facts))
    st.pyplot(fig)
    if not results[1][1].found:
        st.info("There is no way there yet: a door is still locked.")


# -------------------------------------------------------------- night report
def night_report() -> None:
    engine = state.bridge.engine
    p = engine.player
    st.subheader("Night report")
    if engine.ending:
        info = DATA.endings[engine.ending]
        (st.success if info["kind"] == "win" else st.error)(f"**{info['title']}**, score {engine.score}")
    st.button("Update from the game", key="report_update", icon=":material/refresh:")
    if not engine.history:
        st.info("Nothing has happened yet. Your moves appear here as soon as you play.")
        return
    cells = st.columns(6)
    done = engine.ending == "front_door"
    for cell, (label, value) in zip(cells, [
            ("Actions", p.actions_done), ("Best possible (main door)", engine.par_steps),
            ("Efficiency", f"{min(100, round(100 * engine.par_steps / max(1, p.actions_done)))}%" if done else "–"),
            ("Rooms seen", f"{len(p.visited)}/{len(DATA.rooms)}"),
            ("Times spotted", engine.caretaker.sightings), ("Difficulty now", engine.difficulty.name)]):
        cell.metric(label, value)
    st.pyplot(visuals.plot_timeline(engine))
    st.pyplot(visuals.plot_progress(engine))
    frame = visuals.history_frame(engine)
    st.markdown("#### Every move")
    st.dataframe(frame[["step", "time", "room", "action", "type", "options", "result"]].rename(
        columns={"time": "second", "options": "choices open"}), hide_index=True, width="stretch", height=280)
    st.download_button("Download the move list (CSV)", frame.to_csv(index=False).encode("utf-8"),
                       "night_report.csv", "text/csv", icon=":material/download:")


# --------------------------------------------------------------------- about
def about() -> None:
    st.subheader("Where the AI is")
    st.table(pd.DataFrame([
        ("Decision tree (story)", "decision_tree.py", "Rooms, clues and puzzles are nodes, choices are branches, with six endings"),
        ("Decision tree (caretaker)", "caretaker.py", "Turns what he sees and hears into one of seven behaviours"),
        ("Breadth-First Search", "search.py, navigation.py", "Proves every mansion can be completed; spreads sound around walls"),
        ("A* search", "search.py, navigation.py", "Plans the hint and its glowing trail; walks the caretaker to you"),
        ("Rules", "rules.py", "Doors, drawers and boxes open only with the right item or clue; also finds which actions matter for a goal"),
        ("Adaptive difficulty", "difficulty.py", "Wrong answers, hints and catches change the puzzles and the caretaker"),
        ("Random worlds (NumPy)", "world.py, puzzles.py", "New hiding places, code, riddle, voltages, melody and sequence every night"),
        ("Data pipeline (Pandas)", "data_loader.py", "Cleans and checks the CSV and JSON files before the game starts"),
    ], columns=["Technique", "File", "What it does"]).set_index("Technique"))
    st.subheader("Data cleaning report")
    st.dataframe(pd.DataFrame(DATA.cleaning_report), hide_index=True, width="stretch")


# ------------------------------------------------------------------- sidebar
def notify(kind: str, text: str) -> None:
    state.note = (kind, text)


def cb_save() -> None:
    try:
        notify("success", f"Saved as '{save_game(state.bridge.engine, state.save_name.strip()).stem}'.")
    except SaveError as exc:
        notify("error", str(exc))


def cb_load() -> None:
    try:
        use_engine(load_game(DATA, state.load_choice))
        notify("success", f"'{state.load_choice}' loaded.")
    except SaveError as exc:
        notify("error", str(exc))


def cb_delete() -> None:
    delete_save(state.load_choice)
    notify("success", "Save deleted.")


def cb_upload() -> None:
    upload = state.get("upload_file")
    try:
        if upload is None:
            raise SaveError("Choose a save file first.")
        use_engine(engine_from_text(DATA, upload.getvalue().decode("utf-8")))
        notify("success", "Uploaded game loaded.")
    except (SaveError, UnicodeDecodeError) as exc:
        notify("error", f"Could not load the file: {exc}")


def sidebar() -> None:
    engine = state.bridge.engine
    st.header("Saved games")
    st.text_input("Save name", value="my_game", key="save_name", max_chars=40)
    st.button("Save progress", on_click=cb_save, width="stretch", key="btn_save")
    names = [n for n, _ in list_saves()]
    if names:
        st.selectbox("Load a game", names, key="load_choice")
        c1, c2 = st.columns(2)
        c1.button("Load", on_click=cb_load, width="stretch", key="btn_load")
        c2.button("Delete", on_click=cb_delete, width="stretch", key="btn_delete")
    st.download_button("Download save file", lambda: json.dumps(state.bridge.engine.to_dict(), indent=2),
                       "escape_room_save.json", "application/json", width="stretch")
    st.file_uploader("Upload a save file", type=["json"], key="upload_file")
    st.button("Load uploaded file", on_click=cb_upload, width="stretch", key="btn_upload")
    if state.get("note"):
        getattr(st, state.note[0])(state.note[1])
    st.caption(f"Mansion #{engine.world.seed}, proved solvable by BFS")


tabs = st.tabs(["Play", "Decision trees", "Search lab", "Night report", "About the AI"])
with tabs[0]:
    play()
with st.sidebar:
    sidebar()
with tabs[1]:
    story_tree()
with tabs[2]:
    search_lab()
with tabs[3]:
    night_report()
with tabs[4]:
    about()
