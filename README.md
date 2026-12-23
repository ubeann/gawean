<p align="center"><img src="assets/banner.png" alt="The skills cast around a giant open toolbox: one ink-navy character in a costume for each skill"></p>

# gawean

Claude Code skills for design, brand art, motion and reports: workflows distilled from real projects and written for the agent. Each skill is a `SKILL.md` whose steps end on a check, with the scripts and reference files it points at. *Gawean* is Javanese for work.

They ship as two plugins in one marketplace. `studio` holds the design, art, motion and UX skills and the tools they call. `report` holds the three report skills.

## Install

```sh
claude plugin marketplace add ubeann/gawean --sparse .claude-plugin plugins
claude plugin install studio@gawean
claude plugin install report@gawean
```

Inside Claude Code, `/plugin marketplace add ubeann/gawean` and `/plugin install studio@gawean` do the same. The `--sparse` form keeps this repository's art sources and README images out of the checkout; an installed plugin never holds them (both plugins together are under 1 MB).

- A skill is listed as `<plugin>:<skill>`, such as `studio:brand-art`, and typed as `/studio:brand-art`. In a prompt its bare name is enough.
- The scripts that read images need Pillow, and some need numpy. Run one with `uv run <script>` and [uv](https://docs.astral.sh/uv/) installs the pinned versions; `python3 <script>` uses what is installed.
- `video-context` needs ffmpeg and yt-dlp. The report skills drive an installed Chrome through `playwright-core`. `deal-check` is built for Indonesian stores and for T3 Code with the Yab browser. Each `SKILL.md` names what it needs.

The rest of this repository is my own setup: `project-skills/` (two skills that each work in one checkout of mine), `profile/` (shared Claude Code settings) and `scripts/sync_profiles.py`, which applies them to every Claude profile on my machines. [My own machine](#my-own-machine) covers it. Written with Claude in [T3 Code](https://t3.gg).

## Skills

| Skill | Use it for |
|:-:|---|
| [<img src="assets/skills/report-deck.png" alt="" width="48">](plugins/report/skills/report-deck/SKILL.md)<br>[report&#8209;deck](plugins/report/skills/report-deck/SKILL.md) | A paged data report as a PDF to send and an offline HTML deck to present, from one set of fixed-size pages: JSON from a slow pass, headless Chrome, an overflow gate. |
| [<img src="assets/skills/report-web.png" alt="" width="48">](plugins/report/skills/report-web/SKILL.md)<br>[report&#8209;web](plugins/report/skills/report-web/SKILL.md) | A scrolling data report as one offline HTML file for laptop, tablet or phone: one section per claim, a contents rail, hover values, a headless Chrome check. |
| [report&#8209;changelog](plugins/report/skills/report-changelog/SKILL.md) | A before/after report of a change to an app, filed as a changelog entry: screenshots captured before the first edit and after by one script, a PNG album for chat and a PDF of the same pages, and the context (background, reason, source, PIC, decisions, PR) kept for backtracking. |
| [<img src="assets/skills/learn.png" alt="" width="48">](project-skills/learn/SKILL.md)<br>[learn](project-skills/learn/SKILL.md) | Answer a learning question from verified sources and file it as a note. Scoped to the [study](https://github.com/ubeann/study) repo. |
| [<img src="assets/skills/video-context.png" alt="" width="48">](plugins/studio/skills/video-context/SKILL.md)<br>[video&#8209;context](plugins/studio/skills/video-context/SKILL.md) | Turn a video URL or file into a bundle an agent can read: post text, captions or whisper transcript, deduplicated frames, and a timestamped summary. |
| [deal&#8209;check](plugins/studio/skills/deal-check/SKILL.md) | What is worth buying on a sale page, in a promo or across stores: promo terms read first, a shortlist in the buyer's size, an evidence card per pick (model year, stars, an independent review, price trend, popularity), photo cards in chat by price range, and a price log that turns each run into the next sale's history. |
| [selfcare](project-skills/selfcare/SKILL.md) | A personal-care journal that decides from evidence: a hair, skin or supplement concern becomes observations with a status and the tests that would settle them, each product gets an evidence card (ingredient list, active, study type, fit, conflicts) and a firm or provisional verdict, changes run one trial at a time, and reports, photos and labels go in a dated log. Scoped to the private selfcare repo. |
| [name&#8209;check](plugins/studio/skills/name-check/SKILL.md) | A product or app name cleared in one pass: each candidate screened for meaning and sound in the market's languages, read against the App Store, the Play Store and the domains by a script, then against the home trademark office and WIPO in a browser, and reported as one table where every cell is a result or says why it was not checked. |
| [<img src="assets/skills/ux-behaviour-audit.png" alt="" width="48">](plugins/studio/skills/ux-behaviour-audit/SKILL.md)<br>[ux&#8209;behaviour&#8209;audit](plugins/studio/skills/ux-behaviour-audit/SKILL.md) | Audit a UI by how users behave on it: walk one task or one bug's edge cases, six behaviour lenses, fixes weighed against the product's own philosophy, a junior-to-staff ladder, persuasion flags, case studies with video timestamps and desktop PRs, a checked report rendered in chat. Works on web, code and native apps. |
| [<img src="assets/skills/design-direction.png" alt="" width="48">](plugins/studio/skills/design-direction/SKILL.md)<br>[design&#8209;direction](plugins/studio/skills/design-direction/SKILL.md) | Direction before UI is generated: a brief with the bet against the category's assumption, one job per reference, a DESIGN.md token system for app, website or desktop, and a drift count of type, spacing, colour and radius on the built screens, rendered or read from Swift code. |
| [ui&#8209;slice](plugins/studio/skills/ui-slice/SKILL.md) | One page or flow of an existing app rebuilt as a slice, one thread and one pull request: the page's states shown with its parts named, units the owner sees one at a time, a gate on each (checks, before and after pictures, a width sweep, the drift count, fault tries), a cold review before it ships, and a record a script checks. |
| [<img src="assets/skills/moodboard.png" alt="" width="48">](plugins/studio/skills/moodboard/SKILL.md)<br>[moodboard](plugins/studio/skills/moodboard/SKILL.md) | A local library of design references from X, Threads, Instagram, YouTube or any site: each broken into its technique, a trend count across authors, and project boards where every reference has one job. |
| [character&#8209;design](plugins/studio/skills/character-design/SKILL.md) | A mascot's character decided before it is drawn: a brief with its role, personality as behaviours, moments, voice, a form checked against the category, story, body mechanic, anatomy in numbers and signature, and an anatomy the owner picks from numbered sketch rounds. |
| [<img src="assets/skills/brand-art.png" alt="" width="48">](plugins/studio/skills/brand-art/SKILL.md)<br>[brand&#8209;art](plugins/studio/skills/brand-art/SKILL.md) | Mascots, illustration sets, scene art and app icons that keep one identity: an art bible, the owner's seed, an identity pack with a hero and turnaround, one change per call through Recraft, ElevenLabs or Higgsfield, file cleanup, and a drift score against the hero. |
| [<img src="assets/skills/motion-direction.png" alt="" width="48">](plugins/studio/skills/motion-direction/SKILL.md)<br>[motion&#8209;direction](plugins/studio/skills/motion-direction/SKILL.md) | How a product moves, decided before it is built: a motion brief with one focal moment, duration and easing tokens, one runtime per job (CSS, Motion, GSAP, Rive, Lottie, HyperFrames) inside a budget, a beat sheet per sequence, and frame-by-frame review with a motion drift count. |
| [<img src="assets/skills/art-critique.png" alt="" width="48">](plugins/studio/skills/art-critique/SKILL.md)<br>[art&#8209;critique](plugins/studio/skills/art-critique/SKILL.md) | Art judged cold by a reviewer who never saw it made: six axes from identity to the art in its real placement with its copy, defects found in full-size crops, candidates ranked two at a time in both orders, the gap to premium against a benchmark, and verdicts that feed brand-art's handover gate. |

## Cast

One character, a costume for each skill. How it is made, and how a new skill gets its costume: [`art/cast/`](art/cast/README.md).

<table>
<tr><td><a href="plugins/report/skills/report-deck/SKILL.md"><img src="assets/cards/report-deck.png" alt="report-deck: the presenter" width="260"></a></td><td><a href="plugins/report/skills/report-web/SKILL.md"><img src="assets/cards/report-web.png" alt="report-web: the reader" width="260"></a></td><td><a href="project-skills/learn/SKILL.md"><img src="assets/cards/learn.png" alt="learn: the student" width="260"></a></td></tr>
<tr><td><a href="plugins/studio/skills/video-context/SKILL.md"><img src="assets/cards/video-context.png" alt="video-context: the film buff" width="260"></a></td><td><a href="plugins/studio/skills/ux-behaviour-audit/SKILL.md"><img src="assets/cards/ux-behaviour-audit.png" alt="ux-behaviour-audit: the detective" width="260"></a></td><td><a href="plugins/studio/skills/design-direction/SKILL.md"><img src="assets/cards/design-direction.png" alt="design-direction: the explorer" width="260"></a></td></tr>
<tr><td><a href="plugins/studio/skills/moodboard/SKILL.md"><img src="assets/cards/moodboard.png" alt="moodboard: the collector" width="260"></a></td><td><a href="plugins/studio/skills/brand-art/SKILL.md"><img src="assets/cards/brand-art.png" alt="brand-art: the artist" width="260"></a></td><td><a href="plugins/studio/skills/motion-direction/SKILL.md"><img src="assets/cards/motion-direction.png" alt="motion-direction: the conductor" width="260"></a></td></tr>
<tr><td colspan="3" align="center"><a href="plugins/studio/skills/art-critique/SKILL.md"><img src="assets/cards/art-critique.png" alt="art-critique: the critic" width="260"></a></td></tr>
</table>

## Layout

```
.claude-plugin/marketplace.json   the gawean marketplace: its two plugins, each by folder
plugins/<plugin>/.claude-plugin/plugin.json   one plugin's manifest
plugins/<plugin>/skills/<name>/SKILL.md       the skill: frontmatter, steps with completion criteria
plugins/<plugin>/skills/<name>/references/    files the skill points at, loaded only when needed
project-skills/<name>/    a skill for one checkout of mine, linked there and shipped in no plugin
scripts/check_skills.py   validates the manifests, frontmatter and reference links
scripts/pin_scripts.py    writes the pins in tests/requirements.txt into each script's inline metadata
tests/                    one test file per skill's scripts, and per script in scripts/
tests/trigger/            prompts that should and should not load each skill, and the runner (paid, run by hand)
mise.toml                 the tools CI pins (uv, ruff, shellcheck, node) and the tasks it runs
scripts/sync_profiles.py  syncs skills and profile/ into every Claude profile
scripts/link.sh           the skills step only
scripts/model_tiers.py    resolves profile/model-tiers.json against this machine's accounts, models and quota
scripts/thread_digest.py  one week of agent sessions as a compact digest, for the weekly review
scripts/t3_board.py       a local page of waiting threads, open pull requests and quota across projects
projects.txt              project name -> checkout path for project-scoped skills
profile/settings.json     keys merged into each profile's settings.json: plugins, marketplaces, hooks, permissions
profile/mcp.json          user-scope MCP servers; write secrets as ${VAR}, read from the env at sync time
profile/skill-sources.txt skills kept outside this repo (npx skills, but, yab, a marketplace clone), linked into each profile from where they live
profile/home/             files symlinked into each profile at the same path (rules/, CLAUDE.md, agents/)
profile/t3-aliases.json   every T3 Code alias (provider instance): name, color, profile dir, settings
profile/t3-mcp.json       MCP servers in T3 Code's gateway, which serves them to every agent T3 Code runs
profile/t3-workflows/     T3 Code workflows, copied into its workflows folder
profile/model-tiers.json  which model does which role, as ordered preferences per role
assets/                   banner, brand icon, favicon, a tile per skill in skills/, a card per skill in cards/
art/cast/                 how the cast is made: art bible, hero, face kit, costumes, build.py
AGENTS.md                 pointers for any coding agent working here
```

## Workflow

1. Finish a piece of work somewhere, run a retro, and keep what was portable.
2. Open this repository's project in T3 Code and ask for a skill from the retro. The `writing-for-agents` skill sets the house style: steps end on a checkable criterion, reference lives behind pointers.
3. Run the checker, commit, merge, then run `scripts/sync_profiles.py` (it always links from the main checkout, so a worktree being deleted never leaves dangling links).

## My own machine

Until `profile/settings.json` enables `studio@gawean` and `report@gawean`, the sync symlinks every plugin skill into each Claude profile (`~/.claude` and each `~/.claude-*` dir that T3 Code launches through `CLAUDE_CONFIG_DIR`) under its bare name, so an edit in the main checkout is live at once. With a plugin enabled there, the sync installs it from the marketplace and removes its links, so no skill is listed twice. A skill in `project-skills/` has `project: <name>` in its frontmatter and is symlinked into that repository's `.claude/skills/`, so it only triggers there; `projects.txt` maps the name to the checkout.

The rest of the shared setup lives in `profile/` and is synced the same way: plugins and their marketplaces, user MCP servers, hooks and permissions, and files like rules. Change it here, not in a profile, or the next sync puts it back.

### Commands

```sh
python3 scripts/check_skills.py   # validate every skill
mise run check                    # what CI runs: the checker, ruff, shellcheck and the script tests
python3 scripts/sync_profiles.py  # sync every profile: plugins, mcp, settings, skills, files
python3 scripts/sync_profiles.py --dry-run --only settings   # preview one step
python3 scripts/sync_profiles.py --drift    # what a profile has that the repo does not
python3 scripts/sync_profiles.py --only t3  # write this machine's T3 Code aliases, gateway MCP servers and workflows
python3 scripts/model_tiers.py show         # which account and model each role gets right now, with quota left
python3 scripts/t3_board.py --open          # the project board, on 127.0.0.1:4317
sh scripts/link.sh                # skills only
```

### Profile sync

Every change goes through `profile/` (or a skill folder) in a PR. Once it merges, each profile picks it up on its next session start: the shared `SessionStart` hook runs `sync-claude-profiles --current --pull`, which fast-forwards the main checkout (only when it is clean and on `main`) and syncs the profile that is starting. Run `python3 scripts/sync_profiles.py --pull` to update every profile at once.

| To | Change | The next sync, in every profile |
|---|---|---|
| Add a plugin | `enabledPlugins` (and its marketplace in `extraKnownMarketplaces`) in `profile/settings.json` | adds the marketplace, installs the plugin |
| Turn a plugin off | set it to `false` | keeps it installed, disabled |
| Remove a plugin | delete its `enabledPlugins` entry; delete the marketplace too if nothing else uses it | uninstalls it; removes the marketplace unless a plugin still installed in that profile needs it |
| Add, change or remove an MCP server | `profile/t3-mcp.json` for T3 Code's gateway; `profile/mcp.json` for one only Claude Code can sign in to | writes T3 Code's settings / `claude mcp add-json` / `remove` at user scope |
| Add or remove a repo skill | the skill folder, under `plugins/<plugin>/skills/` or `project-skills/` | links it / removes the link |
| Use the plugins in place of the links | `studio@gawean` and `report@gawean` in `enabledPlugins`, and the `gawean` marketplace in `extraKnownMarketplaces` | installs the plugins, removes the links of their skills |
| Add or remove a skill another tool installs | a line in `profile/skill-sources.txt`, or `!name` to skip one | links it / removes the link; the installer's copy itself is never deleted |
| Change any other setting (hooks, permissions, `env`) | `profile/settings.json` | merges it; a key or list entry deleted here is deleted there |
| Add or remove a rule, `CLAUDE.md`, agent | a file under `profile/home/` | links it / removes the link |
| Change which model does a role | `profile/model-tiers.json` | rewrites `rules/model-tiers.md` and `rules/pstack-models.md` |
| Add, change or remove a T3 Code workflow | a `.ts` file under `profile/t3-workflows/` | copies it into `~/.t3/workflows` / removes the copy |

- Profiles are `~/.claude` plus every `~/.claude-*` dir; set `CLAUDE_PROFILES=dir:dir` to choose others.
- Only what the sync added is ever removed: it records that in `<profile>/.skills-sync.json`. Anything a profile has on its own (its `theme`, a plugin tried with `/plugin`) stays. `--drift` lists those, so you can promote one into `profile/` or remove it.
- Settings are merged, not replaced: shared keys win, list entries (hooks, permission rules) are added to the profile's own.
- Skills installed by other tools stay where their installer keeps them, so an update lands everywhere. A copy identical to the source is replaced by a link; a copy that differs is left alone with a warning.
- MCP servers and plugins go through the `claude` CLI, never by editing `.claude.json`, which also holds the profile's login. OAuth MCP servers still need signing in once per profile.
- A new profile gets everything on its first session; run the sync by hand for it once if you want it ready sooner, since adding marketplaces clones them.
- This repo is public: keep tokens out of `profile/`; write them as `${VAR}` in `profile/mcp.json`.

### T3 Code aliases

An alias (Cherry, Basil, Manggo, Coconut) is a T3 Code provider instance: one Claude profile dir signed in to one account. `profile/t3-aliases.json` lists them all. Each machine picks its own in `~/.config/skills/machine.json`, which stays out of the repo because each machine has its own accounts:

```json
{ "aliases": { "coconut": true, "manggo": true, "basil": false } }
```

`true` adds the alias and turns it on, `false` adds it turned off, and an alias left out is never added. The `t3` step runs before the others, in a full sync and in the `SessionStart` hook. It writes the aliases into `~/.t3/userdata/settings.json`, which T3 Code reloads without a restart, and creates any missing profile dir, which the same run then syncs.

- One alias is one account. A machine signed in to the same account uses the same alias; a different account gets a new alias, never a reused name.
- Never change an alias's `id`: threads store it. `displayName` and `accentColor` are safe to change.
- Only the fields the catalog names are written. An alias dropped from the machine file is turned off, not deleted, so its old threads still open.
- Logins never sync. Sign in each new profile once: `CLAUDE_CONFIG_DIR=~/.claude-<alias> claude`, then `/login`, then `/mcp` for OAuth servers.
- `--drift` also lists aliases made by hand in T3 Code, so you can add them to the catalog.

### T3 Code MCP gateway

T3 Code's gateway serves its MCP servers to every agent it runs, Claude or not, and signs in to each once per machine instead of once per profile. `profile/t3-mcp.json` lists them in T3 Code's own shape (`enabled`, `transport`). The `t3` step writes them into `~/.t3/userdata/settings.json`, with or without a machine file.

- Prefer the gateway. Keep a server in `profile/mcp.json` only when the gateway cannot sign in to it: ElevenLabs offers no client registration, only hosted client metadata (CIMD), which Claude Code supports and the gateway does not.
- A server in both files shows its tools twice to Claude agents in T3 Code.
- Never write a secret here. Add a server that needs one through T3 Code, which stores the secret outside `settings.json`, and leave that server out of the repo.
- A server dropped from the file is removed, unless it was changed in T3 Code since the last sync. `--drift` lists gateway servers the repo does not have.

### Model tiers

No repository names a model. `profile/model-tiers.json` lists, for each role (orchestrator, implementation, review seats and so on), the model families to try in order. `scripts/model_tiers.py` resolves that against three things on this machine: the accounts turned on in T3 Code, the models each can run, and the quota each has left.

```sh
python3 scripts/model_tiers.py show            # the live table; skips an account under 10% of its weekly quota
python3 scripts/model_tiers.py render tiers    # the rule every Claude session loads
python3 scripts/model_tiers.py render pstack   # the same choices in the form pstack reads
```

- The `tiers` step of the sync writes both rules into each profile's `rules/` folder. They are generated per machine, so they are real files and not links, and they are not in this repository.
- A preference is a model family such as `claude-opus-*`. The newest version an account can run is taken, so a new release in a family you already use needs no edit. A new family, or a provider you start paying for, is one line in the policy.
- A role that nothing you subscribe to can fill is reported as unfilled. It is never given to a model the policy does not list. A workflow agent whose role is unfilled does not start: its run pauses until quota is back.
- The models each account can run come from `~/.config/skills/model-catalog.json`, a copy of the short list T3 Code offers for each account. Only an agent inside T3 Code can read the live list, so the `model-catalog` workflow reads it weekly and asks before it changes anything. Its first run on a new machine creates the file.
- Fable is in no role. It runs when you name it.

### T3 Code workflows

`profile/t3-workflows/` holds workflows for T3 Code's Workflows page (Settings, Labs, Workflows). The `t3` step copies them into `~/.t3/workflows`, where T3 Code reloads them. A workflow edited in that folder by hand is left alone, and `--drift` lists workflows only that folder has.

| Workflow | Runs | What it asks you |
|---|---|---|
| `skill-retro` | Monday 09:00 | Up to five proposals from the week's sessions, each to accept, reject or leave for later |
| `model-catalog` | Monday 09:30 | Whether to update the model rules, when a subscription gained or lost a model |

- `skill-retro` reads a digest that `scripts/thread_digest.py` writes to `~/.config/skills/retro/`, outside every repository because it holds client work. An accepted proposal is applied by an agent that opens a draft pull request. A rejected one is kept in the workflow store and returns only when twice as many sessions show it. One left for later, or unanswered after six days, is offered again the next week.
- Every question lands in the Workflows page's "Needs you" list. Nothing is edited before you answer.
- A step runs inside the T3 Code server. A step that starts a child process uses the async call, since a blocking one stops the server from answering.
- `t3 workflow start skill-retro --key <name> --input '{"scheduledAt":"<ISO time>"}'` runs one by hand. The upstream `t3-workflows` skill, installed with `npx skills add pingdotgg/t3code --skill t3-workflows -g`, is the reference for writing one.

### Project board

`python3 scripts/t3_board.py --open` serves one page on `127.0.0.1:4317`: the threads waiting on you across every project, what is running, open pull requests, and the quota left per account. Open it in a T3 Code Browser tab to keep it beside a thread.

On a new machine: clone this repo to `~/gawean`, copy `profile/t3-machine.example.json` to `~/.config/skills/machine.json` and edit it, run `python3 scripts/sync_profiles.py`, then sign in each profile.
