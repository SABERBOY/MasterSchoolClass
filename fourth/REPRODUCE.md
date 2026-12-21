# 第四阶段复核手册

[研究入口](README.md) · [逐次实验日志](notes/) · [第四阶段数据](../proof4/) · [完整复算程序](reconstruct4.py) · [播放器核对](playback4.py)

## 1　先决定准备复核哪一层

|资料包|可以自行核对|需要的条件|
|---|---|---|
|Review|阅读报告、筛选配对、观察按时间变化的世界与姿态、导出局部汇总|普通浏览器，完整解压并保留相对目录|
|source-and-data|以上全部，外加原始记录、回执、参数、脚本、统计重建与本地 HTML 源码|文件校验只用 Python 标准库，重新统计用下列三个固定依赖|
|Windows|以上全部，外加从原回复启动独立 Unity 播放器，逐步重走原局和干预分支|Windows x64、写入空间和下述 Python 环境|

三个压缩包任选一个。Windows 包已经包含源数据包内容。阅读入口均为 `output/NPC-Phase4.html`，不要只复制单个页面。代码包中还有 `phase4/index.html`。五个页面和 PDF 可直接离线打开。浏览器中的逐局回放基于已抽取的真实状态帧和指令事件，逐步验证请用下方独立播放器。

以下命令从有 `fourth`、`proof4` 的包根目录执行。以短路径解压整个目录，在可写副本里操作。给计算任务使用新的 `tmp` 或 `runs` 子目录。已经存在的同名输出会被保护。一个目录只能属于一次运行。命令示例可把末尾编号改成没用过的编号。测量资料和计算文件分放，复核不使用发布选项 `--keep` 或 `--seal`。

## 2　先核对文件，再查最重要的分母

在解压之前可以用任意 SHA-256 文件工具将所选包与 `output/NPC-Phase4-SHA256.txt` 同名记录比对。解压之后用标准库运行

```text
python -X utf8 fourth/integrity4.py
```

程序先检查前三阶段，随后核对第四阶段代码、逐次笔记、历史配置、通信、结果、交互页面和报告。在 Windows 分发包另核全部随包播放器文件。文本指纹按原程序规范化换行，发行文件清单按原始字节。`--model` 会寻找另备的本机权重，仅在重跑推理时需要。

先打开 [总账](../proof4/census/accounting.csv) 和 [汇总](../proof4/census/summary.json)。同一结果会出现在原始轨迹、汇总、联合分析和独立重算里，沿用同一组原跑局号。回放、预热、训练采样、单次机会分支、离线重评分、程序一致性测试和日志异常均另外记录。特别注意下列容易重复的地方。

- A5 合并 A1、A5a、A5b，A8 重用它们。A11 重新配对已有的 S+、S0。各自报告的比较条数不能加成新对局数。
- B1、B3、B8 共享开局。定向组未进入指定情境的局仍算入主要分母。B2 的第一份机会只来自该局的共同前史。B4 改问题文本，没有增加 Unity 终局。查表复用比较也不增加独立样本。
- C3 只把三种留出空间布局等权。前突的两档减伤先在内部平均。C5 单列原坐标和 24 个新布局。C6 原生对照不人为复制延迟，角色姿态核验另外记录可测起点。
- C6x 在同一批起点重新执行原条件，再改变防护供给。其中复现原条件的 129,024 条只作对照。C7 与 C3 共用开局。C8 与 C9 共用机会、答复和分支，不能累计作两份实证。
- C10 采用旧地图、新开局。C11 有一组原坐标和另外 24 套几何。它与 C5 的坐标、开局、承伤和初始容量均按各自方案生成。两批均只复验本地策略。

