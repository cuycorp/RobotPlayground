# Commits: give the command, never run it

- **Never run `git commit` or `git push`**, or anything that does so (`gh pr create`, commit skills), even when the work is finished and tested. The user runs them.
- When a piece of work is ready, **always give the full command to copy**: `git add` with the files, and `git commit` with the message written out. Give `git push` as a separate command.
- **Write the commands in `COMMITS.md`** at the repo root, one numbered section per commit in the order to run them, with `git push` last. Git ignores this file. In the answer, point to it and list the commit titles.
- **Remove an entry only when it is committed and pushed.** Check with `git fetch` and `git log origin/main`, not from memory. If an entry is committed but not pushed, replace its commands with "Committed, not pushed yet", so it is not run twice. Do this when the user says it is done, and before adding a new entry. When none are left, keep the file with "Nothing to commit".
- If files change while an entry is waiting, update its `git add` list and message.
- Before giving it, check the files for private values (keys, tokens, email, phone serial, balance), because the repo is public. Say what was checked and anything found.
- One subject per commit. Write the message in the format below.

## Message format

Follow Conventional Commits:

```
<type>: <short description>

<optional body: what changed and why, list subtasks if milestone commit>
```

Types:

- `feat:` new feature
- `fix:` bug fix
- `refactor:` restructuring without behavior change
- `docs:` documentation only
- `chore:` tooling, deps, config
- `test:` tests
- `style:` formatting only

Good example:

```
feat: placeholder substitution

- Added sensitive field list to persona.ts
- Replaced phone, address, email with placeholders before prompt construction
- Injected real values into LaTeX output post-generation
```
