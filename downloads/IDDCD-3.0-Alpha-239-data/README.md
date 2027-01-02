# Alpha 239 · 完整模拟轨迹

[研究入口](../../IDDCD-3.0-alpha239/README.md) · [分卷校验](SHA256SUMS.parts) · [原始 ZIP 校验](IDDCD-3.0-Alpha-239-data.zip.sha256) · [离线还原脚本](../../IDDCD-3.0-alpha239/join239.py)

仅做快速复核时可直接使用[研究包](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha239/downloads/IDDCD-3.0-Alpha-239-research.zip?download=1)。本目录提供逐步回放和审查所需的六组模拟记录。请按顺序合并全部 16 卷，再解压得到的 ZIP。原包共 251,826,009 字节。

## 只取本轮源码和数据

在 Linux、Git 2.39 或更新版本、CPython 3.12 环境中执行。已检出数据分支的用户可从下一节开始。

~~~bash
git clone --depth 1 --single-branch --branch research/iddcd-3.0-alpha239-data --filter=blob:none --no-checkout https://github.com/pinkword2002/iddcd.git iddcd239
cd iddcd239
git sparse-checkout set --no-cone '/IDDCD-3.0-alpha239/' '/downloads/IDDCD-3.0-Alpha-239-data/'
git checkout
~~~

## 还原与复核

在仓库根目录执行。脚本检查每一卷的字节数、SHA-256、整包 SHA-256 和 ZIP 内容校验码，保留已有的同名文件。手动下载时可以指定 `--parts 分卷目录 --out 输出文件.zip`。

~~~bash
python3 -BES IDDCD-3.0-alpha239/join239.py
python3 -BES -m zipfile -e downloads/IDDCD-3.0-Alpha-239-data.zip restored
(cd restored/IDDCD-3.0-Alpha-239-data && sha256sum -c SHA256SUMS)
~~~

接着将六份模拟记录放到研究目录内。建议使用全新检出的目录，保留原有清单。

~~~bash
data=restored/IDDCD-3.0-Alpha-239-data
src=IDDCD-3.0-alpha239/src
cp -n "$data"/*.jsonl.gz "$src/"
cp -n "$data"/external237/actions.gz "$src"/external237/
cp -n "$data"/audit239/panel.jsonl.gz "$src"/audit239/
cd "$src"
sha256sum --quiet -c SHA256SUMS239
python3 -BES verify239.py --quick
~~~

完整复核、独立压力审查与冷启动复算请参见[复现入口](../../IDDCD-3.0-alpha239/src/README239.md)。[四个交付文件清单](../IDDCD-3.0-Alpha-239-SHA256SUMS.txt)包含合并后的 ZIP。
