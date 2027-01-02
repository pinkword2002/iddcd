# Alpha 237 的外部数据

本包的 [Bikeshare.csv](Bikeshare.csv) 为 ISLP 公开托管的 2011 年华盛顿共享单车逐小时子集。原数据引用为 Hadi Fanaee-T, *Bike Sharing*, UCI Machine Learning Repository, 2013, [DOI 10.24432/C5W894](https://doi.org/10.24432/C5W894)，采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可。计数来自 Capital Bikeshare，天气列已按来源表处理。保留原作者署名与许可链接，项目其他代码声明不改变这份数据的许可。

所附文件逐字节来自此前 Alpha 137 留存的 ISLP 文件，匹配当时 bike137.py 记录的[固定提交](https://github.com/intro-stat-learning/ISLP/blob/46fb7dfaa39a41c007c627cc6a90dba3a88e5b2c/ISLP/data/Bikeshare.csv)。SHA-256 为
`ac6950ae6f11efcc69c29d6bb13e8881c001e27d36434660d59444a1414f712c`，共 567,588 字节。按原表日序和小时还原 8,760 个钟点，其中有 8,645 行实测，115 个钟点无行。保留缺测，既不补未来值也不压缩时钟。相对 UCI 数据，ISLP 已筛取 2011 年并重编码日期、天气与列名。本轮没有改动所附 CSV。衍生任务在内存中按过去 24 小时构造调度，局部工单按原表数值缩放为整数后求和。

全部实验离线运行。需要单独复核文件时，可在项目根目录执行以下命令。若文件遗失，可按[固定原始链接](https://raw.githubusercontent.com/intro-stat-learning/ISLP/46fb7dfaa39a41c007c627cc6a90dba3a88e5b2c/ISLP/data/Bikeshare.csv)恢复后再核对散列。

```bash
sha256sum external237/Bikeshare.csv
python3 -BES -c 'from external237.verify import records; print(len(records()))'
```

Alpha 137/138 曾使用这座城市的单车数量方向。该城市年份在整个项目中已有接触。本次仅保留了相对当前控制器开发的时间切分与新任务定义，不能视为外部团队提供的盲测集。没有个体骑行轨迹、受试者状态或任何人类心理测量。
