// drexhunt in OpenCode: a `drexhunt` tool that runs `drexhunt search` and returns its ranking. The search itself is
// the Python command, installed apart (README: "Take your agent hunting"). `tool` is OpenCode's own helper, passed in
// so this file loads, and is tested, without OpenCode.
import { spawn } from "node:child_process";
import { DESCRIPTION, GUIDELINES, missing, QUESTION, SCOPE, searchArgs } from "../shared/tool.ts";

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
	};
}

/** The ranking a search prints. An incomplete search (exit 1) still prints one, which says so; with no ranking, the
 * error is the command's stderr: no key or not a directory (exit 2), or System 1 answered nothing (exit 1). */
export async function search(question: string, root: string, scope?: string, signal?: AbortSignal): Promise<string> {
	const command = process.env.DREXHUNT_BIN || "drexhunt";
	let stdout = "";
	let stderr = "";
	const code = await new Promise<number | null>((resolve, reject) => {
		const child = spawn(command, searchArgs(question, root, scope), { cwd: root, stdio: ["ignore", "pipe", "pipe"] });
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