若要核对不同处理是否共用或错误复用开局，运行 `python -S -X utf8 fourth/openings4.py tmp/starts01`。本项只用标准库，检查[编号与初态](../proof4/openings/seeds.csv)和[逐组覆盖](../proof4/openings/panels.csv)。各组先从原始数据独立提取十名角色初始坐标和生命的指纹，随后按场景编号重算 30 个单精度值，逐局匹配。A3a 专门复用旧训练样本，A5、A7、B、C3 和 C5 内部按设计配对。可用开局数按所属批次说明，重用不能叠加。此检查不要求同一开局在不同资源条件下的防护格数相同。

## 3　最小环境重建统计

采集工作站上另建了 Python 3.10.12 x64 环境。第三阶段沿用的[固定依赖文件](../study/requirements-offline.txt)也适用于本次离线验证。版本为 NumPy 1.23.5、grpcio 1.48.2、six 1.17.0。安装依赖时可能要联网，后续离线复核不下载模型、不连接推理服务、不需要 Unity 编辑器。已备好解释器时可直接用它代替以下路径。

```text
python -m venv .venv-review
.venv-review/Scripts/python.exe -m pip install -r study/requirements-offline.txt
.venv-review/Scripts/python.exe -X utf8 -u fourth/reconstruct4.py tmp/quick01 --quick --workers 2
```

快速模式包含源程序与协议检查、旧图差值、固定机会和时机拆分。全量运行可以指定 1 至 6 个工作进程。机器资源有限时用 1 个，任务之间用独立输出目录。下列命令彼此独立。

```text
.venv-review/Scripts/python.exe -X utf8 -u fourth/reconstruct4.py tmp/whole01 --workers 4
.venv-review/Scripts/python.exe -X utf8 -u fourth/reconstruct4.py tmp/why01 --groups A1 A5 A6 A7 A8 A10 A11 --workers 2
.venv-review/Scripts/python.exe -X utf8 -u fourth/reconstruct4.py tmp/when01 --groups B0 B1 B2 B3 B4 B5 B6 B7 B8 B9 --workers 2
.venv-review/Scripts/python.exe -X utf8 -u fourth/reconstruct4.py tmp/where01 --groups C0 C1 C1x C2 C3 C4 C5 C6 C6x C7 C8 C9 field --workers 2
.venv-review/Scripts/python.exe -X utf8 -u fourth/reconstruct4.py tmp/where02 --groups route C10 C110 C111 C112 C113 C114 C115 C116 transfer --workers 2
```

`C5` 重建联合分析并独立重算。若要从七个分片的原始记录分别重建，请用全量模式或追加 `C50 C51 C52 C53 C54 C55 C56`。最后一条命令中的 `route` 核对新地图和决策器，`transfer` 合并完整归档并按第 165 节判定。组内各项均从存档输入独立复算，互不依赖本次运行临时目录的结果。全量模式还覆盖 `motion`、`independent`、`timepoints`、`rpc`、`focus`、`publication` 和 `playback`。默认先核对文件，再执行程序。`--in-progress` 只供尚未封包的内部开发使用。每项输出位于任务自有目录，旁边的同名 txt 为日志。查看 `status.json` 中的任务列表、实际时长和 failed。程序返回非零时，应先查失败项的日志。不要把已部分写出的汇总当作通过。

### 只抽查一个问题

以下命令中的 `python` 指上面准备的精简解释器。例子均从归档输入重算，不写回归档。

```text
python -X utf8 -u fourth/a_run.py first tmp/a1sample01
python -X utf8 -u fourth/a_report.py tmp/a1stats01
python -X utf8 -u fourth/b_report.py tmp/b1stats01
python -X utf8 -u fourth/c_joint.py tmp/c3stats01
python -X utf8 -u fourth/field_report.py tmp/fields01
python -X utf8 -u fourth/native_join.py tmp/native01
python -X utf8 -u fourth/route_report.py C10 tmp/route01
python -X utf8 -u fourth/route_report.py C11 tmp/route02
python -X utf8 -u fourth/route_report.py joint tmp/route03
python -X utf8 -u fourth/focus_check.py tmp/focus01 --workers 3
python -X utf8 -u fourth/trigger_check.py tmp/triggers01 --workers 3
python -X utf8 -u fourth/timepoints.py B1 tmp/b1time01
python -X utf8 -u fourth/medians.py B1 tmp/b1median01
python -X utf8 -u fourth/motion4.py A1 tmp/a1actions01
python -X utf8 -u fourth/physical.py A1 tmp/a1fire01
python -X utf8 -u fourth/playback4.py tmp/allreceipts01 --review --workers 3
```

