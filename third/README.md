# 硕士论文实验 · 第三阶段

**研究问题**　收到一条较早发出的战术指令时，什么情况下值得放行？选择姿态的质量能否提高？如果保留已选方案的行为，哪些推理可以省掉？

[打开实验档案](../phase3/index.html) · [阅读中文报告](../output/pdf/NPC第三阶段实验报告.pdf) · [浏览全部按次记录](notes/) · [原始数据和统计结果](../proof3/)

本目录从第二阶段 `9194a93` 继续。第 51 节起记录方法和实际运行顺序。每项主验证使用各自独立的验证场景，正式测试区尚未启用。所有方案登记指运行前在本地保存的设计和版本，没有进行外部预注册。本文用“主图”指第三阶段选用的补充环境 p16d90。原开题环境和双区各一格的压力环境分别列示。

## 一　先看三次改变

| 问题 | 只改变什么 | 主图观察 | 怎样复查 |
|---|---|---|---|
| M2 门控 | 固定 v9e 和执行器，用 Shield 替换 Watch | 每组 1,152 局。送达后的软拒率从 21.28% 降至 11.69%，执行覆盖从 69.92% 升至 79.10%。多胜 3 局，胜率差区间跨零 | [逐步核对审批和动作](../phase3/gate.html) · [主记录](notes/60-M2过度拒绝验证与终局分支.md) |
| N2 决策 | 固定 Shield，比较原始提议与监督排序 | 每组 2,304 局。融合排序相对原五问净增 154 胜，+6.68 个百分点。纯状态方法同样有竞争力，原图出现反向结果 | [同局面干预](../phase3/decision.html) · [主记录](notes/70-N2独立闭环验证.md) |
| P2 成本 | 固定融合策略，让学生按分差决定是否发五问 | 每组 2,304 局。Route65 在教师历史上复现 99.52% 的首选。独立对战净少胜 1 局，每模拟分钟词元下降 32.59% | [逐局账本](../phase3/index.html#prices) · [主记录](notes/84-P2主验证真实成本.md) |

三项主结果的场景不同，不能把效果数值相加。[条件对照图](../phase3/sensitivity.html) 可以去掉一种对手、一份权重或一档延迟后重算。它也提供分支各自的胜率分母、模拟时长和 CSV。区间、机制分析、开销下界与失败样本都保留在对应记录。

## 二　读懂一份原始记录

1. 从阶段的 `schedule.json` 定位同一权重、场景块与方法。`plan.json` 固定本次门控、延迟、执行器、模型或本地策略身份。`done.json` 只表示这一批完成。未完成故障单独封存。
2. 侧车用 `rpc.jsonl` 记录公开输入、每个候选的问题、原始回复、词元和决策分支。局内从 `episode`、`request_id`、`snapshot_tick` 关联调用。公共预热、加载预热与正式对局各自列账。单次提议可能对应零次、一次或五次生成。对于被中断的请求，只能确定确实返回的部分。
3. 在 `original` 下，`games.csv` 为终局，`calls.csv` 为每次发出、送达、接收和首用，`steps.csv` 为各决策时点实际姿态、接手及动作，`states.csv` 为前后状态。比较两条轨迹时只能在共同前史中直接对齐请求。第一次动作分歧后再用相同请求编号配对会混入历史差异。
4. `replay/identical.json` 保存四表重放的校验值。实时时钟需另保留 `replies.csv` 中的送达时刻和准备阶段。回放检查行为能否重现，不能重复算作新对局、模型生成或推理测速。
5. `derived` 中的 `groups`、`pairs`、`events` 和 `paths` 分别回答组别汇总、同条件配对、请求去向和第一次分歧。表格随阶段略有不同。超过 400,000 字节的原始 CSV 与 JSONL 多为 gzip 文件，脚本能直接读。请勿在原位用表格软件另存或自动改写编码。

### 口径

- **放行与使用。** 每 0.5 秒一个高层决策边界。接收时通过、首次有人执行、执行过程中持续有效是不同事件。软拒按漂移与冷却拒绝合计除以实际送达数。执行覆盖按有效提议接手的决策步除以有人可微控的步数。最低可执行条件 E2、原对象变化 E1、持续失效、撤销与无人接手分别计数。
- **选择与代价。** Fusion 在可见状态和大模型五个候选评分之上做监督重排。没有微调 Qwen 权重。Student 模仿教师排序。State 和脚本对照都可以不发模型请求。每模拟分钟词元用 600 乘本组已用词元总数，再除以总 tick 数。单局长短变化会改变每分钟开销。主线程 AI 耗时、侧车计算、客户端等待、决策边界与整机显卡读数不能互换。
- **推断边界。** 胜率的分母包括平局。配对键包括地图、场景、微策略权重、对手和延迟。以场景整簇重抽，保留同一场景的相关性。按三份权重重复运行不能证明泛化到全部训练种子。主假设、多重比较和补充分析见分项记录。

## 三　复现方式

解压至较短、可写的路径，在包含 `third` 的项目根目录运行。首先确认阅读包、源数据包或 Windows 包的用途。共享给他人时，同一个输出目录内的 HTML 与 PDF 应放在一起。命令中 `python` 表示所选解释器，采集和核查所需环境不同。

| 用途 | 内容与限制 |
|---|---|
| 阅读包 Review | 直接在浏览器打开 `output/NPC-Phase3.html`，其余六个页面和 PDF 可离线跳转，无网络请求 |
| 源数据包 source-and-data | 包含版本化源码、分项记录、输入和结果。可重算统计、核对票据、检查全部原始表指纹，不含本地大模型权重 |
| Windows 包 | 在源数据包基础上附独立 Unity 播放器和 Go 侧车，可运行行为回放。没有将编辑器、个人路径下的原始开题文档或虚拟环境打包 |

### 1. 文件是否完整

以下命令只依赖 Python 标准库。检查前两阶段和本次的文件指纹。Windows 包同时检查独立播放器文件。文本校验统一处理换行，模型权重另行验证。

```text
python -X utf8 third/integrity3.py
```

### 2. 无需服务的统计复算

实测为 Python 3.10.12 x64。使用 [固定的三个依赖版本](../study/requirements-offline.txt)。如环境已有这些包，可直接运行最后一行。Windows 下可创建一个新环境。安装依赖可能需要网络，数据复算本身不联网。

```text
python -m venv .venv-review
.venv-review/Scripts/python.exe -m pip install -r study/requirements-offline.txt
.venv-review/Scripts/python.exe -X utf8 -u third/reconstruct3.py
```

运行结果写到 `tmp/recheck3-时间戳`，每个子任务都有独立日志。按顺序执行 M、N、P、R 四组。单独检查可追加 `--groups M` 等参数，R 为补充诊断、用量、交付与交叉核查。拟合阶段使用先前封存的输入与参数。复算中不会请求模型，不会把已有标签当新推理。另可从空目录重建一份门控或成本主表。

```text
python -X utf8 -u third/reduce3.py M2 tmp/review-M2
python -X utf8 -u third/validation.py report N2 tmp/review-N2
python -X utf8 -u third/pv.py report P2 tmp/review-P2
python -X utf8 -u third/clock_again.py tmp/review-PW2r
python -X utf8 -u third/zero_value.py report tmp/review-Z
python -X utf8 -u third/layout3.py tmp/review-layouts
python -X utf8 -u third/sensitivity.py tmp/review-S
```

### 3. Windows 上重放

在 Windows 包中运行。输出目录应尚不存在。混合抽样包括不同播放器、真实记录的模型回复、本地策略与每个时点六种干预。`--clock` 还会按真实记录的交付时刻各跑一批 PW1、PW2 和 R3 的 BC 配置，所以需要实际等待。机器不同，重新测得的帧时间会改变。

```text
python -X utf8 -u third/playback3.py tmp/mixed --clock
python -X utf8 -u third/archive_play.py tmp/full-controlled
```

第二条顺序重放所有受控批次，需要更多时间和磁盘。中止后可在同目录继续，先复核已完整记账的批次。它与 `third/archive_play.py tmp/check-ledger --report` 不同，后者只核验已经封存的再次重放凭证。不要对只含源数据的包运行播放器命令。

### 4. 真实模型与重新采集

重建统计与重新采集是两项工作。真实采集还需要约定的模型、推理环境、Windows 运行时和对应实验侧车。详见 [设备与服务清单](../proof3/apparatus.json)、[本机启动参数](serve.py)、[构建准备](build3.py)、[模型与版本检查](integrity3.py)。先执行 `python -X utf8 third/integrity3.py --model` 核对另备的本机权重。程序只连接本机回环。启动命令会保持运行，结束时使用下方命令核实启动记录、进程身份与端口，关闭本次实验服务。R2 会自行启停服务，不要与 Unity 采集或已存在的服务重叠。所有输出选择新的 `runs` 或 `tmp` 子目录，禁止覆盖原始归档。

以下是完整本机环境已具备时的示例。在第一个终端单独启动模型，出现 READY 后在第二个终端依次执行锚点复问及需要的采集。示例目录均为新名字，可按批次更换。`--keep` 专用于首次封存，重复实验省略。

```text
python -X utf8 -u third/serve.py runs/new-service
```

```text
python -X utf8 -u third/confirm.py runs/new-anchor
python -X utf8 -u third/liveclock.py collect PW1 runs/new-wall
python -X utf8 -u third/liveclock.py report PW1 tmp/new-wall-audit --source runs/new-wall
```

Q 使用固定送达时刻，H1、H2 保留真实耗时，H2 还要等游戏运行到终局。按需要选择下列完整命令对。只开一个服务，按顺序运行，每项结束后先检查输出。H 的代理对每个上游回答至少等 220 毫秒，即使游戏不再等待也会收齐已发送的问题。保留的 `upstream.jsonl` 含取消后才回来的回答。H0 是独立历史回答测试，不能计入新生成。

```text
python -X utf8 -u third/joint.py collect runs/new-joint
python -X utf8 -u third/joint.py report tmp/new-joint-audit --source runs/new-joint
python -X utf8 -u third/liveclock.py collect PW2 runs/new-pw2-repeat
python -X utf8 -u third/clock_again.py tmp/new-repeat-audit --source runs/new-pw2-repeat
python -X utf8 -u third/delay.py fixed runs/new-fixed
python -X utf8 -u third/delay_review.py H1 tmp/new-fixed-audit --source runs/new-fixed
python -X utf8 -u third/delay.py wall runs/new-wait
python -X utf8 -u third/delay_review.py H2 tmp/new-wait-audit --source runs/new-wait
python -X utf8 -u third/zero_value.py plan tmp/new-Z-lock
python -X utf8 -u third/zero_value.py collect runs/new-Z
python -X utf8 -u third/zero_value.py first tmp/new-Z-first --source runs/new-Z
python -X utf8 -u third/zero_value.py report tmp/new-Z-audit --source runs/new-Z
python -X utf8 -u third/recovery3.py plan tmp/new-recovery-plan
python -X utf8 -u third/recovery3.py collect runs/new-recovery
python -X utf8 -u third/recovery_review.py tmp/new-recovery-audit --source runs/new-recovery
```

以下关停命令需要推理环境中的 psutil。仅管理本项目新建的服务目录。关闭上一个服务后，可按需选择 R2 或 R3 的采集和复核命令对。它们各自新启四个独立服务进程，顺序执行，不要和其他采集、重放共享这些时段。

```text
.venv-llm/Scripts/python.exe -X utf8 third/close_local.py runs/new-service --stop
python -X utf8 -u third/endpoint3.py runs/new-endpoint
python -X utf8 -u third/endpoint_review.py tmp/new-endpoint-audit --source runs/new-endpoint
python -X utf8 -u third/fan3.py collect runs/new-fan
python -X utf8 -u third/fan_report.py tmp/new-fan-audit --source runs/new-fan
```

仅尝试故障注入时，独立程序 `Guard.exe` 使用本机 HTTP 测试端，不需要模型进程。首次装配在 [bounded.py](bounded.py) 内，只在临时源码中加入共享时限。原 Budget、Fusion 和 PW1 采用原始逻辑。已有 Windows 包不需要再编译。

```text
python -X utf8 -u third/bounded.py collect runs/new-faults
python -X utf8 -u third/bounded.py report tmp/new-fault-report --source runs/new-faults
```

## 四　按研究顺序查记录

编号沿用前两个阶段，按“为何改、如何验证、得到什么、哪些结论仍不成立”查阅。包括未入选、失效与中途修正。每份记录都可继续追查方法和原始证据。

### 门控 M

- [51　起点与隔离原则](notes/51-阶段设计与门控诊断.md) · [52　同一指令拒绝与强行执行](notes/52-M0结果与门控试验方案.md) · [53　播放器验收](notes/53-M1a程序验收.md)
- [54　配对与计费](notes/54-配对与开销记录方法.md) · [55　核算反例](notes/55-核算器反例测试设计.md) · [56　从拒绝到实际动作](notes/56-门控改变动作的路径.md)
- [57　切换边界与终局方案](notes/57-门控延迟边界与后果试验.md) · [58　压力与终局复查](notes/58-延迟边界与旧场景终局复查.md)
- [59　真实模型开发比较](notes/59-M1b真实模型门控开发.md) · [60　独立验证与反事实终局](notes/60-M2过度拒绝验证与终局分支.md)

### 决策 N

- [61　同局面分支设计](notes/61-N0同场景决策质量方案.md) · [62　校准与筛选规则](notes/62-N1策略校准与筛选规定.md) · [63　输入与反例](notes/63-新选择器接线和反例.md) · [64　基线与干预](notes/64-基线配对与分支复核.md)
- [65　质量诊断](notes/65-N0同场景质量诊断.md) · [66　拟合与锁定](notes/66-N1a拟合锁定.md) · [67　独立开发检查](notes/67-N1a独立开发检查.md)
- [68　独立验证预案](notes/68-N1b接线复核和N2预案.md) · [69　真实闭环选型](notes/69-N1b真实闭环选择.md) · [70　主验证](notes/70-N2独立闭环验证.md) · [71　两种历史的同局面分支](notes/71-N2h原始和融合轨迹上的分支.md)
- [72　跨图编号修复](notes/72-NX场景编号修复记录.md) · [73　跨图退化](notes/73-NX跨图结果与补充检验.md) · [74　防御建议与后果](notes/74-NXh防御性建议与后果.md) · [75　新场景固守复验](notes/75-N3跨图固守复验.md)

### 成本 P 与补充验证

- [76　逐次成本](notes/76-P0逐次成本与实机复测.md) · [77　减少调用的判据](notes/77-P1降低调用量的先验方案.md) · [78　固定历史与接线](notes/78-P1a固定历史与调用接线.md) · [79　主验证与实时方案](notes/79-P2与实时测量方案.md)
- [80　开发筛选](notes/80-P1b真实消耗筛选.md) · [81　追加门槛的事先条件](notes/81-P1c预先登记中间门槛.md) · [82　非阻塞时钟先导](notes/82-PW0非阻塞时钟先导.md) · [83　补充方案锁定](notes/83-P1c单一中间值结果与锁定.md)
- [84　成本主验证](notes/84-P2主验证真实成本.md) · [85　中间门槛补充](notes/85-P2s中间门槛补充验证.md) · [86　同局面代价与组合方案](notes/86-决策代价与联合验证方案.md)
- [87　付费请求的边际贡献](notes/87-P2h付费查询的边际贡献.md) · [87b　剩余成本](notes/87b-剩余成本两项诊断计划.md) · [87c　末员捷径未通过](notes/87c-R1残员捷径未通过.md) · [88　提前固守](notes/88-PX固守前置和跨图复验.md)
- [88b　真实超时与重启规则](notes/88b-PW1第95批中断与恢复口径.md) · [88c　超时回退试验](notes/88c-超时保护试验方案.md) · [88d　分层方案](notes/88d-分层稳健性检查方案.md) · [88e　分层结果](notes/88e-去掉一种对手结论还在吗.md) · [88f　独立低显存方案](notes/88f-低显存复测方案.md)
- [88g　故障注入实测](notes/88g-超时保护与故障注入结果.md) · [88h　显存受限真模型](notes/88h-低显存下的真模型与本地回退.md) · [89　真实时钟与补跑](notes/89-PW1真实时钟与中断补跑.md) · [89b　同局复测](notes/89b-相同开局的真实时间复测.md) · [89c　限时后的选择损失](notes/89c-原配置截止时间及决策损失.md)
- [91　两种预算与真实交付](notes/91-PW2两种预算与真实交付.md) · [91b　首界与第三界的额外核算](notes/91b-首界或第三界的代价方案.md)
- [91b1　取消后的历史用量核验](notes/91b1-延迟核算器离线验证.md)
- [89d　联合采集首组核对](notes/89d-联合采集首个区组复核.md)
- [89e　响应耗时变化后的同局复测方案](notes/89e-负载变化后的追加复验方案.md)
- [89f　Q 中断留档与重启规则](notes/89f-Q第60批中断处理.md)
- [89g　重启前后的 574 份交互](notes/89g-Q重启前后逐行比较.md)
- [90　同一批开局的全部组合与时段复查](notes/90-联合实验与分段计费.md) · [两种门控和四种方法的互动页](../phase3/joint.html)
- [90b　独立开局上的同配置状态对照方案](notes/90b-同配置状态对照的独立复验方案.md)
- [91c　同一批开局复测后的首个动作分歧](notes/91c-PW2同局复测与动作分歧.md) · [384 对实机交付的互动页](../phase3/arrival.html)
- [91d　固定输入限时后的全部后台用量](notes/91d-限时回退前后的真实计算.md)
- [91e　持续慢响应下的五组真实对战](notes/91e-持续慢响应下的暂停与重试.md)
- [91f　短时拥堵与恢复的方案](notes/91f-单次慢响应后的恢复方案.md) · [91f1　机会数与反例](notes/91f1-恢复试验运行前检查.md)
- [90c　去掉五个问答分值的独立复验](notes/90c-去掉五项分值后的独立复验.md) · [90d　71,424 个起点与跨批次比较](notes/90d-五批实验是否真正更换了开局.md)

- [90e　从原始表重算胜负，解释得分分歧](notes/90e-独立复核与胜负分解.md)
- [91g　服务恢复后暂停的实际代价](notes/91g-短暂变慢后的恢复代价.md)
- [92　五问的串行和并发实测](notes/92-五问端点的串行和并发.md)
- [92a　分歧后果的计划](notes/92a-已观测分歧的后果核对方案.md) · [92b　同一前史下的动作与终局](notes/92b-分歧是否真的传到动作.md)
- [92c　并发进入实战的方案](notes/92c-并发进入实战的追加方案.md) · [92d　接线、测时与反例](notes/92d-并发接线与统计反例.md)
- [92e　并发实战与交付](notes/92e-并发五问的实战结果.md) · [四配置逐局对照](../phase3/service.html)
- [93　合并范围、实跑顺序与回放](notes/93-数据范围与全量复核.md)

## 五　查一项主张的依据

| 被核对的判断 | 可定位的证据 |
|---|---|
| 门控实际放行和回退 | [两图验收条件](../proof3/M2/derived/criteria.csv) · [按开局配对](../proof3/M2/derived/pairs.csv) |
| 除掉语言模型分值后还能否多赢 | [首次主验证](../proof3/N2/derived/tests.csv) · [固定方法换开局复验](../proof3/Z/derived/evaluation.csv) · [跨批次同图比较](../proof3/layouts/replications.csv) |
| 候选分值与实际决策是否值得付费 | [P2 主判定](../proof3/P2/derived/decision.json) · [组合试验](../proof3/Q/derived/chain.csv) · [重试和暂停](../proof3/endpoint_checks/recovery.csv) · [等待降幅](../proof3/endpoint_checks/wait.csv) |
| 主表、复用样本和复核 | [合并清单](../proof3/overview/cohorts.csv) · [第二套数值核算](../proof3/direct/effects.csv) · [独立终局计数](../proof3/direct/finishes.csv) · [重放票据](../proof3/archive_play/derived/stages.csv) |
| 并发的实战交付与范围核对 | [按请求去向](../proof3/R3/derived/routes.csv) · [完整开局配对](../proof3/R3/derived/effects.csv) · [补充样本与中断用量](../proof3/scope/boundaries.csv) |
| 正文和页面 | [25 页可编辑报告](../phase3/book.html) · [打印程序](print3.cjs) · [数据重建核对](view_check.py) |

```text
python -X utf8 -u third/direct3.py tmp/review-direct
python -X utf8 -u third/recovery_review.py tmp/review-recovery
python -X utf8 -u third/endpoint_review.py tmp/review-endpoint
python -X utf8 -u third/endpoint_checks.py tmp/review-wait
python -X utf8 -u third/outcome3.py report tmp/review-outcomes
python -X utf8 -u third/fan_report.py tmp/review-r3
python -X utf8 -u third/scope3.py tmp/review-scope
python -X utf8 -u third/service_view.py --check
python -X utf8 -u third/view_check.py tmp/review-html
python -X utf8 -u third/links3.py
```

`view_check.py` 只在指定位置重建页面，解压后检查内容，其他四个页面分别由 `layers.py --check`、`joint_view.py --check`、`arrival_view.py --check` 与 `service_view.py --check` 重算，均已列入 `reconstruct3.py`。报告数字的来源列在页脚。PDF 重排另需浏览器、Node.js、Playwright 及相同中文字体，可在副本上运行 `python -X utf8 third/report3.py` 和 `node third/print3.cjs`。重排版式可能随操作系统与字体改变。封存版核对用原文件。

另有浏览器交互测试。使用装有 Playwright 和 Chrome 的 Node.js 运行环境。默认读取本机标准安装位置，也可用 `CHROME_PATH` 指定浏览器。每份页面在四种视口运行并导出记录。以下两条命令分别测试项目内的页面与阅读包中的七个单文件。

```text
node third/test_all.cjs phase3 tmp/browser-project
node third/test_all.cjs output tmp/browser-portable
```
