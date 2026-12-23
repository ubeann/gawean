// Weekly check for models the owner's subscriptions gained or lost.
//
// T3 Code's live model list is reachable only from inside an agent session, so
// one small agent reads it and returns it as data. The list is the short one
// T3 Code offers by default, not every model an account can reach. If it differs from the
// catalog scripts/model_tiers.py resolves against, the difference becomes one
// question in the "Needs you" list. On "update" the catalog is replaced and the
// sync script rewrites the model rules in every Claude profile.
//
// scripts/sync_profiles.py copies this file into T3 Code's workflows folder.
// Edit it in the gawean repository, and raise `version` when the body changes
// while a run is unfinished.
//
// Start a run by hand:
//   t3 workflow start model-catalog --key <any name> --input '{"scheduledAt":"2026-12-23T00:00:00+07:00"}'
import { execFile } from "node:child_process";
import { realpathSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";

const { workflow, step, agent, ask, stop, title, daily, Tick } = T3;

const SYNC_LINK = join(homedir(), ".local/bin/sync-claude-profiles");

// Always the async call: a step runs inside the T3 Code server, and a blocking
// child process would stop it answering.
const python = (script, args, input) =>
  Effect.promise(
    () =>
      new Promise((resolve, reject) => {
        const child = execFile(
          "python3",
          [script, ...args],
          { encoding: "utf8", timeout: 120000, maxBuffer: 16 * 1024 * 1024 },
          (error, stdout, stderr) => (error ? reject(new Error(stderr || error.message)) : resolve(stdout)),
        );
        // A child that exits before it has read its input fails through the callback above.
        // Without this listener the broken pipe would be an uncaught error in the server.
        child.stdin.on("error", () => {});
        child.stdin.end(input ?? "");
      }),
  );

const Capabilities = Schema.Struct({
  providers: Schema.Array(
    Schema.Struct({
      providerInstanceId: Schema.String,
      driverKind: Schema.String,
      canRunChildTask: Schema.Boolean,
      models: Schema.Array(
        Schema.Struct({
          id: Schema.String,
          options: Schema.Array(Schema.Struct({ id: Schema.String, values: Schema.Array(Schema.String) })),
        }),
      ),
    }),
  ),
});

const Difference = Schema.Struct({
  added: Schema.Array(Schema.String),
  removed: Schema.Array(Schema.String),
  options: Schema.Array(Schema.String),
  changed: Schema.Boolean,
  written: Schema.Boolean,
});

const catalogBrief = `Report the models T3 Code can run on this machine right now. Change nothing.

1. Load the tool with ToolSearch, query "select:mcp__t3-code__orchestrator_capabilities", and call it with {"refresh": true}.
2. Return every provider in its answer, including the ones that cannot run a child task. For each: providerInstanceId, driverKind, canRunChildTask, and its models. For each model: id, and the options whose values are all strings, each as id and values. Leave out options with boolean values.

Done when your result lists the same providers and model ids as the tool's answer, copied character for character.`;

workflow(
  "model-catalog",
  {
    version: 1,
    payload: Tick,
    triggers: [daily("09:30", { weekdays: [1] })],
    asks: { models: "Model catalog change" },
    concurrency: 1,
  },
  Effect.fn(function* (tick) {
    yield* title(`Model catalog ${tick.scheduledAt.slice(0, 10)}`);

    const repo = yield* step(
      "repo",
      { returns: Schema.String },
      Effect.sync(() => dirname(dirname(realpathSync(SYNC_LINK)))),
    );
    const tiers = join(repo, "scripts/model_tiers.py");

    const live = yield* agent("read-catalog", {
      project: repo,
      title: `Model catalog ${tick.scheduledAt.slice(0, 10)}`,
      brief: catalogBrief,
      returns: Capabilities,
      timeout: "20 minutes",
    });
    const answer = JSON.stringify(live.value);

    const difference = yield* step(
      "compare",
      { returns: Difference },
      Effect.map(python(tiers, ["snapshot", "--dry-run", "--json"], answer), (stdout) => JSON.parse(stdout)),
    );
    if (!difference.changed) return yield* stop("the catalog is unchanged");

    const decision = yield* ask("update", {
      title:
        `Models changed: ${difference.added.length} added, ${difference.removed.length} removed, ` +
        `${difference.options.length} with new effort levels. Update the model rules?`,
      choices: ["update", "skip"],
      kind: "models",
      data: difference,
      timeout: "6 days",
    });
    if (Option.isNone(decision) || decision.value.choice === "skip") {
      return yield* stop("the owner kept the current catalog");
    }

    yield* step(
      "write",
      { returns: Difference },
      Effect.map(python(tiers, ["snapshot", "--json"], answer), (stdout) => JSON.parse(stdout)),
    );
    const synced = yield* step(
      "sync-rules",
      { returns: Schema.String },
      python(join(repo, "scripts/sync_profiles.py"), ["--only", "tiers"]),
    );
    return { added: difference.added, removed: difference.removed, options: difference.options, synced: synced.trim() };
  }),
);