独立的标准库复查可以用 `-S` 不加载已安装包。与主分析累计数字相互对照时，先确认两边取的是同一个分母。

```text
python -X utf8 -S fourth/raw_check4.py A1 tmp/countA101
python -X utf8 -S fourth/raw_check4.py B1 tmp/countB101
python -X utf8 -S fourth/raw_check4.py C3 tmp/countC301
python -X utf8 -S fourth/visible_check.py tmp/recheckC701
python -X utf8 -S fourth/text_check4.py B4 tmp/verifyB401
python -X utf8 -S fourth/text_check4.py C8 tmp/verifyC801
python -X utf8 -S fourth/common_check.py tmp/verifyC901
python -X utf8 -S fourth/fold_check.py tmp/verifyFolds01
python -X utf8 -S fourth/consistency4.py tmp/checkRepeatedInputs01
python -X utf8 -S fourth/field_check.py tmp/countField01
python -X utf8 -S fourth/charge_check.py tmp/charge01
python -X utf8 -S fourth/route_verify.py C10 tmp/routeCheck01
python -X utf8 -S fourth/route_verify.py C11 tmp/routeCheck02
python -X utf8 -S fourth/countercheck.py A11 tmp/countA1101
```

## 4　看懂一局比赛的证据

1. 从 [A1 批次安排](../proof4/A1/schedule.json) 选一项。`b02-s43-1030000/Fusion` 是权重 43、从开局 1030000 开始的一批 F0。打开对应 `plan.json`，核对规则、固定延迟、服务与模型标识。
2. 解压读取 `rpc.jsonl.gz`，逐行有请求和答复。先去掉 episode 为 hardware 的两次预热。以 episode、request_id、snapshot_tick 定位一条提议。实问应能看到五项输入和分值，本地组无模型生成。字段为字符串时按列定义转为数值。`*.csv.gz` 均可直接用 gzip 文本流和 CSV 阅读器。
3. 到 `original` 下的 calls、steps、states、games 分别查收件、动作、世界状态与终局。同一个 episode 会在多种方案中出现，配对用批次内的 label 加 episode。先核对配置、初始坐标和条件。获准、首次派发和成员实际参与要分开。例局 `s43_1030000_3_p16d90_Model_Shield_5` 的第 6 份提议在 tick 115 发出，120 获准，130 首用。
4. 将每个条件下的胜负互换分为转胜和失胜。胜率差等于两者之差除以全部配对数。平局记非胜。检验按开局整簇，不能拿每一个 tick 或每一个同源分支当独立观测。汇总浏览器的交互筛选只作诊断。
5. `replay/identical.json` 是采集时原回复复跑的核对摘要。`proof4/playbacks` 是发布到数据目录后再次用压缩档重演的记录。`proof4/motion` 还核对了底层动作，防止不同动作偶然得到相同状态。`proof4/physics` 独立还原命中、保护和扣血。发生数字边界偏差时先读第 117、126、136 节。

### 从网页筛选回到两条真实路径

在配对浏览器选地图、方法、PPO 权重、对手、延迟。到对应阶段的 `derived/games.csv`（可能带 .gz）按 episode 与 label 取 block 和 job，回到原始批次。对手索引 0 至 3 依次为进攻、回避、均衡、反制。用 steps 中的 pre、post 连接前后世界。物理历史摘要按半秒采样，两次采样之间仍可能有不同动作。两边世界一旦分开，后面的同号提议不再保证面对同样的状态。

