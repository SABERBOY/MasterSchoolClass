# 第四阶段复核指南

每次从包含 `fourth` 的项目根目录运行。建议使用足够短的可写目录。Windows 文件名过长可能导致解压不完整。三个包之间不用合并，独立选用一个。运行前可用发布的 SHA-256 核对整个文件。

| 需要核对的内容 | 包 | 起点 |
|---|---|---|
| 中文图表、配对筛选、案例回放 | Review 或任一完整包 | 浏览器打开 `output/NPC-Phase4.html`，保留旁边四个页面和 `pdf` 目录 |
| 输入、方法、日志、主表、独立重算 | source-and-data 或 Windows | 阅读 [实验索引](README.md)，再运行下列校验 |
| 在本机用相同播放器再次执行 | Windows | 前两项内容加 Unity 独立程序、Go 服务与运行时指纹 |

## 最小复核环境

实测解释器为 64 位 Python 3.10.12。纯指纹和独立原始记录重建只需要标准库。其余离线实验用 [三个固定依赖](../study/requirements-offline.txt)，沿用第二和第三阶段的离线环境。下面先展示 Windows 例子。已有相同环境时，可直接使用相应解释器。

```text
python -X utf8 fourth/integrity4.py
python -m venv .venv-review
.venv-review/Scripts/python.exe -m pip install -r study/requirements-offline.txt
.venv-review/Scripts/python.exe -X utf8 -u fourth/reconstruct4.py --quick --workers 2
```

第一条依次检查前期存档、第四阶段源码、图文与数据。在 Windows 包中还会核对可执行文件及配套资源。环境安装可能访问网络。后续复算、图表、案例和 Windows 回放不需要模型、网络或 Unity 编辑器。训练和生成采集的环境另见下文。新结果只写入 `tmp` 或 `runs` 的新子目录。目标已存在时会停止，避免新旧内容混淆。换新目录保留上一次记录。

## 重算主表

以下命令中的 `python` 均表示上一步的解释器。`--quick` 检查基本接线、历史机制、固定问题和受控分支。全量复核按组运行，相互独立的进程从原始归档读取，禁止拿刚生成的结果覆盖原始数据。耗时和内存随并行数改变，完整重算建议预留较大磁盘空间。工作站资源有限可将 `--workers` 改为 1。

```text
python -X utf8 -u fourth/reconstruct4.py tmp/verify-study --workers 3
```

看 `tmp/verify-study/status.json` 的 `checks`、`failed` 和各命令耗时，再查看同目录逐项文本日志。每个程序另外对新算表与归档表做内容核对。支持选组，例如只做纯状态交叉对照和独立复验，或只算跨图结果。

```text
python -X utf8 -u fourth/reconstruct4.py tmp/verify-factor --groups A1 A11 B7 --workers 2
python -X utf8 -u fourth/reconstruct4.py tmp/verify-context --groups B0 B1 B2 B3 B4 B5 B6 B7 B8 B9 --workers 3
python -X utf8 -u fourth/reconstruct4.py tmp/verify-transfer --groups C0 C1 C2 C3 C4 field C50 C51 C52 C53 C54 C55 C56 C5 C6 --workers 3
```

`independent` 组另从 Unity 的原始状态、分步动作、收件记录和真实请求算终局与检验。`timepoints` 组核算按步耗时、切换响应、恢复和中位数精度。`playback` 组在离线环境核对曾经执行完整重演的凭证，不会启动播放器。C50–C56 各自也包含该片的独立与计时核对。完整命令清单在 [reconstruct4.py](reconstruct4.py)。其中 `--in-progress` 只供未封版时调试，不用于完整性结论。

单独用标准库检查 B1 时，可以运行以下命令。原始对局和正式语句的计费不含头两个服务预热条目。

```text
python -S -X utf8 -u fourth/raw_check4.py B1 tmp/verify-b1-ledger
python -S -X utf8 -u fourth/timepoints.py B1 tmp/verify-b1-timing
python -S -X utf8 -u fourth/medians.py B1 tmp/verify-b1-median
```

## 从一条结论追到两局

复核 `motion` 组会在受控实战中逐单元比较动作和物理历史。全记录里的“同轨迹”指每半秒采样一次的物理历史摘要相同。两次采样之间仍可能有差别。第 136 节中两人机策略在边界采取不同动作，下一采样点已回到相同位置，页面也保留了这个例子。

