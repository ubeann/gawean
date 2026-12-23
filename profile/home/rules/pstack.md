## pstack in Claude Code

pstack names `/deslop` as shipping in the `cursor-team-kit` plugin. That plugin has no Claude Code build, so `deslop` is linked as a personal skill. Where a pstack step asks for `/deslop`, run the `deslop` skill with the Skill tool. Never skip the step as "not installed".

pstack's `worker.md` tells a worker to open every pull request ready for review. The owner's git rules win: a pull request opens as a draft unless the owner says it is ready. `worker.md` yields only to a kickoff that says so outright, so write "Open the pull request as a draft." in every kickoff whose worker may open one.

pstack reads its model per role from `rules/pstack-models.md`. `scripts/model_tiers.py` in the gawean repository generates that file, so change `profile/model-tiers.json` there and never run `/setup-pstack`.
