# Mem0 OSS scoring

Source: [mem0ai/mem0 at 01e71093f862b7a76d83384433f7be3a955da06e](https://github.com/mem0ai/mem0/tree/01e71093f862b7a76d83384433f7be3a955da06e).
The upstream `pyproject.toml` identifies the Python package as `mem0ai` 2.2.1.
Files copied verbatim, with original Git blob IDs:

| File here | Upstream | Blob |
| --- | --- | --- |
| scoring.py | [mem0/utils/scoring.py](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/utils/scoring.py) | `e85a9cb8e8b263dbab898faa07578044c0a07386` |
| LICENSE | [LICENSE](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/LICENSE) | `d20d5102c3cf97ecbee54afd65893de4a11d26fe` |

Copyright [2023] [Taranjeet Singh]. Apache License 2.0. No separate NOTICE at that revision.
Only the ranking module is vendored. IDDCD supplies symbolic tokens, their term statistics,
and source filtering. Passing pre-tokenized input via `lemmatized=` avoids the optional
English NLP pipeline. The full SDK adapter is separate and optional.