1. 在网页的配对明细选择地图、方法、PPO 权重、对手和延迟，导出 CSV。统计单位是相同条件下的两局。对局编号只在相同实验、相同方法内唯一。`s17_1030202_1_p16d90_Model_Shield_15` 中的 1 代表回避型对手。索引 0 至 3 依次为进攻、回避、均衡、反制。15 tick 是 1.5 秒。
2. 在 `proof4/阶段/derived/games.csv` 按 `episode` 和 `label` 找到 `block`、`job`，进入 `proof4/阶段/区组/任务`。大表结尾带 `.gz`，程序自动解压读取。区组批宽各异，跨实验直接用行号对齐会有误。每批 `plan.json` 写明设置，`rpc.jsonl` 记录当下可见量、实际请求和回复、五项分值与成本。零问答对照同样留下提议凭证。
3. `original/calls.csv` 区分发出、抵达、接收、首次实际执行、覆盖或终止。`steps.csv` 记录每半秒的实际姿态、动作与接管。`states.csv` 用步表的 `pre`、`post` 连接坐标、生命、防护余量、控制分和轨迹摘要。`games.csv` 是终局。逐步配对只在两侧共享前史时成立。第一次动作不同后，下一次相同编号的请求可能在两个世界中发生。
4. 以下例子实际展示同一开局中仅首次加分与从不加分的差别。它输出独立的 `tmp/example/replay.html`。用两边的来源字段就能回到原始文件。案例只帮助解释，网页筛选的结果不改变任何统计量。

```text
python -X utf8 fourth/inspect4.py tmp/example --left A2.FirstBonus --right A2.StateLikeFusion --scene 1030202 --seed 17 --opponent Evasive --lag 15 --profile p16d90
```

可替换为任意存在的 `阶段.方法`、开局、权重、对手、延迟和地图，要求两侧都有该局。网站预选案例中，C5 固定展示第 0、1、8、16、24 套坐标的四种资源组合。指令行可核对全部 100 个条件。C50 是原坐标，C51–C56 各含依次四个新坐标，`p4d55FieldB` 就是 1 号布局、每点 4 格、受护时承受 55% 伤害。

## Windows 播放器重演

先执行文件核对。下列命令在 Windows 包中运行，每个目录只能使用一次。第一条按各实验的首批和各分支实验的首组样例复演。第二条选择 A1 完整复演。省略 `--stages` 并保留 `--full` 可重新执行所有已登记的常规与分支批次，需要额外时间和存储。不会启动推理服务。

```text
python -X utf8 -u fourth/playback4.py tmp/players --workers 2
python -X utf8 -u fourth/playback4.py tmp/players-a1 --stages A1 --full --workers 3
```

常规回放从压缩的原始回复重做输入表，逐批比对 `games`、`calls`、`states`、`steps` 的归一化摘要。分支回放则读取同一起点的干预规范并比对分支和终局。B8 另有专门的重演。以下命令只用 A1 旧题分值和 B1 未见题的实问分值，重算 B1 的十四组提议，再让播放器逐局执行。

```text
python -X utf8 -u fourth/book_replay.py tmp/players-b8 --live --workers 3
python -X utf8 -u fourth/native4.py replay tmp/players-native --live --workers 2
```

最后一条单独复演 C6 无模拟等待基线和五姿态检查。原有凭证保留在 `proof4/playbacks`、`proof4/B8reuse` 及 `proof4/C6play`。复演没有增加独立样本或重测当时的 GPU 延迟。

## 区分模型记录与重新采集

- 本次使用同一份本机 Qwen2.5-7B-Instruct-AWQ，固定修订 `b25037543e9394b818fdfca67ab2a00ecc7dd641`。选择器用五个候选的 Y 与 N 对数分数差。复算读取实际存档。每一次部署问答均可检查原始问题、回答和计费。B4 有另记的文字干预。B8 重演中由历史回答覆盖的工作量不等于实测部署加速。
- 重新采集还需相匹配的驱动、推理环境、权重、Go 工具和可执行程序。未随包分发模型权重、个人开题文档、凭证或虚拟环境。已有本地权重可用 `python -X utf8 fourth/integrity4.py --model` 核验。参见 [第三阶段环境说明](../third/README.md) 和 [第四阶段实验记录](notes)。
- 采集脚本和核查脚本分离。程序在 `--keep` 下才归档新增实验，拒绝写入已有证据目录。发布复核不使用此参数。实测环境的耗时为本次记录，不能移作其他设备的性能结论。
