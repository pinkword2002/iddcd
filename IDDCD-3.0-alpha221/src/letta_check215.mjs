// Local, opt-in bridge to Letta Code's actual MemFS modules. No inference.
import { execBounded } from "./vendor/letta215/bounded-process.ts";
import { readFileSync } from "node:fs";
import { deepStrictEqual, equal } from "node:assert/strict";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { compileLocalSystemPrompt } from "./vendor/letta215/system-prompt-compilation.ts";

const [memoryDir, validator] = process.argv.slice(2);
const local = validator === "source";
if (!local && validator !== "npm") throw Error("choose source or npm");
const install = createRequire(new URL("./.runtime/package.json", import.meta.url));
const pkg = module => pathToFileURL(install.resolve("@letta-ai/letta-code/" + module));
let system = "{CORE_MEMORY}";
let version;
if (!local) {
  const url = pkg("agent-presets");
  const manifest = JSON.parse(readFileSync(new URL("../package.json", url), "utf8"));
  equal(manifest.name, "@letta-ai/letta-code");
  equal(manifest.version, "0.34.128");
  version = manifest.version;
  const {buildSystemPrompt} = await import(url);
  system = buildSystemPrompt("default", "root-memfs");
}
const { DEFAULT_MEMORY_CONSTRAINTS_CONFIG, validateMemoryTreeConstraints,
        validateMemoryFileFrontmatter } = await import(local
  ? "./vendor/letta215/memory-constraints.ts"
  : pkg("memory-constraints"));
const expected = JSON.parse(readFileSync(0, "utf8"));
const git = async (...args) => (await execBounded("git", ["--git-dir=.git", ...args], {
  cwd: memoryDir, timeoutMs: 5000, maxBuffer: 131072,
})).stdout;
const revision = (await git("rev-parse", "--verify", "HEAD")).trim();
equal(revision, expected.revision);
const names = ["MEMORY.md", "episodes/MEMORY.md", "episodes/receipts.md",
               "focus.md", "persona.md"];
const files = (await git("ls-tree", "-rz", revision)).split("\0").filter(Boolean)
  .map(line => ({path: line.split("\t")[1], mode: line.split(" ")[0]}));
deepStrictEqual(files.map(x => x.path).sort(), names);
const raw = new Map();
for (const name of names) raw.set(name, Buffer.from(await git("show", revision + ":" + name)));
const reader = {listFiles: async () => files, readFile: async path => raw.get(path)};
const errors = await validateMemoryTreeConstraints(reader, {
  config: DEFAULT_MEMORY_CONSTRAINTS_CONFIG,
  layout: "root-marker", requireRootMarker: true,
});
for (const [path, bytes] of raw) {
  errors.push(...validateMemoryFileFrontmatter({
    path, content: bytes.toString(), format: "memfs-v2", previousContent: null,
  }));
}
if (errors.length) throw Error(errors.join("\n"));
const compiled = await compileLocalSystemPrompt({
  agent: {id: expected.agent, system},
  conversationId: "local", memoryDir, includeMemfs: true,
});
equal(compiled.memfsRevision, revision);
const core = compiled.coreMemory;
equal(compiled.content.includes(core), true);
const [context, identity] = core.split("\n").filter(line => line.startsWith("{")).map(s=>JSON.parse(s));
deepStrictEqual(context, {seq: expected.seq, gaps: expected.gaps, focus: expected.focus});
deepStrictEqual(identity, {agent: expected.agent, epoch: expected.epoch});
equal(core.includes('<directory path="episodes/" index="episodes/MEMORY.md" />'), true);
equal(core.includes('"refs"'), false);
console.log(JSON.stringify({revision, validator, npm_version: version, files: files.length,
                            prompt_chars: [...compiled.content].length, core_chars: [...core].length,
                            deferred_index: true, focus: context.focus}));
