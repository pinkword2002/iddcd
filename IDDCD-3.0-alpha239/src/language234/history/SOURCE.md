# 历史消息完整性接口

本目录的两张原始回答表来自同一项目保存的 IDDCD 3.0 Alpha 178 目录，分别为 captures/new-0.5b.jsonl 和 captures/new-1.5b.jsonl。当前脚本检查原 SHA256SUMS 所列文件散列、运行配置、模型标识、任务与提示词摘要。保留原 540 项各层记录，本轮只处理其中前意识的 108 道本人接收情况判读题。执行过一次从上版题库匹配的全表核查。命令为

```bash
python3 -BES language234/history.py --source ../IDDCD-3.0-Alpha-178
python3 -BES language234/history.py
```

只有第一条需要原项目。第二条直接用本包的原记录和已提取题目，再次重建 108 个提示键，核对两模型全部前意识输出。

|名称|上版记录的官方来源与量化文件|
|---|---|
|Qwen2.5 0.5B Instruct|[9217f5d](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) · qwen2.5-0.5b-instruct-q4_k_m.gguf|
|Qwen2.5 1.5B Instruct|[91cad51](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9) · qwen2.5-1.5b-instruct-q4_k_m.gguf|

本研究使用已有推断，未下载模型或重新执行这些权重。输入是听清口令、看清图案、抄全通知三种本人陈述。这与当前站点是否继续供应登记服务的 120 题不同，不能跨题库按正确率排列模型强弱。下游实验只将其用于判断回复者是否收到原问题。回放词元数表示重发相同模型请求的工作量，实际运行采用查表，不能解释为新推断的耗时或价格。