```text
python -X utf8 fourth/inspect4.py tmp/example --left A2.FirstBonus --right A2.StateLikeFusion --scene 1030202 --seed 17 --opponent Evasive --lag 15 --profile p16d90
```

打开 `tmp/example/replay.html`。本例同一开局、回避型对手，延迟 1.5 秒。提议差触达微动作的首个时点为 tick 35，历史在 tick 40 分开，左边赢、右边输。该例只说明过程，不能由这一对推断平均收益。可替换为任意实测的 `阶段.方法` 组合，只要两边都有这局。C5 页面预选第 0、1、8、16、24 套坐标，每套 4 种资源组合。程序可查全部 100 个条件。C50 是原坐标，C51 至 C56 每片按顺序存 4 个新布局。以 `p4d55FieldB` 为例，1 号布局的每个点 4 格，受护时承受 55% 伤害。

### 追踪资源分流

下面是一对强防护样例。选 C11 新几何的第 1 号布局，最近点开局容量 2，承伤 65%。`State` 是 S+，`StateLikeFusion` 是 S0。注意标签大小写。

```text
python -X utf8 fourth/inspect4.py tmp/split01 --left C111.Route --right C111.State --scene 1043300 --seed 17 --opponent Aggressive --lag 5 --profile p2d65RangeB
```

在 `tmp/split01/replay.html` 点击首个动作差异，实际动作在第 25 tick 分开，状态在第 30 tick 分开，两边都胜。把配置换成 `p2d85RangeB`，同时改用新目录，弱防护下两边都用 S+，这对的动作和摘要应一致。C110 是旧几何。C111 至 C116 与 C51 至 C56 的编号办法相同，每片包含四套新坐标。C11 的 `RangeA` 至 `RangeY` 可交叉 `p2`、`p10` 和 `d85`、`d65`。查看器只显示采样边界，资源数字按相应提议**发出时**取值。对照 [触发阈值](notes/174-C52提议时刻复核.md) 和 [最近目标](notes/172-C51最近目标的舍入差异.md) 时使用原始记录。

## 5　Windows 播放器重新执行

在 Windows 包内运行下列示例。默认覆盖每一个指定实验的第一批完整比赛。带干预的部分默认取首份权重的小样本。播放器从保存的原回复恢复标签序列，或从干预起点的公共前史恢复分支。只执行这一步不产生新的语言模型回答。运行时可能同时使用多个无图形播放器。

```text
python -X utf8 -u fourth/playback4.py tmp/player01 --workers 3
python -X utf8 -u fourth/playback4.py tmp/case01 --stages A1 B2 C1 C3real --workers 2
python -X utf8 -u fourth/playback4.py tmp/complete01 --full --workers 3
python -X utf8 -u fourth/book_replay.py tmp/tableplayer01 --live --workers 3
python -X utf8 -u fourth/native4.py replay tmp/nativeplayer01 --live --first
python -X utf8 -u fourth/native4.py replay tmp/nativeplayer02 --live --workers 3
python -X utf8 -u fourth/charge4.py replay tmp/chargeplayer01 --live --first
python -X utf8 -u fourth/charge4.py replay tmp/chargeplayer02 --live --workers 3
```

`--review` 仅读取已保留的结果核对证据，`--full` 会启动所有标准实验的独立播放器。C6 的独立原生组与姿态换入另用 `native4.py`，C6x 的补给和暂停消耗干预用 `charge4.py`。全量模式耗时和磁盘需求显著高于抽查。现场机器的 CPU 耗时会变化，行为轨迹和终局才是重演核查的对象。


B8 复用重演用 A1 旧分值和 B1 未见题的真实分值重新做出 14 组提议。它核查能否重现原路，不测量相同状态在本机能加速多少。标准回执、查表重演和原生回执分别在 `proof4/playbacks`、`proof4/B8reuse` 和 `proof4/C6play`。

### 核对网页与报告内容

