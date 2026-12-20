# SecurityScan

GLM-5.3 与 Strix 的安全测试、漏洞核验和推理性能记录，支持 GPU 自部署 GLM-5.3、Amazon Bedrock GLM-5.3 和 Amazon Bedrock Ergo，包含模型部署与大型仓库审计。

同仓库实测：[Bedrock GLM 5.3 与 Ergo 扫描对比（2026-12-19）](reports/bedrock-glm-ergo-comparison-20261219/README.md)，包含耗时、估算费用、发现差异，以及 Ergo 覆盖完整性标记的原因。

## 新增 Bedrock Ergo（2026-12-19）

保留 GPU GLM-5.3、Bedrock GLM-5.3 及原有 GLM 启动脚本，新增 `Amazon Bedrock · Ergo 1.0` 模型选项。ECS 和 AgentCore Runtime 均按任务选择模型；旧任务及未指定模型的 API 请求仍默认使用 GPU。

Ergo 使用孟买 `ap-south-1` 端点、`global.amazon.ergo-1.0` 全球推理配置及 **Flex** 服务层，无需启动 GPU，不延长 GPU 空闲计时。全球推理配置不保证数据只在孟买处理。实际验证中，默认服务层返回限流；Flex 的文本响应和 Strix 工具调用、结果回传均成功，详见[验证记录](reports/bedrock-ergo/README.md)。已在线上 ECS 和 AgentCore Runtime 分别完成 Ergo 的只读 README 自检、工具调用及报告读取验证；这不是完整漏洞覆盖测试。

本地运行现有合成测试目标：`bash run-strix-ergo.sh`。测试模型连通性：`strix-src/.venv/bin/python scripts/check-bedrock-ergo.py`，默认依次测试默认服务层和 Flex。安装与连接方式见[本地部署指南](docs/local-deployment.md)。控制台使用 `modelProvider: "bedrock-ergo"`，Runtime 直接调用使用 `model_provider: "bedrock-ergo"`。

