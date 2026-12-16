// The OpenCode plugin: `"plugin": ["@nace-ai/drexhunt"]` in opencode.json. See server.ts.
import { tool } from "@opencode-ai/plugin";
import { server } from "./server.ts";

export default { id: "drexhunt", server: async (input: unknown) => server(input, tool) };