全量复核中的 publication 组从归档重新构造五页阅读数据和报告的 HTML，再与存档逐项比对。用以下命令可单独核对。印刷稿在 `phase4/book.html`，页面生成逻辑在 `fourth/paper_*.py`。PDF 在文件核验与整包提取时比对原始字节。重新排版本身会受字体、浏览器版本、生成时间影响。

```text
python -X utf8 -u fourth/reconstruct4.py tmp/publication01 --groups publication --workers 2
```

## 6　另备相同模型后重新采集

本节只在要取得**全新的推理或轨迹**时使用。离线重算和原答复重演不需要模型。归档不包含模型权重、虚拟环境、Unity 编辑器、个人开题报告原件。服务和微策略核对见[原设备环境](../proof3/apparatus.json)、[服务脚本](../third/serve.py)、[启动前核验](../proof4/check1/derived/summary.json)和[构建与原图比对](notes/111-原播放器一致性检查.md)。新播放器均为隔离工作目录构建，Unity 6000.6.4f1 无图形 Windows x64，用已有 Go 侧车与独立播放器复跑无需再编译。

真实问答沿用 Qwen2.5-7B-Instruct-AWQ，修订 `b25037543e9394b818fdfca67ab2a00ecc7dd641`。每个命中的请求顺序完成五次生成。先按照前三阶段的本机约定放置相同权重、推理环境和服务依赖，再进行文件核验。只连接回环地址 127.0.0.1 的 18471 端口，不把问题发往外部服务。若同一端口上已经有服务，先查明归属。采集服务独占串行推理，避免两项真实推理互相干扰。

```text
python -X utf8 fourth/integrity4.py --model
python -X utf8 -u third/serve.py runs/new-service04
```

保留启动进程，在另一个终端确认服务就绪并重问 64 份锚点。核对 320 次实际生成和逐项分差。按所需实验选择一行 collect，真实采集可能耗时数小时。示例使用现有冻结方案和数据包中的同版本二进制。源数据包需另备相同二进制及依赖。

```text
python -X utf8 -u third/confirm.py runs/check-new04
python -X utf8 -u fourth/a_run.py check tmp/plan04
python -X utf8 -u fourth/a_run.py collect runs/new-a1
python -X utf8 -u fourth/a_run.py first tmp/first-a1 --source runs/new-a1
python -X utf8 -u fourth/b_build.py collect runs/new-b1
python -X utf8 -u fourth/b_report.py tmp/first-b1 --source runs/new-b1 --first
python -X utf8 -u fourth/c_run.py collect C3real runs/new-c3-real
python -X utf8 -u fourth/c_run.py audit C3real tmp/first-c3 --source runs/new-c3-real --first
python -X utf8 -u fourth/c_run.py collect C7 runs/new-c7
python -X utf8 -u fourth/c_run.py audit C7 tmp/first-c7 --source runs/new-c7 --first
python -X utf8 -u fourth/split_text.py runs/new-c8-physical --branches
python -X utf8 -u fourth/split_text.py runs/new-c8 --source runs/new-c8-physical --live
```

`first` 或 `--first` 用于该组首个完整区组的接线检查。完整归档与原环境的耗时会不同，重新采集的原件保留在新的 runs 目录。不要用新文件覆盖 `proof4`。正在工作的模型只在所有真实生成完成后停止。以下命令验证本次启动记录和进程身份，目录应与启动时相同。

```text
.venv-llm/Scripts/python.exe -X utf8 third/close_local.py runs/new-service04 --stop
```

### 实验之间的依赖