API、Worker、Runtime、前端及相应角色权限已部署到[线上控制台](https://dddps7roghlvq.cloudfront.net/)，保留现有 GLM 入口、120 分钟时限和完整报告在线查看。以下带日期的 GLM 验证与性能数据保留原始口径。

## AgentCore Runtime 摘要（2026-12-02）

**Strix 已部署到孟买 `ap-south-1` 的 Amazon Bedrock AgentCore Runtime。** 前端提供独立的 AgentCore Runtime 入口，支持 GitHub 仓库、Web 和 API 授权扫描，以及 quick / standard / deep 三种模式。Runtime 与 ECS 入口均允许直接输入合法的目标 HTTPS 地址；管理员维护的常用目标仅提供输入建议，不限制扫描范围。

执行链路为：**控制台 → API / Worker → AgentCore Runtime 会话 microVM → GPU GLM-5.3 或 Bedrock GLM-5.3（孟买端点）**，扫描报告持久化到 S3。每个 Runtime 会话使用独立 microVM，Strix 控制器、UnixLocal 工具执行和 Caido 在其中运行，不依赖 Docker daemon。隔离边界是会话 microVM；控制器与工具共享该环境，依赖 raw socket、NET_ADMIN 或嵌套 Docker 的流程不在此适配支持范围内。

控制台两个扫描入口均提供模型选项：GPU GLM-5.3 和 `Amazon Bedrock · GLM 5.3`。Bedrock 使用 `ap-south-1` 端点、`global.zai.glm-5.3` 推理配置及 Flex 服务层，无需启动 GPU，也不会为 GPU 保活。**该配置为全球跨区域推理，不保证推理数据仅留在孟买。** 两种方式的使用方法和验证范围见下文。

GPU 复用现有 EC2 模型服务，需单独启动并等待模型加载。已恢复 **10 分钟无活动自动停止 GPU**：控制台按任务及用户活动管理空闲状态，GPU 主机另按模型请求与队列指标判断连续 600 秒空闲；健康检查不算模型请求活动，模型加载或指标不可用时不累计主机空闲时间。

2026-11-30 的 GPU 历史验证：已通过控制台完成本仓库的端到端 Runtime 扫描，耗时 **208 秒**，生成 **22,600 字节**报告；该次简短静态验证为 0 项发现，不代表仓库不存在漏洞。另一次合成测试成功识别 SQL 注入并将报告写入 S3。Runtime 13 项测试、控制台 15 项测试及前端构建通过。

详见 [Runtime 架构、部署与调用指南](strix-agentcore-microvm/README.md)、[部署验证记录](strix-agentcore-microvm/deployment.json)和[控制台部署记录](apps/security-console/DEPLOYMENT.md)。下文的 ECS 架构图与性能数据保留其原始测试口径。

## Strix + GLM-5.3：GPU 和 Bedrock 均可使用

**Strix 支持调用 GPU 自部署 GLM-5.3，也支持调用 Amazon Bedrock GLM-5.3，可用于 GitHub 代码扫描、漏洞分析和授权 Web/API 渗透测试。** Strix 负责 Agent 编排、任务拆分、工具调用与结果汇总，GLM-5.3 提供推理能力，具体检查由工具沙箱执行。已有完整仓库及专项扫描完成记录，表明这套部署能够满足本项目已测试的安全扫描场景。

### 模型选择与使用

扫描工作台（ECS）和 AgentCore Runtime 是两种执行引擎；GPU 与 Bedrock 是两种模型提供方，可分别组合使用。

| 项目 | GPU GLM-5.3 | Amazon Bedrock · GLM 5.3 |
| --- | --- | --- |
| 推理服务 | EC2 GPU 上自部署 SGLang | Bedrock Converse API，`global.zai.glm-5.3`，Flex 服务层 |
| 启动条件 | 启动 GPU，并等待模型加载、服务就绪 | 配置 IAM 调用权限和可用模型配额，无需启动 GPU |
| 执行引擎 | ECS、AgentCore Runtime | ECS、AgentCore Runtime |
| 扫描目标 | 已授权 GitHub 仓库、Web、API | 已授权 GitHub 仓库、Web、API |
| GPU 空闲管理 | 10 分钟无活动自动停止 | 不启动 GPU，也不延长 GPU 空闲计时 |

在控制台进入扫描工作台或 AgentCore Runtime，选择模型提供方、已授权目标及扫描模式，确认授权后提交。GPU 模式需先等待模型就绪；Bedrock 模式在 GPU 停止时也可提交。模型选择随任务保存；旧任务和未指定提供方的调用默认使用 GPU。

Bedrock 当前使用 `ap-south-1` API 端点和全球跨区域推理配置；API 端点区域不等于实际推理处理区域。各模型共用目标地址校验、测试授权确认和扫描结果展示，模型提供方不会改变工具执行所在的 ECS 沙箱或 Runtime microVM。

### 已验证范围

2026-12-02，Bedrock GLM-5.3 已完成 ECS 和 AgentCore Runtime 各自的 GitHub、Web、API 三类端到端 quick 扫描，共 6 次成功。代码目标为已授权的 `milan9527/agentcore-superagent-update`；Web/API 使用自有临时 HTTPS + SQLite 靶场，成功识别预置 SQL 注入。控制台 33 项测试、Runtime 16 项测试及前端构建通过。

GPU 方式已有下文的 B200/H200 实际扫描记录及上文的 Runtime 验证记录。本次 Bedrock 验证未重新启动 GPU 扫描；历史 GPU 性能数据不能作为 Bedrock 性能指标。quick 扫描成功说明调用、工具执行和结果收集链路可用，不代表完整漏洞覆盖；扫描器发现仍需独立复核。

### GPU 历史性能

**B200 和 H200 部署均已完成独立流式测试与实际 Strix 扫描。** 以下分别列出两种机型的独立模型请求性能：均为 GLM-5.3、单机 8 卡、TP=8、启用 MTP；完整扫描结果列于后文。

| GPU / EC2 机型 | 并发 | 成功请求 | TTFT 均值 / P95（秒） | 请求 E2E 均值 / P95（秒） | 聚合输出吞吐（tokens/s，整机 8 卡） |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8×B200 / `p6-b200.48xlarge` | 1 | 12/12 | 0.325 / 0.372 | 10.220 / 18.186 | 263.30 |
| 8×B200 / `p6-b200.48xlarge` | 2 | 12/12 | 0.337 / 0.423 | 11.111 / 17.318 | 447.49 |
| 8×H200 / `p5en.48xlarge` | 1 | 12/12 | 0.140 / 0.427 | 13.740 / 20.093 | 203.93 |
| 8×H200 / `p5en.48xlarge` | 2 | 12/12 | 0.184 / 0.692 | 15.407 / 18.931 | 341.99 |

**Agent 编排与模型安全限制：** 本方案由 Strix 自身编排 Agent，按任务选择自建 GPU GLM-5.3 或 Bedrock GLM-5.3；当前集成未接入 Amazon Bedrock Guardrails。已完成的扫描表明模型能够配合执行这些测试流程；现有记录未单独统计模型拒答，因此不能据此断言“不触发大模型自身安全护栏”。Strix 的编排机制本身不等于关闭模型内置安全对齐。

测量口径：**TTFT** 从发出请求到首个非空 reasoning/content/tool 增量，未必是首段可见正文；**请求 E2E** 从发出请求到完整响应流结束，包含通信开销；**聚合输出吞吐** 为该批次完成的输出 tokens（含思考）总数除以批次墙钟时间，包含整机 8 卡贡献，不是每卡吞吐，也不是完整扫描吞吐。

测试覆盖认证、路径、Webhook、工具四类源码审计，每类每并发重复 3 次；每种 GPU 共 24 次正式请求，均成功且无截断，预热不计入统计。输出预算 8192、reasoning=low。B200 位于 `ap-south-1`，H200 位于 `ap-northeast-1`；以上指标反映各自部署在本次负载下的表现，调用路径、内核配置及实际输出长度详见原始报告。每档仅 12 个样本，P95 仅供参考。

详细配置与原始指标：[B200/H200 独立流式性能报告](reports/glm53-h200-comparison/README.md)。

## Strix + GLM-5.3 实际扫描性能（2026-11-22 汇总）

**扫描推理机型：AWS EC2 `p6-b200.48xlarge`，单机 8×NVIDIA B200（ap-south-1）。** 使用自建 GLM-5.3、SGLang 0.5.23、TP=8 和 MTP；下表为已完成的 Strix deep 扫描，工具在独立沙箱运行。

| 扫描场景 | 扫描 E2E | 成功模型请求 / 总请求 | 工具调用 | 单次模型请求 E2E 均值 | 待核验发现 |
| --- | ---: | ---: | ---: | ---: | ---: |
| agentcore-superagent-update 完整仓库 | 704 秒（11 分 44 秒） | 637 / 637 | 611 | 4.001 秒 | 29 |
| AgentcoreShell deep | 120 秒（2 分钟） | 66 / 66 | 66 | 1.829 秒 | 1 |
| superagent 前端与部署专项 deep | 781 秒（13 分 1 秒） | 575 / 575 | 559 | 2.847 秒 | 28 |

扫描 E2E 是扫描任务总墙钟耗时，包含模型、工具和编排，**不包含 GPU 启动和模型加载**；单次请求 E2E 是一次模型调用从发出到完整响应的耗时。请求可能并行，不能将均值乘以请求数当作扫描总耗时。上述 B200 扫描请求为非流式，**未测得扫描内 TTFT 或 TPOT**。请求成功率不代表漏洞验证准确率；发现可能重叠，不应相加为独立漏洞数。

证据：[完整仓库扫描](reports/glm53-superagent/full-20261121T033400Z/progress-summary.json)、[补充扫描](reports/glm53-additional-full/20261121T095600Z/progress.json)。

### H200 完整 Strix deep 扫描（已完成）

**EC2 `p5en.48xlarge`，8×NVIDIA H200，东京 `ap-northeast-1`：扫描 E2E 为 3,419 秒（56 分 59 秒）。** 目标为同一仓库提交 `0a20b8b14ab9abdf7301ec1e475be2d6dc2effde`；Strix 状态 `completed`，990 次工具调用，72 条待独立核验发现（Critical 6、High 17、Medium 39、Low 10）。退出码 2 表示发现达到 fail-on 阈值，不是扫描失败。

| 实际扫描内指标 | 均值 | P50 | P95 |
| --- | ---: | ---: | ---: |
| TTFT | 20.139 秒 | 16.416 秒 | 44.885 秒 |
| 模型请求 E2E latency | 24.233 秒 | 20.961 秒 | 58.067 秒 |

代理记录 1,032 次请求、0 次失败；上述分布覆盖 990 次成功流式请求，另外 42 次非流式请求不计入分布。已采集流式输出为 340,855 tokens，8 卡聚合输出吞吐为 **99.89 tokens/s**（流式流量时间窗口），或 **99.69 tokens/s**（除以整次扫描 E2E）。非流式输出 token 未采集，这两项仅代表已采集流式输出吞吐。

TTFT 从代理发出请求计时至首个非空思考、正文或工具调用增量；模型请求 E2E 包含排队、推理和 SSM 网络开销。吞吐使用服务端 usage，流量时间窗口包含工具与编排间隔，不代表 GPU 持续解码速度；扫描 E2E 不含启动和权重加载。

本轮使用 SGLang 0.5.23、TP8、MTP 3/1/4、262,144 上下文、最多 2 个运行请求、FP8 KV cache、32,768 输出上限和 low reasoning。首次运行因显存不足中断，调整显存比例至 0.80、分块预填充至 8,192 后，本轮完整完成；中断轮不计入上表。扫描期间观察到长上下文和请求排队，因此扫描内 TTFT 明显高于开头的独立流式基准。B200 历史扫描的请求数、执行路径及服务配置不同，不能用扫描总耗时之比判断两种 GPU 的纯推理速度，也不能用发现数量判断扫描准确率。

证据：[H200 扫描报告](reports/glm53-superagent/h200-full-20261122-r2/README.md)、[性能汇总 JSON](reports/glm53-superagent/h200-full-20261122-r2/performance-summary.json)。

### H200 大型开源仓库测试（2026-11-23，已完成）

使用东京 `p5en.48xlarge`（8×H200）运行自部署 GLM-5.3 + Strix，依次扫描 GitLab（75,007 个文件）、Grafana（24,972 个文件）和 Apache Airflow（15,657 个文件）的固定提交源码。验证限定在本地隔离沙箱，不扫描这些项目的公共服务。大型仓库按信任边界和高风险入口优先审计，报告明确覆盖范围，不能视为穷尽检查。

首轮及深入复测均已完成。深入复测合计 1,310 次成功流式请求、4 条待复核发现；这些不等同于 4 个已确认漏洞，也不能与首轮发现直接相加。

| 深入复测目标 | TTFT p50 / p95（秒） | 请求 E2E p50 / p95（秒） | 8 卡输出 tokens/s | 扫描 E2E（秒） |
|---|---:|---:|---:|---:|
| GitLab | 0.984 / 2.041 | 1.769 / 7.734 | 120.15 | 841 |
| Grafana | 0.981 / 2.222 | 1.311 / 6.317 | 41.71 | 2,254 |
| Airflow | 1.192 / 4.277 | 1.943 / 9.225 | 157.95 | 796 |

吞吐为成功流式输出（含 reasoning）除以整个模型流量窗口，包含工具执行间隔；不是单卡或饱和解码速度。TTFT 为首个非空思考、正文或工具调用增量；扫描 E2E 不含启动及模型加载。

见[深入复测报告与验证边界](reports/h200-deep-followup-20261123T095202Z/README.md)、[HTML](reports/h200-deep-followup-20261123T095202Z/index.html)，以及[首轮报告](reports/h200-large-repos-20261123/README.md)。部分发现依赖非默认配置或合成测试夹具，其中 Airflow 登录异常是失败关闭的兼容性问题，安全影响尚未确认。

## 本地部署与运行

参见 [本地部署指南](docs/local-deployment.md)：安装 Strix、在 GPU 主机启动 GLM-5.3、连接模型、扫描本地代码/GitHub/Web/API，以及查看报告。已有模型服务时，运行 Strix 的电脑无需 GPU。

网页控制台的前端可本地开发；完整控制台仍依赖 AWS 后端资源，详见指南中的运行范围说明。

## B200 完整扫描结论（2026-11-21）

**完整 Strix deep 扫描已完成，用时 704 秒（11 分 44 秒）；637/637 次模型请求成功，611 次工具调用。** 单次模型请求平均延迟为 **4.001 秒**。生成 **29 条待独立核验发现**：Critical 6、High 6、Medium 12、Low 4、Info 1。退出码 2 表示发现达到 fail-on 阈值；产物状态为 `completed`，不是模型调用失败。

目标为 `agentcore-superagent-update` 的固定提交 `0a20b8b14ab9abdf7301ec1e475be2d6dc2effde`。完成时间为 **2026-11-21 04:15 UTC**，运行 ID 为 `agentcore-superagent-update_e35b`。704 秒不包含模型加载（本次约 25 分钟）。发现尚未逐项核验，也不能与历史 32 条直接相加为独立漏洞数。

### 演示应用部署架构

![SecurityScan AWS 风格应用架构](reports/glm53-superagent/assets/console-architecture.svg)

前端由私有 S3 + CloudFront OAC 提供；用户先以用户名、密码登录。`/api/*` 通过 CloudFront VPC Origin 转发至内部 ALB 和 ECS Fargate API，任务进入 SQS FIFO，由 ECS EC2 Worker 运行 Strix 与 Docker 工具沙箱。Worker 按任务选择私网 Spot GPU GLM-5.3 或孟买 Bedrock GLM-5.3，扫描产物写入私有 S3；DynamoDB 保存账户、会话、任务、常用目标及 GPU 租约。

演示接管 GPU 后，EventBridge 每分钟触发 Lambda 检查空闲状态。没有活动扫描时，最后一次用户操作满 600 秒后执行 `StopInstances`，通常在第 10–11 分钟停止；后台状态轮询不会延长租约。活动扫描保活，显式结束演示或最后任务结束后的空闲倒计时为 10 分钟。停止保留实例和 EBS。模型加载需要单独等待，历史一次冷启动约 25 分钟，Spot 启动受容量影响。此图依据 2026-11-21 部署配置和记录绘制，不表示实时运行状态；历史测试结果与当前应用验证记录分别记录。

架构图使用 AWS 服务分类配色和自绘矢量图标；应用推理走私网，以下历史性能测试走 SSM 隧道。HTML 内嵌 SVG，可离线查看。更新图表可运行 `python3 scripts/render_architecture.py`，然后运行 `uv run scripts/render_report.py`。

### Strix 工作原理与工具沙箱

![Strix 扫描执行流程](reports/glm53-superagent/assets/strix-workflow.svg)

Strix 是由大模型驱动的安全测试 Agent。它根据目标规划检查步骤，调用工具收集证据，将执行结果交给模型分析，再决定下一步测试，最后生成报告。上图描述 ECS Worker 启动 Strix 的执行方式；新增 AgentCore 入口在 Runtime 会话 microVM 内启动 Strix。两种执行方式均支持选择 GPU SGLang 或 Bedrock GLM-5.3 推理。

| 组件 | 在本项目中的职责 |
| --- | --- |
| Strix / ECS Worker | 消费队列任务、组织 Agent 执行、调用模型与工具、收集报告 |
| Docker 工具沙箱 | 执行源码读取、命令、脚本和网络测试；工具的实际执行环境 |
| GLM-5.3 / GPU EC2 或 Bedrock | 分析上下文并生成下一步工具调用或结论；模型服务与工具执行分开 |
| API / DynamoDB / S3 | 校验用户与目标、保存任务和历史状态、提供报告下载 |

**ECS 执行方式的工具沙箱是 Docker 容器。** Worker 通过宿主机 Docker daemon 创建沙箱，Worker 容器和沙箱是同一 EC2 主机上的独立容器；它不是独立虚拟机，也不运行在 GPU 实例内。容器提供工具依赖和进程、文件系统隔离，但共享宿主机内核。AgentCore 执行方式的工具位于会话 microVM 内，见开头摘要。本演示环境适合受信任管理员使用；常用目标建议不提供网络出口隔离。

支持的任务入口包括 GitHub 仓库、Web 和 API：仓库扫描分析源码中的认证、权限、输入处理和依赖使用；Web/API 测试根据目标和可用上下文执行 HTTP 交互与漏洞验证。具体覆盖范围取决于目标可达性、工具、凭据和执行预算，不能保证每次扫描覆盖全部漏洞类型。目前没有私有仓库凭证或专用 API 凭证输入表单。

用户登录后提交授权目标，API 校验并入队；Worker 等待并调用模型，在沙箱中循环执行测试，结束后保存报告。关闭页面不会取消后台任务。管理员可在前端“常用目标”中管理仓库与 Web/API 主机建议，配置保存到 DynamoDB；所有已登录用户都可直接提交其他合法地址，列表为空不影响扫描。

报告中的发现需要独立复核。扫描总耗时包含模型、工具和编排开销；2026-11-21 的 B200 完整扫描使用非流式模型请求，未测得扫描内 TTFT；H200 实际扫描另以流式代理采集，不能混用两种口径。

参考：[Strix CLI](https://docs.strix.ai/usage/cli)、[Strix 文档索引](https://docs.strix.ai/llms.txt)。上图描述本项目集成方式。

### 本轮测试部署架构

![GLM-5.3 与 Strix 部署架构](reports/glm53-superagent/assets/deployment-architecture.svg)

SGLang 0.5.23 自建服务启用 MTP（EAGLE，steps=3、top-k=1、draft tokens=4），TP=8、FP8 KV cache、context=262144、并行请求上限 2。控制主机通过 SSM 将本机 18000 转发到 GPU 8000；后台 systemd 服务将进度和证据落盘。本轮测试时 GPU 保持运行，自动停止已禁用；[资源记录](reports/glm53-superagent/resource-status.json)中的 `running` 是带时间戳的观察值。

### 最新独立流式性能（MTP，经过 SSM）

| 并发 | 成功请求 | TTFT 均值 / P95（秒） | 首次正文均值（秒） | E2E 均值 / P95（秒） | 估算 TPOT 均值（毫秒） | 聚合输出 tokens/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 12/12 | 0.325 / 0.372 | 4.353 | 10.220 / 18.186 | 3.653 | 263.3 |
| 2 | 12/12 | 0.337 / 0.423 | 4.973 | 11.111 / 17.318 | 4.209 | 447.5 |

认证、路径、Webhook、工具四类源码审计，每类每并发重复 3 次，输出预算 8192、reasoning=low；24 次请求均无错误、截断或仅思考输出。并发 2 提高聚合吞吐，但单请求平均 E2E 略增。TTFT 取首个非空 reasoning/content/tool 增量，首次正文单列；E2E 从请求发出计至完整响应流结束。吞吐包含思考 tokens。

**2026-11-21 的 B200 完整 Strix 扫描采用非流式请求，没有 TTFT 测量；上表是独立基准，不能当作完整扫描指标。** 每档仅 12 个样本，P95 仅供参考；与历史实验及 InferenceX 的预算、缓存、硬件和负载不一致，不能直接排名或据此计算 MTP 加速比。Codex 对话断流仍未证实修复。

证据：[完整扫描摘要](reports/glm53-superagent/full-20261121T033400Z/README.md)、[结构化汇总](reports/glm53-superagent/full-20261121T033400Z/progress-summary.json)、[流式指标](reports/glm53-superagent/full-20261121T033400Z/stream-metrics-public.jsonl)。

### 补充完整扫描（2026-11-21）

| 场景 | 扫描耗时（秒） | 成功模型请求 | 工具调用 | 请求平均 / P95（秒） | 待核验发现 |
| --- | ---: | ---: | ---: | ---: | ---: |
| AgentcoreShell deep | 120 | 66/66 | 66 | 1.829 / 4.511 | 1 |
| Superagent 前端与部署 | 781 | 575/575 | 559 | 2.847 / 8.985 | 28 |

两次扫描均完成，采用自建 GLM-5.3、TP8 和 MTP，顺序执行。请求延迟为非流式调用的 E2E，无法从中推导 TTFT；发现尚未独立核验，不与其他扫描相加为独立漏洞总数。详见[补充扫描摘要](reports/glm53-additional-full/20261121T095600Z/README.md)。

## 历史测试结论摘要（2026-11-20）

- **EC2 自建模型仓库审计**：使用 `zai-org/GLM-5.3`、SGLang、`p6-b200.48xlarge`（8×B200，ap-south-1 Spot），扫描 [agentcore-superagent-update](https://github.com/milan9527/agentcore-superagent-update/tree/0a20b8b14ab9abdf7301ec1e475be2d6dc2effde)。本轮不是 Bedrock 托管调用。
- **四个 Strix 场景完成**：认证、路径、Webhook、工具，共 770 次成功模型请求，产生 **32 条原始待核验发现**，含重复项。四次退出码均为 2，完成依据是扫描产物的 `scan_completed=true`。
- **核验结果**：WebSocket 未鉴权订阅在原始网关的隔离本地环境复现，仅使用已知合成 ID 和事件；没有证明公网部署可利用。ZIP 路径穿越在 Python 3.9.25 测试分支未复现，与模型报告主张矛盾。其余发现仍待独立验证。
- **输出预算与稳定性**：独立流式源码审计采用 32768 输出预算、low reasoning，40/40 请求正常结束且有正文，无错误、截断或仅思考输出；这不代表漏洞结论正确，也不保证更大任务永不耗尽预算。
- **对话断流仍未证实修复**：Codex 的 `stream closed before response.completed` 与自建 GLM 链路不同，不能用上述 40 次成功请求宣称修复。
- **历史资源收尾**：AWS 已确认 GPU 实例 `stopped`，两块 EBS 保留并继续产生存储费用。

### 新增独立对照：精简输出与 MTP

三组共 120/120 次正式请求完成，无错误或截断。下表为 GPU localhost 实测，每格 20 次；两项优化分别与同一新基线比较。

| 并发 | 基线 E2E 均值 | 精简输出 E2E 均值 | MTP E2E 均值 | MTP TPOT 降幅 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 19.65 秒 | 15.78 秒（−19.7%） | 8.64 秒（−56.0%） | 57.6% |
| 2 | 19.64 秒 | 17.24 秒（−12.2%） | 9.89 秒（−49.6%） | 53.2% |

MTP 明显加速生成，但并发 2 TTFT p95 从 0.115 秒升至 0.930 秒。精简指令主要减少思考 tokens，正文字符数反而增加约 35%–37%。抽查 24 份回答仍发现错误和前提遗漏，不能声称质量无损。本轮为源码审计推理对照，没有测完整 Strix 工具循环的加速比。详见 [实验协议](reports/glm53-superagent/ABLATION-PROTOCOL.md) 与 [质量核验](reports/glm53-superagent/ABLATION-QUALITY.md)。该历史实验完成后 GPU 曾停止；2026-11-21 本轮测试时已重新启动并保持运行。

### 历史流式测试（SSM 隧道）

| 并发 | 正式请求 | TTFT p50 / p95（秒） | 首次正文 p50 / p95（秒） | E2E p50 / p95（秒） | 聚合输出 tokens/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 20 | 0.353 / 1.019 | 7.131 / 15.504 | 18.819 / 31.819 | 127.19 |
| 2 | 20 | 0.339 / 0.400 | 7.330 / 18.137 | 19.135 / 37.275 | 236.18 |

TTFT 包含首个思考/内容/工具增量；首次正文单列。吞吐量包含思考 tokens，按批次总输出除以墙钟时间计算。测试经过 SSM 隧道，重复输入可能命中缓存，每个并发档仅 20 个样本；与 InferenceX 协议不同，不能直接比较排名。历史 B200 Strix 非流式扫描未测 TTFT，上表来自另外的只读源码审计请求。

完整环境、指标定义、限制与证据见 [详细测试报告](reports/glm53-superagent/RESULTS.md)；[HTML 报告](reports/glm53-superagent/index.html) 可下载后在浏览器打开（GitHub 文件页通常显示源码，未配置 Pages）。

### H200 与 B200 对照（2026-11-22）

东京 Spot `p5en.48xlarge`（8×H200）已完成 GLM-5.3 工具调用验证及 24 个正式流式审计请求，无错误或截断。并发 1 / 2 的平均 E2E 为 **13.740 / 15.407 秒**，聚合输出吞吐为 **203.9 / 342.0 tokens/s**；相比此前 B200，吞吐低约 23%，E2E 长约 34%–39%。测试网络路径、输出长度和 H200 内核调优配置存在差异，不能直接视为硬件性能差距。该独立基准是离线源代码审计推理对照，完整 Strix 扫描结果另列。

详见 [H200 对照报告与原始证据](reports/glm53-h200-comparison/README.md) 和 [HTML 报告](reports/glm53-h200-comparison/index.html)。

HTML 与 Markdown 共用报告源，重新生成：

```bash
uv run scripts/render_report.py
uv run scripts/render_gpu_comparison.py
```

本地虚拟环境、原始会话数据库及运行日志不提交。上游 Strix 的源码及许可证见 `strix-src` 子模块。
