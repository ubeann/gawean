// Weekly review of the owner's agent sessions.
//
// Every Monday one agent reads a digest of the week's sessions and returns at
// most five proposals. Each proposal becomes one question in the Workflows
// page's "Needs you" list. An accepted proposal is applied by an agent that
// opens a draft pull request in the checkout it names. A rejected one is kept
// in the store, so the reviewer does not raise it again. One answered "later",
// or not answered in six days, is kept too and offered again the next week.
//
// The agents run on the model scripts/model_tiers.py picks. When no account in
// the policy can run one, that step fails and the run pauses. It retries by
// itself three times; after that, `t3 workflow resume <run>` once quota is back.
//
// scripts/sync_profiles.py copies this file into T3 Code's workflows folder.
// Edit it in the gawean repository, and raise `version` when the body changes
// while a run is unfinished.
//
// Start a run by hand:
//   t3 workflow start skill-retro --key <any name> --input '{"scheduledAt":"2026-12-23T00:00:00+07:00"}'
// The window runs from the stored cursor, or seven days back, to `scheduledAt`.
// Move the cursor with:
//   t3 workflow store set skill-retro/cursor '"2026-12-16T00:00:00+07:00"'
import { execFile } from "node:child_process";
import { mkdirSync, realpathSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { promisify } from "node:util";

const { workflow, step, agent, ask, stop, title, daily, store, Tick } = T3;

// Always the async call. A step runs inside the T3 Code server, and the tools
// below may ask that same server, so a blocking call would stop it answering.
const exec = promisify(execFile);
const run = (file, args, timeout) =>
  Effect.promise(() => exec(file, args, { encoding: "utf8", timeout, maxBuffer: 16 * 1024 * 1024 }));

const STATE_DIR = join(homedir(), ".config/skills/retro");
const SYNC_LINK = join(homedir(), ".local/bin/sync-claude-profiles");
const WEEK_MS = 7 * 24 * 60 * 60 * 1000;
const MAX_PROPOSALS = 5;

const Model = Schema.Struct({
  instanceId: Schema.String,
  model: Schema.String,
  options: Schema.Array(Schema.Struct({ id: Schema.String, value: Schema.String })),
});

const Proposal = Schema.Struct({
  id: Schema.String,
  title: Schema.String,
  problem: Schema.String,
  sessions: Schema.Number,
  evidence: Schema.String,
  repository: Schema.String,
  target: Schema.String,
  change: Schema.String,
  effect: Schema.String,
});

const Decision = Schema.Struct({
  id: Schema.String,
  title: Schema.String,
  choice: Schema.Literals(["accept", "reject"]),
  reason: Schema.NullOr(Schema.String),
  sessions: Schema.Number,
  decidedAt: Schema.String,
});

const cursor = store.entry("skill-retro/cursor", Schema.String);
const DECIDED = "skill-retro/decided/";
const DEFERRED = "skill-retro/deferred/";

// A run that waited on its answers can finish after a later run, so the cursor only moves forward.
const advance = (until) =>
  Effect.gen(function* () {
    const reached = yield* cursor.get;
    if (Option.isNone(reached) || Date.parse(reached.value) < Date.parse(until)) yield* cursor.set(until);
  });

const modelFor = (repo, role) =>
  Effect.promise(() =>
    exec("python3", [join(repo, "scripts/model_tiers.py"), "show", "--json"], { encoding: "utf8", timeout: 60000 }).then(
      ({ stdout }) => {
        const pick = JSON.parse(stdout).roles[role];
        if (!pick) throw new Error(`no account in the model policy can run "${role}" now`);
        return { instanceId: pick.instanceId, model: pick.model, options: pick.options };
      },
    ),
  );

const defaultBranch = (repository) =>
  Effect.promise(() =>
    exec("git", ["-C", repository, "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], { encoding: "utf8", timeout: 15000 })
      .then(({ stdout }) => stdout.trim() || null)
      .catch(() => null),
  );

const reviewBrief = (plan) => `You review one week of the owner's agent sessions and propose at most ${MAX_PROPOSALS} changes to how they work. The owner accepts or rejects each proposal afterwards. You edit nothing and open nothing.

Inputs:
- Digest: ${plan.digest}. JSON with one entry per session: the owner's prompts, the skills loaded, counters, and under "plugins" the community plugins whose upstream changed. It holds client work, so your result quotes none of it and names no client.
- Ledger: ${plan.ledger}. The proposals the owner already decided.
- Deferred: ${plan.deferred}. The proposals the owner postponed or left unanswered.
- The skills and rules those sessions ran on: this repository (plugins/*/skills, project-skills, profile/home/rules) and the installed plugin skills under ~/.claude*/plugins/cache.

Steps:
1. Read the whole digest. List every pattern of these kinds, with the number of sessions it appears in: an instruction the owner repeats across sessions; a correction given more than once; a question an agent asked that a rule could have answered; a skill that fits the work and was not loaded; a check reported as failing more than once; steps the owner gives one at a time that one standing grant would cover; a community skill used this week whose upstream changed. Done when every session in the digest has been read.
2. Keep a pattern only when it appears in two or more sessions, or caused one costly incident (a lost run, a broken build, hours redone), and would still hold in six months.
3. For each kept pattern, open the file it would change. Drop the pattern if that file already says it clearly. When a script, hook or check can enforce the change, propose that and not prose.
4. Read the ledger. A rejected id returns only when its session count is at least double the count recorded there. An accepted id returns only as a follow-up, with "-followup" added to the id, when the pattern persists in sessions after its decision date.
5. Read the deferred proposals. Offer each again with its id unchanged, unless its target file now says it. Add this week's sessions to its count when they show the same pattern.
6. Return the strongest ${MAX_PROPOSALS} or fewer, strongest first, deferred ones included. An empty list is a valid result.

Each proposal:
- id: kebab-case, built from the target and the rule, so the same proposal gets the same id next week.
- title: at most 90 characters, starting with a verb.
- problem: what happens today, in neutral words.
- sessions: the number of sessions that show it.
- evidence: the session ids and dates that show it. No quotes.
- repository: the absolute path of the checkout to change. A change to a shared skill or rule goes to ${plan.repo}; a rule for one project goes to that project's checkout.
- target: the file in that checkout to change or create.
- change: the exact edit, ready to apply.
- effect: what you expect to be different, stated so next week's digest can confirm it.`;

const applyBrief = (repository, proposals) => `The owner accepted these workflow improvements from the weekly session review. Apply them in this repository and open one draft pull request for all of them.

Follow this repository's AGENTS.md, including its checks. Open the pull request as a draft. The repository may be public: describe each change in neutral words, name no client, project or person, and quote no session. If this checkout has no remote, make the edits, leave them uncommitted and say so in your summary.

Accepted proposals:
${JSON.stringify(proposals, null, 2)}

Done when every proposal is applied or you have said why one could not be, the repository's checks pass, and the draft pull request is open. Return its URL, or an empty string when there is none.`;

workflow(
  "skill-retro",
  {
    version: 1,
    payload: Tick,
    triggers: [daily("09:00", { weekdays: [1] })],
    asks: { proposal: "Workflow proposal" },
    concurrency: 1,
  },
  Effect.fn(function* (tick) {
    yield* title(`Session review to ${tick.scheduledAt.slice(0, 10)}`);

    const plan = yield* step(
      "prepare",
      {
        returns: Schema.Struct({
          repo: Schema.String,
          since: Schema.String,
          until: Schema.String,
          digest: Schema.String,
          ledger: Schema.String,
          deferred: Schema.String,
          sessions: Schema.Number,
          postponed: Schema.Number,
        }),
      },
      Effect.gen(function* () {
        const repo = dirname(dirname(realpathSync(SYNC_LINK)));
        const until = tick.scheduledAt;
        const since = Option.getOrElse(yield* cursor.get, () =>
          new Date(Date.parse(until) - WEEK_MS).toISOString(),
        );
        mkdirSync(STATE_DIR, { recursive: true });
        const digest = join(STATE_DIR, `digest-${until.slice(0, 10)}.json`);
        const { stdout } = yield* run(
          "python3",
          [join(repo, "scripts/thread_digest.py"), "--since", since, "--until", until, "--out", digest, "--plugins"],
          10 * 60 * 1000,
        );
        const summary = JSON.parse(stdout.trim().split("\n").pop());
        const ledger = join(STATE_DIR, "ledger.json");
        const decided = yield* store.entries(DECIDED, Decision);
        writeFileSync(ledger, JSON.stringify(decided.map((row) => row.value), null, 2));
        const deferred = join(STATE_DIR, "deferred.json");
        const postponed = yield* store.entries(DEFERRED, Proposal);
        writeFileSync(deferred, JSON.stringify(postponed.map((row) => row.value), null, 2));
        return { repo, since, until, digest, ledger, deferred, sessions: summary.sessions, postponed: postponed.length };
      }),
    );

    if (plan.sessions === 0 && plan.postponed === 0) {
      yield* step("advance-empty", { returns: Schema.Void }, store.transaction(advance(plan.until)));
      return yield* stop("no sessions in the window");
    }

    const reviewer = yield* step("review-model", { returns: Model }, modelFor(plan.repo, "judgment and prose"));

    const review = yield* agent("review", {
      project: plan.repo,
      title: `Session review to ${plan.until.slice(0, 10)}`,
      brief: reviewBrief(plan),
      returns: Schema.Struct({ proposals: Schema.Array(Proposal) }),
      timeout: "2 hours",
      model: reviewer,
    });
    const proposals = review.value.proposals.slice(0, MAX_PROPOSALS);

    const answers = yield* Effect.all(
      proposals.map((proposal, index) =>
        ask(`proposal/${index + 1}`, {
          title: proposal.title.slice(0, 120),
          choices: ["accept", "reject", "later"],
          kind: "proposal",
          data: proposal,
          timeout: "6 days",
        }),
      ),
      { concurrency: MAX_PROPOSALS },
    );
    const isDecided = (answer) => Option.isSome(answer) && answer.value.choice !== "later";
    const postponed = proposals.filter((proposal, index) => !isDecided(answers[index]));
    const decided = proposals
      .map((proposal, index) => ({ proposal, answer: answers[index] }))
      .filter(({ answer }) => isDecided(answer))
      .map(({ proposal, answer }) => ({
        proposal,
        choice: answer.value.choice,
        reason: answer.value.reason ?? null,
      }));

    const accepted = decided.filter(({ choice }) => choice === "accept").map(({ proposal }) => proposal);
    const repositories = [...new Set(accepted.map((proposal) => proposal.repository))].sort();

    const bases = yield* step(
      "record",
      { returns: Schema.Array(Schema.NullOr(Schema.String)) },
      Effect.gen(function* () {
        const decidedAt = new Date().toISOString();
        yield* store.transaction(
          Effect.gen(function* () {
            for (const { proposal, choice, reason } of decided) {
              yield* store.entry(DECIDED + proposal.id, Decision).set({
                id: proposal.id,
                title: proposal.title,
                choice,
                reason,
                sessions: proposal.sessions,
                decidedAt,
              });
              yield* store.entry(DEFERRED + proposal.id, Proposal).delete;
            }
            for (const proposal of postponed) {
              yield* store.entry(DEFERRED + proposal.id, Proposal).set(proposal);
            }
            yield* advance(plan.until);
          }),
        );
        const found = [];
        for (const repository of repositories) found.push(yield* defaultBranch(repository));
        return found;
      }),
    );

    if (accepted.length === 0) {
      return { proposed: proposals.length, accepted: 0, pullRequests: [] };
    }
    const implementer = yield* step("apply-model", { returns: Model }, modelFor(plan.repo, "implementation"));

    const applied = yield* Effect.all(
      repositories.map((repository, index) =>
        agent.try(`apply/${index + 1}`, {
          project: repository,
          title: `Apply review proposals ${plan.until.slice(0, 10)}`,
          brief: applyBrief(repository, accepted.filter((proposal) => proposal.repository === repository)),
          workspace: bases[index]
            ? { type: "worktree", baseRef: bases[index], startFromOrigin: true }
            : { type: "root" },
          returns: Schema.Struct({ pullRequest: Schema.String, summary: Schema.String }),
          timeout: "3 hours",
          model: implementer,
        }),
      ),
      { concurrency: 2 },
    );

    return {
      proposed: proposals.length,
      accepted: accepted.length,
      pullRequests: applied.map((result, index) =>
        result.outcome === "done"
          ? { repository: repositories[index], pullRequest: result.value.pullRequest }
          : { repository: repositories[index], failed: result.reason },
      ),
    };
  }),
);