|阶段|输入与固定对象|实际输出与后续|
|---|---|---|
|A0、A4|第三阶段的训练、验证与门控轨迹，Unity 在共同前史重演干预|分解原机制，比较五问原始分值、校准、状态、规则与固定姿态|
|A1、A2、A3|旧模型与旧微策略固定，在新开局交叉评分和规则，另比较规则历史与问答历史|A1 为联合配对和查表来源。A3a 的规则历史可用于无运行时模型的训练|
|A5 至 A11|详见第 103、105、107、115、124、132 节|分开报告原始实战、借序列、干预、模型拟合、重抽与汇总|
|B0、B1|冻结六类优先级和同规则开关|新开局全程与定向实问，主要比较、定向比较和情境间差异分别校正|
|B2 至 B9|B2 首份共同机会，B3 固定回归头只换分值，B4 改题面，B8 固定 A1 查表|B5 逐步记分，B6 信息歧义，B7 开局复查，B9 同一组配对上比较替代方法|
|C0、C1|先查双播放器。五个源配置，各用可见规则和规则历史两种收集器|C1 的分支终局决定训练目标。`c_fit.py` 只拟合源配置|
|C1x|仅在 C1 分支上反复留出整批开局与源配置，比较五图、见过目标的四图、没见过目标的四图与未见布局|独立验算每个诊断模型的选择与真实终局，完全不参与部署|
|C2、C3、C4|C2 在新的源图开局选一条保护规则。先写入选择记录，再生成部署参数|C3local 与 C3real 对齐后由 `c_joint.py` 处理，C4 用物理轨迹逐项分解|
|C5、C6|相同冻结的本地方案，独立坐标和资源全交叉，另查原生和强制换入姿态|七分片 C50 至 C56 的联合统计和标准库复核。C6 的原生与受控差异单列|
|C6x|从 C6 的同一份干预前状态出发，交叉补满、暂不扣减两项操作|先核对原条件与 C6 一致，再分别计算修复和新增失败。回执见 `proof4/C6xplay`|
|C7|在 C3 的七个配置上保持同一融合器和固守条件，在模型用户文字末尾增加资源、位置两段|实际询问的两种新策略和对应原文、状态及空间对照做七项比较，使用单独的检验族|
|C8|用 C3local 已封存的 S0 共同前史，在第一次遇到各类情境时按图和开局抽样。先执行分支，再跑四版五问|原始五问和融合两种读出，测资源、位置与组合的十二项机会效用差。最小环境核对答复和终局|
|C9|对 C8 已实跑的同一批起点和同一组分支，比较模型、本地状态代理、资源及空间读出。使用 C2 已锁定条件|八项机会效用比较。逐项用标准库从原始概率、分支行动与终局核对。与 C8 共享全部样本|
|C10、C11|使用 C2 选型时已经看到的源图数据，在读取首次留出成绩前锁定 Route。与五组本地对照另跑新开局和独立几何|前者的八项检验按开局配对，后者交叉重抽几何和开局。程序交叉核对资源分流、组别、最差格和工程判定|

C7 使用 `build/reveal/Reveal.exe` 和 `proof4/atlas_visible`，旧 C3 仍用 `build/layout/Layout.exe`。C8 的 `--branches` 读取已归档的 C3local，对每个抽中起点跑两遍。带 `--source` 的文字步骤重新核对同一份选择和分支后才询问模型。两条命令分别使用新建输出目录。要用归档回复离线复核时运行 `python -X utf8 fourth/split_text.py tmp/check-split-1`。逐局回放的 C7 对照可在每个实问时点展开查看完整提示，是否由本地条件直接选择固守，需查调用路径和实际动作。

### 如何查错

- 遇到 `file verification failed`，先看完整性日志中首个不符的路径，从同一包重新解压。不要直接重写校验表。
- 本地比较使用固定请求、回落和输出协议。初次 A5a 数值边界、A6 命中边界、A10 状态相同但动作不同、B8 日志正文残留都有专门记录。第 117、126、136、142 节分别说明了是否重新采集，以及哪些文件只用于排查。
- 兼容性核查确认的是这套 Windows 播放器、冻结权重和已测输入。模拟延迟由游戏时间控制，CPU 分位数与真实模型请求耗时依赖硬件和后台负载。未用词元包含部分拒绝词元，不要把两者相加。
- 逐次执行记录中的 `--keep`、新建工程目录和可执行程序路径反映当时的生成顺序。对已经带证据的分发包，优先使用第 3、5 节的非覆盖版本。
