---
name: qp-setup
description: Set up the QuadPix project on a new machine or account - find the simulator, install the GitHub CLI without sudo, check the GitHub login, git identity and Python, and run lint. Use when the user is on a new computer, a new server account, or "nothing works".
---

# /qp-setup

Report each step as OK, FIXED or ACTION NEEDED. Ask before installing anything.

1. **Repo**: `git rev-parse --show-toplevel`, `git remote -v`, `git status -sb`.
   If the folder isn't a git repo but has the project files (this has happened
   before: files moved out of the clone), offer to re-link it: `git init -b main`,
   `git remote add origin <url>`, `git fetch`, `git reset origin/main` (keeps
   files), and restore dotfiles.
2. **Simulator**: `command -v xrun` (Cadence Xcelium, Technion servers) and
   `command -v iverilog` (Icarus 12, laptops and GitHub Actions). At least one
   is needed; `rtl/Makefile` picks one automatically.
3. **GitHub CLI**: `command -v gh`. If missing and there's no sudo, install the
   latest Linux tarball from github.com/cli/cli/releases into `~/.local/bin`
   (verify its checksum against the release's `checksums.txt`; `~/.local/bin`
   must be on PATH). Then the user runs `! gh auth login` (HTTPS, web browser;
   the code goes in at github.com/login/device), and you run `gh auth setup-git`.
   Pushing workflow files needs the `workflow` scope:
   `! gh auth refresh -h github.com -s workflow`.
4. **Git identity**: `git config user.name` / `user.email`. If empty, ask the
   user what to use; never guess an e-mail.
5. **Python**: `python3 --version` (3.6+ is enough for `tools/tracker.py`).
   Run `python3 tools/tracker.py check`.
6. **Smoke test**: `cd rtl && make lint` and `make test_smoke`.
7. Point the user to `CLAUDE.md` and `claude/INDEX.md` for the project state.
