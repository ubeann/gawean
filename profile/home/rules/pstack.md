## pstack in Claude Code

pstack names `/deslop` as shipping in the `cursor-team-kit` plugin. That plugin has no Claude Code build, so `deslop` is linked as a personal skill. Where a pstack step asks for `/deslop`, run the `deslop` skill with the Skill tool. Never skip the step as "not installed".

pstack reads its model per role from `rules/pstack-models.md`. `scripts/model_tiers.py` in the gawean repository generates that file, so change `profile/model-tiers.json` there and never run `/setup-pstack`.
