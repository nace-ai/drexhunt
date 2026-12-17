// drexhunt in pi: a `drexhunt` tool that runs `drexhunt search --jsonl` and draws the walk under the call as it
// goes (view.ts). The search itself is the Python command, installed apart (README: "Take your agent hunting").
import { spawn } from "node:child_process";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { truncateToWidth } from "@earendil-works/pi-tui";
import { Type } from "typebox";
import { agentEnv, DESCRIPTION, GUIDELINES, missing, QUESTION, SCOPE, SNIPPET, searchArgs } from "../shared/tool.ts";
import { clip, type Color, emptyState, merge, render, type State } from "./view.ts";

/** Stderr kept for an error message: the last of it. */
const STDERR_CHARS = 4000;

export default function (pi: ExtensionAPI) {
	pi.registerTool({
		name: "drexhunt",
		label: "drexhunt",
		description: DESCRIPTION,
		promptSnippet: SNIPPET,
		promptGuidelines: GUIDELINES,
		parameters: Type.Object({
			question: Type.String({ description: QUESTION }),
			scope: Type.Optional(Type.String({ description: SCOPE })),
		}),

		async execute(_toolCallId, params, signal, onUpdate, ctx) {
			const command = process.env.DREXHUNT_BIN || "drexhunt";
			const args = [...searchArgs(params.question, ctx.cwd, params.scope), "--jsonl"];
			const state: State = emptyState();
			let text: string | undefined;
			let stderr = "";

			const code = await new Promise<number | null>((resolve, reject) => {
				const child = spawn(command, args, { cwd: ctx.cwd, env: agentEnv("pi"), stdio: ["ignore", "pipe", "pipe"] });
				const abort = () => child.kill("SIGTERM");
				signal?.addEventListener("abort", abort, { once: true });
				let buffered = "";
				child.stdout.setEncoding("utf8");
				child.stdout.on("data", (chunk: string) => {
					buffered += chunk;
					let newline = buffered.indexOf("\n");
					while (newline >= 0) {
						const line = buffered.slice(0, newline);
						buffered = buffered.slice(newline + 1);
						newline = buffered.indexOf("\n");
						let event: any;
						try {
							event = JSON.parse(line);
						} catch {
							continue; // not ours: a stray print
						}
						merge(state, event);
						if (event.type === "result") text = event.text;
						onUpdate?.({ content: [{ type: "text", text: "searching…" }], details: state });
					}
				});
				child.stderr.setEncoding("utf8");
				child.stderr.on("data", (chunk: string) => {
					stderr = (stderr + chunk).slice(-STDERR_CHARS);
				});
				child.on("error", (error: NodeJS.ErrnoException) => {
					signal?.removeEventListener("abort", abort);
					reject(error.code === "ENOENT" ? missing() : error);
				});
				child.on("close", (exit) => {
					signal?.removeEventListener("abort", abort);
					resolve(exit);
				});
			});

			if (signal?.aborted) throw new Error("drexhunt: cancelled");
			if (text === undefined) {
				// No result: a usage problem (exit 2: no key, not a directory) or System 1 answered nothing (exit 1).
				throw new Error(state.error || stderr.trim() || `drexhunt exited ${code}`);
			}
			return { content: [{ type: "text", text }], details: state };
		},

		renderCall(args, theme) {
			const scope = args.scope ? `  in ${args.scope}` : "";
			return {
				render(width: number) {
					const question = clip(args.question ?? "", Math.max(1, width - "drexhunt ".length - [...scope].length));
					const title = theme.fg("toolTitle", theme.bold("drexhunt ")) + theme.fg("text", question);
					return [truncateToWidth(title + (scope && theme.fg("muted", scope)), width)];
				},
				invalidate() {},
			};
		},

		renderResult(result, { expanded, isPartial }, theme, context) {
			const state = result.details as State | undefined;
			if (!state?.order) {
				const first = result.content.find((c) => c.type === "text");
				return line(theme.fg(context.isError ? "error" : "muted", first?.type === "text" ? first.text : ""));
			}
			const paint = (color: Color, text: string) => theme.fg(color, text);
			return {
				render(width: number) {
					const lines = render(state, width, paint, expanded);
					if (!isPartial && !expanded) lines.push(theme.fg("dim", context.keyHint("app.tools.expand", "the walk")));
					return lines.map((l) => truncateToWidth(l, width));
				},
				invalidate() {},
			};
		},
	});
}

function line(text: string) {
	return { render: (width: number) => [truncateToWidth(text, width)], invalidate() {} };
}
