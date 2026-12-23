# gawean

Claude Code skills, published as the `gawean` plugin marketplace (`.claude-plugin/marketplace.json`). A skill other people can install lives in a plugin: `plugins/<plugin>/skills/<name>/SKILL.md` plus `references/`. `studio` holds design, art, motion and UX; `report` holds the report skills. A skill that works in one checkout of the owner's lives in `project-skills/<name>/` and ships in no plugin. `profile/`, `projects.txt` and `scripts/sync_profiles.py` are the owner's machine setup, not part of the product.

- A skill reaches a file of its own as `<skill-dir>/references/...`, and a skill in the same plugin as `<skill-dir>/../<skill>/references/...`. No path crosses from one plugin into another: name the skill and its plugin.
- A plugin skill never names a skill in `project-skills/` as a hand-off; a stranger does not have it.
- Writing or editing a skill: follow the `writing-for-agents` skill. Steps end on a completion criterion; reference the agent needs only sometimes goes in `references/` behind a pointer in `SKILL.md`.
- The frontmatter `name` equals the folder name. The `description` is the trigger: lead with what the skill builds, then when to use it, then which bundled skill handles the neighbouring cases. After changing a description, run `python3 tests/trigger/run.py`: it starts one paid headless session per case in `tests/trigger/cases.json` and reports which skill each prompt loaded.
- `python3 scripts/check_skills.py` validates every skill and the manifests. `mise run check` adds ruff, shellcheck and the script tests in `tests/`, and CI runs it on every push.
- A fix to a bundled script lands with a test in `tests/test_<skill>.py` that failed before it. A script that imports Pillow or numpy declares them in inline script metadata at the versions in `tests/requirements.txt`, so `uv run <script>` installs them. To change a pin, edit `tests/requirements.txt` and run `python3 scripts/pin_scripts.py`.
- `python3 scripts/sync_profiles.py` symlinks each plugin skill into every Claude profile (`~/.claude`, `~/.claude-*`) unless `profile/settings.json` enables its plugin, links each project skill into the checkout named by `project:` in its frontmatter via `projects.txt`, and syncs `profile/` (settings, plugins, MCP servers, rules, T3 Code aliases and its MCP gateway). Run it from the main checkout after merging; `sh scripts/link.sh` does the skills step only.
- No file names a model for a role. `profile/model-tiers.json` is the policy; `scripts/model_tiers.py` resolves it and the sync writes the result into each profile as `rules/model-tiers.md` and `rules/pstack-models.md`.
- A T3 Code workflow lives in `profile/t3-workflows/` and is copied to `~/.t3/workflows` by the sync. A step that starts a child process uses the async `execFile`, never a blocking call: the step runs inside the T3 Code server. Raise `version` when a body changes while a run is unfinished.
- Shared Claude config belongs in `profile/`, never edited inside one profile. Secrets in `profile/mcp.json` are `${VAR}` references; the repo is public.
- A skill that depends on one repository's files (its templates, scripts, directories) goes in `project-skills/` with `project: <name>` so it never triggers elsewhere.
- A new skill gets a costume for the cast character in the README: follow `art/cast/README.md`.
- Prose and deck copy use no em dashes.
