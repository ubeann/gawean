## Repository defaults

These hold in every repository of the owner's, so a new repository needs no setup run. A repository's own `AGENTS.md` or `docs/agents/` wins where it says otherwise: when `docs/agents/` exists, read it before using the tracker, even if `AGENTS.md` does not point to it.

## Agent skills

### Issue tracker

GitHub Issues on the checkout's `origin`, through `gh`. A checkout with no remote keeps issues as markdown files under `.scratch/<feature>/`.

### Triage labels

The five default names: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. Create a missing one with `gh label create` when it is first applied.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repository root, each created when there is a first term or decision to record.

## Agent docs

Shared instructions go in `AGENTS.md`, and `CLAUDE.md` is the one line `@AGENTS.md`. A skill that needs a file the repository lacks (`PRODUCT.md`, `DESIGN.md`, a changelog folder) creates it on first use.
