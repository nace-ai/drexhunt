// drexhunt in OpenCode 1: a `drexhunt` tool that runs `drexhunt search` and returns its ranking, and its guidelines in
// every system prompt, as pi puts them in its own. OpenCode's build agent hands code discovery to its explore
// subagent, which may use only the tools it names, so the plugin allows it this one too. The search itself is the
// Python command, installed apart (README: "Take your agent hunting"). `tool` is OpenCode's own helper, passed in so
// this file loads, and is tested, without OpenCode.
import { spawn } from "node:child_process";
import { agentEnv, DESCRIPTION, GUIDELINES, missing, QUESTION, SCOPE, searchArgs } from "../shared/tool.ts";

/** Stderr kept for an error message: the last of it. */
const STDERR_CHARS = 4000;

export function server(_input: unknown, tool: any) {
	return {
		tool: {
			drexhunt: tool({
				description: [DESCRIPTION, ...GUIDELINES].join("\n\n"),
				args: {
					question: tool.schema.string().describe(QUESTION),
					scope: tool.schema.string().optional().describe(SCOPE),
				},
				execute: (args: { question: string; scope?: string }, context: { directory: string; abort?: AbortSignal }) =>
					search(args.question, context.directory, args.scope, context.abort),
			}),
		},
		config: async (config: { agent?: Record<string, { permission?: unknown }> }) => {
			const explore = ((config.agent ??= {}).explore ??= {});
			const own = explore.permission;
			if (own === undefined || (typeof own === "object" && own !== null)) explore.permission = { drexhunt: "allow", ...own };
		},
		"experimental.chat.system.transform": async (_input: unknown, output: { system: string[] }) => {
			output.system.push(GUIDELINES.map((line) => `- ${line}`).join("\n"));
		},
	};
}

/** The ranking a search prints. An incomplete search (exit 1) still prints one, which says so; with no ranking, the
 * error is the command's stderr: no key or not a directory (exit 2), or System 1 answered nothing (exit 1). */
export async function search(question: string, root: string, scope?: string, signal?: AbortSignal): Promise<string> {
	const command = process.env.DREXHUNT_BIN || "drexhunt";
	let stdout = "";
	let stderr = "";
	const code = await new Promise<number | null>((resolve, reject) => {
		const child = spawn(command, searchArgs(question, root, scope), {
			cwd: root,
			env: agentEnv("opencode"),
			stdio: ["ignore", "pipe", "pipe"],
		});
		const abort = () => child.kill("SIGTERM");
		signal?.addEventListener("abort", abort, { once: true });
		child.stdout.setEncoding("utf8");
		child.stdout.on("data", (chunk: string) => {
			stdout += chunk;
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
	if (stdout.trim()) return stdout;
	throw new Error(stderr.trim() || `drexhunt exited ${code}`);
}
