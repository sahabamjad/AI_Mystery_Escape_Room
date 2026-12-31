# Proposal against implementation

| Promised in the proposal | Where it is | Tests |
|---|---|---|
| Story as a decision tree; branches give different clues and endings | `decision_tree.py`, `data/actions.csv`, "Decision trees" tab, 6 endings | TC14-TC16, TC39-TC44 |
| BFS and A* find the shortest way out | `search.py`, `navigation.py` | TC10-TC13, TC17 |
| Search checks that a game can always be completed | `world.py` (`is_solvable`) | TC07 |
| Search powers a hint button | `GameEngine.get_hint`, key H, trail on the floor | TC45 |
| Doors, drawers and boxes open only with the right item or clue | `rules.py`, `exits.csv`, `spots.csv`, `actions.csv` | TC06, TC36 |
| Number puzzles | number dial and fuse box in `puzzles.py` | TC31, TC32 |
| Code locks | wall safe with three wheels | TC34, TC36, TC39 |
| Riddles | strange painting, answered by finding the object | TC35 |
| NumPy changes where clues and keys are hidden and the numbers in puzzles | `world.py`, `puzzles.py` | TC08, TC09 |
| Easier or harder depending on wrong attempts and hints | `difficulty.py` | TC29, TC30 |
| Data in CSV/JSON, cleaned and loaded with Pandas | `data/`, `data_loader.py` | TC01-TC04 |
| Save and continue later | `save_load.py`, Esc menu and sidebar | TC46, TC47 |
| Short summary of the moves at the end | end screen and "Night report" tab | TC48 |
| Streamlit page with story text, choice buttons, inventory, notebook | `app.py`, `frontend/` | TC51, TC52 |
| Classes Room, Clue, Puzzle, Item, Player, GameEngine; rooms easy to add | `models.py`, `puzzles.py`, `engine.py`, CSV files | TC01, TC05 |
| Python 3.10+, NumPy, Pandas, Matplotlib, own search agent | whole project | all |

**Added beyond the proposal:** real-time movement, the caretaker agent (sight, sound, decision tree, A*), hiding, bottles, light and shadow, a piano memory puzzle, AI vision, the search lab.

**Tools beyond the proposal:** the moving picture and the sound need JavaScript in the browser (`frontend/`). It draws and reads the keyboard. All rules, puzzles and AI decisions are Python.
