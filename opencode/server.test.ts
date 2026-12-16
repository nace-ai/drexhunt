import assert from "node:assert/strict";
import { chmodSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { search, server } from "./server.ts";

/** A stand-in for `drexhunt`: prints its arguments one a line, then exits as `EXIT` says, with `ERR` on stderr. */
function fake(script: string): string {
	const dir = mkdtempSync(join(tmpdir(), "drexhunt-oc-"));
	const bin = join(dir, "drexhunt");
	writeFileSync(bin, `#!/bin/sh\n${script}\n`);
	chmodSync(bin, 0o755);
	return bin;
}

/** OpenCode's `tool` helper as far as the plugin uses it. */
const field = (): any => ({ describe: () => field(), optional: () => field() });
const tool: any = Object.assign((definition: object) => definition, { schema: { string: field } });

test("the tool runs a search in the session's directory and returns its ranking", async () => {
	process.env.DREXHUNT_BIN = fake('printf "%s\\n" "$@"; echo "cwd $(pwd -P)"; echo "agent $AI_AGENT"');
	delete process.env.AI_AGENT;
	const root = mkdtempSync(join(tmpdir(), "repo-"));
	const { drexhunt } = server({}, tool).tool;
	assert.match(drexhunt.description, /^Find where in the repository/);
	assert.match(drexhunt.description, /Incomplete:/);
	const out = await drexhunt.execute({ question: "where is X", scope: "@src " }, { directory: root });
	const lines = out.trim().split("\n");
	assert.deepEqual(lines.slice(0, 6), ["search", "where is X", "--root", root, "--scope", "src"]);
	assert.match(lines[6], /^cwd .*repo-/);
	assert.equal(lines[7], "agent opencode");
});

test("the explore subagent may use the tool, unless the user's config says otherwise", async () => {
	const { config } = server({}, tool);
	const fresh: any = {};
	await config(fresh);
	assert.deepEqual(fresh.agent.explore.permission, { drexhunt: "allow" });
	const own: any = { agent: { explore: { permission: { drexhunt: "deny", bash: "ask" } } } };
	await config(own);
	assert.deepEqual(own.agent.explore.permission, { drexhunt: "deny", bash: "ask" });
});

test("every system prompt gets the guidelines", async () => {
	const output = { system: ["OpenCode's own"] };
	await server({}, tool)["experimental.chat.system.transform"]({}, output);
	assert.equal(output.system.length, 2);
	assert.match(output.system[1], /^- Use drexhunt to start code discovery/);
});

test("an incomplete search's ranking comes back; with no ranking, stderr is the error", async () => {
	process.env.DREXHUNT_BIN = fake('echo "1. a.py"; echo "Incomplete: 1 of 3 asks"; exit 1');
	assert.match(await search("q", tmpdir()), /Incomplete: 1 of 3 asks/);
	process.env.DREXHUNT_BIN = fake('echo "drexhunt: no key: set SYSTEM1_API_KEY" >&2; exit 2');
	await assert.rejects(search("q", tmpdir()), /no key: set SYSTEM1_API_KEY/);
});

test("a missing command says how to install it", async () => {
	process.env.DREXHUNT_BIN = join(tmpdir(), "no-such-drexhunt");
	await assert.rejects(search("q", tmpdir()), /drexhunt is not installed: install it with uv tool install/);
});
