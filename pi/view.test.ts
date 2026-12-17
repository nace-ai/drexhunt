import assert from "node:assert/strict";
import { test } from "node:test";
import { emptyState, merge, render, rows } from "./view.ts";

const plain = (_color: string, text: string) => text;

function trace(phase: string, nodes: object[], extra: object = {}) {
	return { type: "trace", phase, nodes, asks: 3, cost_usd: 0.0012, elapsed_ms: 1500, ...extra };
}

const walk = [
	{ type: "index", done: 2, total: 4 },
	trace("descend", [
		{ id: "root", kind: "root", label: ".", detail: "4 files", state: "opened" },
		{ id: "d:pkg", parent: "root", kind: "folder", label: "pkg", state: "kept", score: 0.9 },
		{ id: "d:web", parent: "root", kind: "folder", label: "web", state: "pruned", score: 0.04 },
		{ id: "f:pkg/billing.py", parent: "d:pkg", kind: "file", label: "pkg/billing.py", state: "asking" },
	]),
	trace("parts", [
		{ id: "f:pkg/billing.py", state: "opened", score: 0.85 },
		{ id: "p:1", parent: "f:pkg/billing.py", kind: "part", label: "def invoice_total", state: "chosen", score: 0.8 },
	]),
];

test("the walk draws as a tree, the pruned counted on a line, the parent's label not repeated", () => {
	const state = emptyState();
	merge(state, walk[0]);
	assert.match(render(state, 100, plain, false)[0], /indexing 2\/4 files/);
	for (const event of walk.slice(1)) merge(state, event);
	const drawn = render(state, 100, plain, false);
	assert.match(drawn[0], /judging every part of the kept files by its card · 3 asks · \$0\.0012 · 1\.5s/);
	assert.match(drawn[1], /^● descend .* ⠴ parts .* ○ read/);
	assert.deepEqual(
		rows(state).map((r) => r.lead + (r.node?.label ?? r.summary)),
		[".", "├─ pkg", "│  └─ pkg/billing.py", "│     └─ def invoice_total", "└─ … 1 more pruned, best 0.04"],
	);
	assert.ok(drawn.some((l) => l.includes("■ billing.py ") && l.includes(" 0.85 ✓")));
	assert.ok(drawn.every((l) => [...l].length <= 100));
});

test("a finished search shows the ranking, and an incomplete one says so", () => {
	const state = emptyState();
	for (const event of walk) merge(state, event);
	merge(state, trace("done", [], { finished: true, ranking: [{ path: "pkg/billing.py", score: 0.91, where: "def invoice_total (1-3)" }] }));
	merge(state, { type: "result", exit: 1, errors: { "HTTP 503": 2 } });
	const drawn = render(state, 100, plain, false);
	assert.match(drawn[0], /✓ ranked in 1\.5s · 3 asks · \$0\.0012 · incomplete: System 1 failed 2 requests/);
	assert.equal(drawn[1], "1. 0.91 pkg/billing.py  def invoice_total (1-3)");
	assert.equal(render(state, 30, plain, false)[1], "1. 0.91 pkg/billing.py  def i…"); // fitted here, not by pi-tui
	assert.ok(render(state, 100, plain, true).length > drawn.length); // expanded: the walk too
	assert.deepEqual(JSON.parse(JSON.stringify(state)), state); // pi keeps it with the result
});

test("an error is the one line drawn", () => {
	const state = emptyState();
	merge(state, { type: "error", text: "drexhunt: System 1 did not answer", exit: 1 });
	assert.deepEqual(render(state, 80, plain, false), ["✗ drexhunt: System 1 did not answer"]);
});
