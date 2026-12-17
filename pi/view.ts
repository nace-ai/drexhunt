// The search drawn from `drexhunt search --jsonl`: a trimmed port of Intern's view (extensions/drexhunt/code_view.py).
// Pure functions of the events, no pi imports, so `node --test` runs them. The state is plain JSON: pi keeps it with
// the tool result and draws a finished search again from it after a reload.

export type Phase = "descend" | "parts" | "read" | "compare" | "done";
export type Color = "accent" | "muted" | "dim" | "success" | "error" | "warning" | "text" | "toolTitle";
export type Paint = (color: Color, text: string) => string;

export interface SearchNode {
	id: string;
	parent?: string | null;
	kind: "root" | "folder" | "group" | "file" | "part";
	label: string;
	detail?: string;
	state: string;
	score?: number | null;
	read?: number | null;
	final?: number | null;
	cut?: number | null;
}

export interface Ranked {
	path: string;
	score: number;
	where?: string;
}

export interface State {
	phase?: Phase;
	order: string[];
	nodes: Record<string, SearchNode>;
	asks: number;
	cost: number;
	elapsed: number;
	fileCut?: number | null;
	ranking: Ranked[];
	finished: boolean;
	index?: { done: number; total: number };
	/** The process's exit: 0 complete, 1 some or all asks unanswered, 2 usage. */
	exit?: number;
	failed?: Record<string, number>;
	error?: string;
}

export const PHASES: Phase[] = ["descend", "parts", "read", "compare", "done"];
const PHASE_NAMES: Record<Phase, string> = {
	descend: "descend",
	parts: "parts",
	read: "read",
	compare: "compare",
	done: "ranked",
};
const PHASE_HINTS: Record<Phase, string> = {
	descend: "judging folders and groups of files, best first",
	parts: "judging every part of the kept files by its card",
	read: "reading the text of the best parts",
	compare: "the top files side by side",
	done: "ranked",
};
const SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏";
const BAR = 12;
/** How far the bars sit from the left edge, at most: next to the labels on a wide terminal. */
const LABEL_MAX = 52;
const PARTS_SHOWN = 3;
export const ROWS_RUNNING = 14;
export const RANKED_SHOWN = 5;
/** search.py's GAP: a file below the best one's score times this is not among the places. */
const GAP = 0.25;

export function emptyState(): State {
	return { order: [], nodes: {}, asks: 0, cost: 0, elapsed: 0, ranking: [], finished: false };
}

/** One line of `drexhunt search --jsonl` into the state. */
export function merge(state: State, event: any): void {
	switch (event?.type) {
		case "index":
			state.index = { done: event.done, total: event.total };
			break;
		case "trace":
			state.phase = event.phase;
			for (const node of event.nodes ?? []) {
				if (!(node.id in state.nodes)) state.order.push(node.id);
				state.nodes[node.id] = { ...state.nodes[node.id], ...node };
			}
			state.asks = event.asks ?? state.asks;
			state.cost = event.cost_usd ?? state.cost;
			state.elapsed = event.elapsed_ms ?? state.elapsed;
			if (event.file_cut != null) state.fileCut = event.file_cut;
			if (event.finished) {
				state.finished = true;
				state.ranking = event.ranking ?? [];
			}
			break;
		case "result":
			state.exit = event.exit;
			state.failed = event.errors;
			break;
		case "error":
			state.exit = event.exit;
			state.error = event.text;
			break;
	}
}

function spin(state: State): string {
	return SPINNER[Math.floor(state.elapsed / 100) % SPINNER.length];
}

function value(n: SearchNode): number {
	return n.final ?? n.score ?? 0;
}

function fit(text: string, width: number, keepEnd: boolean): string {
	const chars = [...text];
	if (chars.length <= width) return text + " ".repeat(width - chars.length);
	if (width <= 1) return "…".slice(0, width);
	return keepEnd ? `…${chars.slice(chars.length - width + 1).join("")}` : `${chars.slice(0, width - 1).join("")}…`;
}

/** The text cut to width with its own "…". pi-tui's truncateToWidth resets the style before its "...", which leaves a
 * hole in the tool box's background, so lines are fitted here before pi sees them. */
export function clip(text: string, width: number): string {
	return [...text].length <= width ? text : fit(text, width, false);
}

/** A score as a bar of half cells, the survivor rule's cut as a tick across it. */
export function bar(p: number, cut: number | null | undefined, fill: Color, paint: Paint): string {
	const halves = Math.round(Math.min(Math.max(p, 0), 1) * BAR * 2);
	const full = Math.floor(halves / 2);
	const half = halves % 2;
	const tick = cut == null ? -1 : Math.min(BAR - 1, Math.floor(Math.min(Math.max(cut, 0), 1) * BAR));
	let out = "";
	for (let i = 0; i < BAR; i++) {
		if (i === tick) out += paint("accent", i < full ? "┿" : "┼");
		else if (i < full) out += paint(fill, "━");
		else if (i === full && half) out += paint(fill, "╸");
		else out += paint("dim", "─");
	}
	return out;
}

