import assert from "node:assert/strict";
import { chmodSync, mkdtempSync, realpathSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import plugin from "./index.ts";

/** OpenCode 2's plugin context, as far as drexhunt uses it, with the explore subagent's own rules. */
async function host(explore: { action: string; resource: string; effect: string }[] = []) {
	const directory = realpathSync(mkdtempSync(join(tmpdir(), "repo-")));
	const tools: Record<string, any> = {};
	const hooks: Record<string, (event: any) => unknown> = {};
	const agents: Record<string, { permissions: typeof explore }> = {
		explore: { permissions: [{ action: "*", resource: "*", effect: "deny" }, ...explore] },
	};
	const ctx = {
		location: { directory },
		tool: { transform: async (fn: (editor: any) => void) => fn({ add: (tool: any) => void (tools[tool.name] = tool) }) },
		agent: {
			transform: async (fn: (editor: any) => void) =>
				fn({ update: (id: string, edit: (agent: any) => void) => agents[id] && edit(agents[id]) }),
		},
		session: { hook: async (name: string, fn: (event: any) => unknown) => void (hooks[name] = fn) },
	};
	await plugin.setup(ctx);
	return { directory, tools, hooks, agents };
}

test("OpenCode 2: one plugin holds both shapes, `server` for OpenCode 1 and `setup` for OpenCode 2", () => {
	assert.equal(plugin.id, "drexhunt");
	assert.equal(typeof plugin.server, "function");
	assert.equal(typeof plugin.setup, "function");
});

test("OpenCode 2: the tool runs a search in the plugin's directory and returns its ranking", async () => {
	const dir = mkdtempSync(join(tmpdir(), "drexhunt-oc2-"));
	process.env.DREXHUNT_BIN = join(dir, "drexhunt");
	writeFileSync(process.env.DREXHUNT_BIN, '#!/bin/sh\nprintf "%s\\n" "$@"; echo "cwd $(pwd -P)"; echo "agent $AI_AGENT"\n');
	chmodSync(process.env.DREXHUNT_BIN, 0o755);
	delete process.env.AI_AGENT;
	const { directory, tools } = await host();
	assert.match(tools.drexhunt.description, /^Find where in the repository/);
	assert.deepEqual(tools.drexhunt.input.required, ["question"]);
	assert.equal(tools.drexhunt.options.codemode, false);
	const { content } = await tools.drexhunt.execute({ question: "where is X", scope: "@src" }, { signal: new AbortController().signal });
	assert.deepEqual(content.trim().split("\n"), [
		...["search", "where is X", "--root", directory, "--scope", "src"],
		`cwd ${directory}`,
		"agent opencode",
	]);
});

test("OpenCode 2: the explore subagent may use the tool, unless a rule of the user's names it", async () => {
	assert.deepEqual((await host()).agents.explore.permissions.at(-1), { action: "drexhunt", resource: "*", effect: "allow" });
	const own = { action: "drexhunt", resource: "*", effect: "deny" };
	assert.deepEqual((await host([own])).agents.explore.permissions.at(-1), own);
});

test("OpenCode 2: every request's system prompt gets the guidelines", async () => {
	const { hooks } = await host();
	const request = { system: [{ type: "text", text: "OpenCode's own" }] };
	await hooks.context(request);
	assert.equal(request.system.length, 2);
	assert.equal(request.system[1].type, "text");
	assert.match(request.system[1].text, /^- Use drexhunt to start code discovery/);
});
