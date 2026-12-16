// The `drexhunt` tool as the agent sees it, the same in pi and OpenCode. No imports, so either host loads it.

export const INSTALL = 'uv tool install "drexhunt[mcp]"';

export const DESCRIPTION =
	"Find where in the repository a question's subject is defined, done, or would be changed, asked in words: " +
	"System 1 walks the repository as a tree of cards and returns a few ranked places, each with the read call " +
	"that opens it. The question's words need not appear in the code. Not for an exact symbol, string or " +
	"filename: use grep for those.";

export const SNIPPET = "Find where in the repository something is defined, done, or would be changed, asked in words";

export const GUIDELINES = [
	"Use drexhunt to start code discovery (where something happens, or where a change would go) before grep, broad file reads or git history; use grep instead of drexhunt for an exact symbol, string or filename.",
	"After drexhunt returns, read its places with the read calls it gives before searching again; do not rerun drexhunt with a reworded question the places already answer.",
	"When a drexhunt result ends with 'Incomplete:', treat what it did not judge as unknown, check with grep or read where it matters, and say so when you report it.",
];

export const QUESTION = "What to find, as a question in words: 'Where are failed tool calls retried?'";

export const SCOPE =
	"Only under this folder or file, relative to the working directory (a repository below it is searched on its own).";

/** The command line of a search: `--root` is the session's directory, and a scope loses an `@` an agent puts first. */
export function searchArgs(question: string, root: string, scope?: string): string[] {
	const args = ["search", question, "--root", root];
	const where = scope?.replace(/^@/, "").trim();
	if (where) args.push("--scope", where);
	return args;
}

/** The command's environment: the host's, naming the agent for drexhunt's `X-Nace-Agent` when the host itself
 * sets no `AI_AGENT` (pi sets it only for its bash tool). */
export function agentEnv(agent: string): NodeJS.ProcessEnv {
	return { ...process.env, AI_AGENT: process.env.AI_AGENT || agent };
}

export function missing(): Error {
	return new Error(`drexhunt is not installed: install it with ${INSTALL}, or set DREXHUNT_BIN`);
}