function glyph(n: SearchNode, opened: boolean): string {
	switch (n.kind) {
		case "root":
			return "◉";
		case "folder":
			return opened ? "▾" : "▸";
		case "group":
			return opened ? "◆" : "◇";
		case "file":
			return opened ? "■" : "□";
		default:
			return n.state === "chosen" ? "★" : n.read != null ? "•" : "·";
	}
}

function mark(n: SearchNode, state: State, paint: Paint): string {
	switch (n.state) {
		case "asking":
		case "reading":
			return paint("accent", spin(state));
		case "chosen":
			return paint("success", "★");
		case "kept":
		case "opened":
		case "read":
			return paint("success", "✓");
		case "pruned":
			return paint("dim", "✗");
		case "skipped":
			return paint("warning", "⊘");
		default:
			return " ";
	}
}

function fillOf(n: SearchNode): Color {
	if (n.state === "chosen") return "success";
	if (n.state === "pruned") return "dim";
	if (n.state === "skipped") return "warning";
	return n.state === "scored" || n.state === "asking" ? "muted" : "text";
}

/** The folder the nearest tree node above `id` stands for ("" at the top). */
function folderOf(state: State, id: string | null | undefined): string {
	while (id != null) {
		const n = state.nodes[id];
		if (!n) return "";
		if (n.kind === "root" || n.kind === "folder" || n.kind === "group") {
			const head = n.label.split(" · ")[0];
			return head === "." ? "" : head;
		}
		id = n.parent;
	}
	return "";
}

/** A node's label without what its parents already say: `retry.py` under `providers`. */
function shortLabel(state: State, n: SearchNode): string {
	if (n.kind === "part" || n.kind === "root") return n.label;
	const base = folderOf(state, n.parent);
	if (n.kind === "file") return base && n.label.startsWith(`${base}/`) ? n.label.slice(base.length + 1) : n.label;
	const [head, ...more] = n.label.split(" · ");
	const rest = more.join(" · ").replace(/^\[|\]$/g, "").replace("(files)", "files").replace("(files ", "files ").replace(")", "");
	if (head === base || head === ".") return rest || head;
	const short = base && head.startsWith(`${base}/`) ? head.slice(base.length + 1) : head;
	return short + (n.kind === "folder" ? "/" : "") + (more.length ? ` · ${rest}` : "");
}

type Row = { lead: string; node?: SearchNode; summary?: string };

/** The tree as rows, best first: a file's best parts (and those read or chosen), a node's live children, the pruned
 * ones counted on one line. */
export function rows(state: State): Row[] {
	const children = new Map<string | null, SearchNode[]>();
	for (const id of state.order) {
		const n = state.nodes[id];
		const key = n.parent ?? null;
		if (!children.has(key)) children.set(key, []);
		children.get(key)!.push(n);
	}
	const out: Row[] = [];
	const walk = (n: SearchNode, lead: string, last: boolean, top: boolean) => {
		out.push({ lead: lead + (top ? "" : last ? "└─ " : "├─ "), node: n });
		const kids = [...(children.get(n.id) ?? [])].sort((a, b) => (a.score == null ? 1 : 0) - (b.score == null ? 1 : 0) || value(b) - value(a));
		let shown: SearchNode[];
		let what: string;
		if (kids[0]?.kind === "part") {
			shown = kids.filter((k, i) => i < PARTS_SHOWN || ["reading", "read", "chosen"].includes(k.state));
			what = "parts";
		} else {
			shown = kids.filter((k) => k.state !== "pruned");
			what = "pruned";
		}
		const rest = kids.filter((k) => !shown.includes(k));
		const under = lead + (top ? "" : last ? "   " : "│  ");
		shown.forEach((k, i) => walk(k, under, i === shown.length - 1 && !rest.length, false));
		if (rest.length) {
			const best = Math.max(...rest.map(value));
			out.push({ lead: `${under}└─ `, summary: `… ${rest.length} more ${what}, best ${best.toFixed(2)}` });
		}
	};
	for (const root of children.get(null) ?? []) walk(root, "", true, true);
	return out;
}

