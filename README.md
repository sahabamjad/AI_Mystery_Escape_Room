# AI Mystery Escape Room

**A puzzle game where your choices decide the way out.**
Semester project for COMP-212L Programming for AI Lab, Pak-Austria Fachhochschule: Institute of Applied Sciences and Technology.

> Repository: **[PASTE YOUR GITHUB REPOSITORY LINK HERE]**

You are locked in an old mansion at night. You walk through it in real time by candle light, search the furniture, work out puzzles with your hands and look for one of four ways out. Mr. Harrow, the caretaker, is awake too. He sees, he hears, and he finds his way to you with A*.

![AI vision](docs/screenshots/11_ai_vision.png)

## Run it

Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The browser opens at http://localhost:8501. Use Chrome, Edge, Firefox or Safari on a computer with a keyboard.

## Controls

| Key | What it does |
|---|---|
| W A S D or arrows | walk |
| Shift | run (loud, uses stamina) |
| C | creep without a sound (slow) |
| E | search, use, read, hide, climb out |
| 1, 2, 3 | pick a choice in a menu |
| Q | throw a bottle towards the mouse, the noise draws him away |
| F | candle on or off (he sees you from further away when it burns) |
| H | hint: first press names a room, second press names the step and lights a trail (15 seconds each) |
| V | AI vision: his path, his view, his decision tree |
| N | open the notebook on a small window |
| Esc | leave a puzzle, or pause (save, sound, full screen) |

## How to win

| Ending | What you need | Points |
|---|---|---|
| Rest in Peace | the diary and the locket, at the memorial | 180 |
| The Truth Revealed | main door key and the diary | 150 |
| Front Door Escape | main door key | 100 |
| Secret Tunnel Escape | crowbar and the scratched message, in the cellar | 80 |

You lose when the caretaker's strikes run out or when dawn comes. Time left adds points; hints, wrong answers and strikes cost points.

## Tests

```bash
python run_tests.py        # 52 tests and a measurement on 200 mansions, writes docs/test_results.json
```

## How it is built

```
app.py                  Streamlit page: game, decision trees, search lab, night report
escape_room/            all rules and all AI, in Python
  engine.py             GameEngine: one night in the mansion
  caretaker.py          the hunting agent: sense, decision tree, A*
  search.py             BFS and A* over story states (what to do)
  navigation.py         BFS and A* over floor tiles (how to walk), sound, line of sight
  decision_tree.py      the story as a tree of choices
  rules.py              when a lock opens
  puzzles.py            number dial, fuse box, piano, riddle, safe
  difficulty.py         adaptive difficulty
  world.py              random mansions with NumPy, checked with BFS
  mansion.py            tile map built from the CSV files
  models.py             Room, Item, Clue, Action, Player ...
  data_loader.py        Pandas loading, cleaning and checking
  save_load.py          JSON save files
  bridge.py             messages between browser and engine
  visuals.py            Matplotlib figures
frontend/               the picture and the sound (canvas and Web Audio), no game rules
data/                   rooms, doors, furniture, items, actions, riddles, endings
tests/                  52 automated tests
```

**Add a room:** one row in `rooms.csv` (position and size), two in `exits.csv` (the door), and rows in `objects.csv` and `spots.csv` for furniture and hiding places. The map, the searches and the caretaker use it without a change in the code.

## Authors

| Name | Roll No. | Section | Core role |
|---|---|---|---|
| Mehar Ali (Lead) | B25F1477AI026 | BS AI - Blue | Algorithm and game logic |
| Malak Hasnain Khan | B25F1095AI019 | BS AI - Blue | Data and pipeline |
| Sahab Amjad | B25F1157AI047 | BS AI - Blue | Backend and interface |

Fonts: IM Fell English and Alegreya Sans, SIL Open Font License (see `frontend/fonts`).
