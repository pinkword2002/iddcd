# Letta Code 0.34.128 — local MemFS subset

Upstream [letta-ai/letta-code at d9219f0e84e1dc3473c92d8b74fcca8df069d5ae](https://github.com/letta-ai/letta-code/tree/d9219f0e84e1dc3473c92d8b74fcca8df069d5ae). Apache-2.0. See LICENSE. No repository-root NOTICE was present.

The native Node entry point uses upstream local prompt compilation, path selection, frontmatter parsing, bounded Git reads and validation. It does not include an agent, server, CLI, model weights, cloud account or networking. Files are flattened for loading as standalone Node 24 TypeScript modules. The two modified files are marked inline. The table identifies original (unmodified) Git blobs for source comparison.

| Upstream file | Git blob | Local changes |
|---|---|---|
| [src/agent/memory-format.ts](https://github.com/letta-ai/letta-code/blob/d9219f0e84e1dc3473c92d8b74fcca8df069d5ae/src/agent/memory-format.ts) | `62e53080848e1a98ba3722d852d7a21fde1e8594` | None |
| [src/backend/local/system-prompt-compilation.ts](https://github.com/letta-ai/letta-code/blob/d9219f0e84e1dc3473c92d8b74fcca8df069d5ae/src/backend/local/system-prompt-compilation.ts) | `3ac533816ee3898efc0cf8b5adbaaf95c88d8db9` | Relative .ts imports, agent type narrowed, explicit local memoryDir required instead of implicit user directory. |
| [src/utils/bounded-process.ts](https://github.com/letta-ai/letta-code/blob/d9219f0e84e1dc3473c92d8b74fcca8df069d5ae/src/utils/bounded-process.ts) | `62340beb828387177506f5c46a835af7f110da73` | None |
| [src/utils/frontmatter.ts](https://github.com/letta-ai/letta-code/blob/d9219f0e84e1dc3473c92d8b74fcca8df069d5ae/src/utils/frontmatter.ts) | `48b2fb747444ab039e0a54c6610e5fc2c508eb6b` | None |
| [src/memory-constraints.ts](https://github.com/letta-ai/letta-code/blob/d9219f0e84e1dc3473c92d8b74fcca8df069d5ae/src/memory-constraints.ts) | `61c971e6f0aa85d47bcd753b81accab90a714ec2` | Explicit .ts extension for Node ESM. |
| [src/memory-frontmatter.ts](https://github.com/letta-ai/letta-code/blob/d9219f0e84e1dc3473c92d8b74fcca8df069d5ae/src/memory-frontmatter.ts) | `4f5e2da250a82f8a4a11af2480ec49ef4b8e902c` | None |
| [LICENSE](https://github.com/letta-ai/letta-code/blob/d9219f0e84e1dc3473c92d8b74fcca8df069d5ae/LICENSE) | `e72f5de5dd5610ee3fee7feb791ebff246cc931e` | None |