function nodeLine(state: State, row: Row, width: number, paint: Paint): string {
	if (!row.node) return paint("dim", row.lead) + paint("muted", row.summary ?? "");
	const n = row.node;
	const opened = state.order.some((id) => state.nodes[id].parent === n.id);
	const right = 1 + BAR + 5 + 2 + (n.kind === "part" ? 11 : 0); // " ", the bar, " 0.00", " ✓", "  text 0.00"
	const labelW = Math.max(10, Math.min(LABEL_MAX - [...row.lead].length, width - [...row.lead].length - 2 - right));
	const color: Color = n.state === "chosen" ? "success" : n.state === "pruned" || n.state === "skipped" ? "muted" : "text";
	let line = paint("dim", row.lead) + glyph(n, opened) + " ";
	const label = fit(shortLabel(state, n), labelW, n.kind !== "part");
	if (n.kind === "root") return line + paint(color, label.trimEnd()) + " " + paint("muted", n.detail ?? "");
	line += paint(color, label) + " ";
	if (n.score == null) line += paint("dim", "·".repeat(BAR)) + paint("muted", "   …");
	else {
		const parent = n.parent ? state.nodes[n.parent] : undefined;
		const cut = n.kind === "file" ? state.fileCut : n.kind === "folder" || n.kind === "group" ? parent?.cut : undefined;
		line += bar(n.score, cut, fillOf(n), paint) + paint(n.state === "pruned" ? "muted" : "text", ` ${n.score.toFixed(2)}`);
	}
	line += ` ${mark(n, state, paint)}`;
	if (n.kind === "part" && n.read != null) line += paint("muted", "  text ") + n.read.toFixed(2);
	return line;
}

function status(state: State, paint: Paint): string {
	const secs = (state.elapsed / 1000).toFixed(1);
	const spent = `${state.asks} asks` + (state.cost > 0 ? ` · $${state.cost.toFixed(4)}` : ""); // 0: the endpoint gave no cost
	if (state.error) return paint("error", `✗ ${state.error}`);
	if (state.finished) {
		const failed = Object.values(state.failed ?? {}).reduce((a, b) => a + b, 0);
		const done = paint("success", `✓ ranked in ${secs}s`) + paint("muted", ` · ${spent}`);
		return state.exit === 1 ? done + paint("warning", ` · incomplete: System 1 failed ${failed} request${failed === 1 ? "" : "s"}`) : done;
	}
	if (!state.phase) {
		const what = state.index ? `indexing ${state.index.done}/${state.index.total} files` : "refreshing the index";
		return paint("accent", spin(state)) + paint("muted", ` ${what}`);
	}
	return paint("accent", spin(state)) + paint("muted", ` ${PHASE_HINTS[state.phase]} · ${spent} · ${secs}s`);
}

function phases(state: State, paint: Paint): string {
	const at = state.phase ? PHASES.indexOf(state.phase) : -1;
	return PHASES.map((p, i) => {
		const name = PHASE_NAMES[p];
		if (state.finished || i < at) return paint("success", `● ${name}`);
		if (i === at) return paint("accent", `${spin(state)} ${name}`);
		return paint("dim", `○ ${name}`);
	}).join(paint("dim", "  ──  "));
}

/** The lines drawn under the call. Running: the status, the phases and the top of the tree. Finished: the status and
 * the ranking; ``expanded`` adds the whole tree. */
export function render(state: State, width: number, paint: Paint, expanded: boolean): string[] {
	const lines = [status(state, paint)];
	if (state.error) return lines;
	const tree = rows(state);
	if (!state.finished) {
		if (!state.phase) return lines;
		lines.push(phases(state, paint));
		const shown = expanded ? tree : tree.slice(0, ROWS_RUNNING);
		lines.push(...shown.map((r) => nodeLine(state, r, width, paint)));
		if (tree.length > shown.length) lines.push(paint("dim", `… ${tree.length - shown.length} more rows`));
		return lines;
	}
	if (expanded) {
		lines.push(phases(state, paint), ...tree.map((r) => nodeLine(state, r, width, paint)));
	}
	// Collapsed: the files the agent was handed, as the survivor rule keeps them (search.py's GAP); expanded: all.
	const best = state.ranking[0]?.score ?? 0;
	const kept = state.ranking.filter((r) => r.score >= best * GAP).slice(0, RANKED_SHOWN);
	const ranked = expanded ? state.ranking : kept;
	ranked.forEach((r, i) => {
		const head = [...`${i + 1}. ${r.score.toFixed(2)} ${r.path}  `].length;
		const where = r.where ? paint("muted", `  ${clip(r.where, Math.max(1, width - head))}`) : "";
		lines.push(`${paint("muted", `${i + 1}.`)} ${paint("success", r.score.toFixed(2))} ${paint("text", r.path)}${where}`);
	});
	if (state.ranking.length > ranked.length) lines.push(paint("dim", `… ${state.ranking.length - ranked.length} more files, scored lower`));
	if (!state.ranking.length) lines.push(paint("muted", "nothing ranked"));
	return lines;
}
