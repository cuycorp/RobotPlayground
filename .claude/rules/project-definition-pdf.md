# Project definition PDF: never modify, always create a new version

Applies to every `docs/RobotPlayground_Project_Definition*.pdf`, for the whole development of this project.

- **Never modify, overwrite, rename or delete an existing version**, however small the change (a typo or a new command included).
- **Its source is frozen too.** Do not edit `docs/report/v<N>/` and do not run its `build.py` once that version's PDF exists: the script overwrites the PDF, and it copies in the current `Dockerfile`, `compose.yaml` and `.env.example`.
- **To change anything, create the next version:**
  1. Find the highest existing version N. Copy `docs/report/v<N>/` to `docs/report/v<N+1>/`, without `build/` and `__pycache__/`.
  2. Before the first build, change the version everywhere in the copy: the output path `OUT`, the cover, the page title, the docstrings and the date. A forgotten `OUT` overwrites the old PDF.
  3. Update "What changed since version N" on the cover.
  4. Build it, then confirm with `sha256sum` before and after that the older PDFs did not change.
  5. Point `CLAUDE.md` to the new version and add `docs/report/v<N+1>/build/` to `.gitignore`.
- Until the user has been shown a new version, corrections to it may be rebuilt in place. After that it is frozen.
- Collect related changes into one new version, and tell the user its file name and the changed pages.
