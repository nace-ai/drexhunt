// drexhunt in OpenCode 2: the tool, the explore subagent's permission and the guidelines that server.ts gives
// OpenCode 1, through OpenCode 2's plugin API. OpenCode 2 passes a tool no directory, so a search runs in the
// plugin's own location, the directory OpenCode was started in.
import { DESCRIPTION, GUIDELINES, QUESTION, SCOPE } from "../shared/tool.ts";
import { search } from "./server.ts";

export async function setup(ctx: any) {
	await ctx.tool.transform((tools: any) =>
		tools.add({
			name: "drexhunt",
			// Beside grep and read on the model's own tool list, not only inside Code Mode's `execute`.
			options: { codemode: false },
			description: [DESCRIPTION, ...GUIDELINES].join("\n\n"),
			input: {
				type: "object",
				properties: { question: { type: "string", description: QUESTION }, scope: { type: "string", description: SCOPE } },
				required: ["question"],
			},
			execute: async (input: { question: string; scope?: string }, call: { signal?: AbortSignal }) => ({
				content: await search(input.question, ctx.location.directory, input.scope, call.signal),
			}),
		}),
	);
	// The explore subagent is denied every tool it does not name. The last rule that matches wins, so a rule of the
	// user's that names drexhunt is left to decide.
	await ctx.agent.transform((agents: any) =>
		agents.update("explore", (agent: { permissions: { action: string; resource: string; effect: string }[] }) => {
			if (!agent.permissions.some((rule) => rule.action === "drexhunt"))
				agent.permissions.push({ action: "drexhunt", resource: "*", effect: "allow" });
		}),
	);
	await ctx.session.hook("context", (request: { system: { type: string; text: string }[] }) => {
		request.system.push({ type: "text", text: GUIDELINES.map((line) => `- ${line}`).join("\n") });
	});
}
