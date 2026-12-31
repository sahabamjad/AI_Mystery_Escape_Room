# Uploading the Project to GitHub

1. Create a free account at https://github.com and sign in.
2. Click **New repository**. Name it e.g. `AI-Mystery-Escape-Room`, set it to **Public**
   (your teacher must be able to open it), do NOT tick "Add a README" (we already have one), click **Create repository**.
3. Install Git (https://git-scm.com) and open a terminal inside the project folder (in VS Code: Terminal > New Terminal).
4. Run:

```bash
git init
git add .
git commit -m "AI Mystery Escape Room - semester project"
git branch -M main
git remote add origin https://github.com/<YOUR-USERNAME>/AI-Mystery-Escape-Room.git
git push -u origin main
```

5. Refresh the repository page and check that `app.py`, `escape_room/`, `frontend/`, `data/`, `tests/`, `requirements.txt`
   and `README.md` are visible.
6. Paste the repository URL into `README.md` ("Repository" line) and into the report (cover page and section 11), then push again.
7. Open the link in a private window to make sure it works without logging in.
