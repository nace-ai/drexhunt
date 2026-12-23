// The OpenCode plugin: `"plugins": ["@nace-ai/drexhunt"]` in OpenCode 2's opencode.json, `"plugin"` in OpenCode 1's.
// OpenCode 1 calls `server` (server.ts) and OpenCode 2 `setup` (v2.ts). OpenCode 2 has no `@opencode-ai/plugin`, so
// `server` loads it only when OpenCode 1 calls it.
import { server } from "./server.ts";
import { setup } from "./v2.ts";

export default {
	id: "drexhunt",
	server: async (input: unknown) => server(input, (await import("@opencode-ai/plugin")).tool),
	setup,
};
