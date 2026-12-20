# Bedrock GLM 5.3 与 Ergo：同仓库扫描对比（2026-12-19）

目标：`https://github.com/milan9527/agentcore-superagent-update`。数据来自线上任务记录与原始报告，扫描日期均为 2026-12-19（UTC）。

本轮 Ergo 总耗时短约 9.8%，Strix 记录的成本低约 35.0%；GLM 提交的发现更多，覆盖收尾更完整。两者有互补发现，不能把 56 对 40 直接解释为检出率或准确率差距。

## 任务与性能

| 指标 | Bedrock GLM 5.3 Flex | Bedrock Ergo 1.0 Flex |
| --- | ---: | ---: |
| 开始时间 UTC | 14:30:12 | 12:52:01 |
| 任务 ID | `86035902-a76b-48e6-bd54-05fe242b1886` | `b5c28913-b138-47e7-a47f-6f00a14f6bfb` |
| 引擎 / 模式 / 范围 | ECS / standard / full | ECS / standard / full |
| 用户追加说明 | 空 | 空 |
| 任务状态 / 退出码 | completed / 2 | completed / 2 |
| 总耗时 | 3,774 秒，62 分 54 秒 | 3,404 秒，56 分 44 秒 |
| Strix 记录成本（美元估算） | 32.45 | 21.08 |
| 成功模型请求（不含预检） | 1,078 | 976 |
| 成功预检请求 | 1 | 1 |
| 记录到的失败 / 重试请求 | 0 / 0 | 0 / 0 |
| 单次请求平均延迟 | 9.528 秒 | 16.395 秒 |
| 单次请求 P50 / P95 | 4.660 / 35.001 秒 | 10.438 / 50.331 秒 |
| 工具调用 | 1,178 | 2,335 |
| 实际记录的 Agent（含根 Agent） | 10，全部 completed | 19，17 completed、2 stopped |
| 输入 tokens（含缓存读取） | 133,837,178 | 224,783,728 |
| 缓存读取 / 输入 tokens | 92.36% | 96.09% |
| 输出 tokens | 919,128 | 1,204,415 |
| 单次输出上限配置 | 32,768 | 8,192 |

退出码 2 表示发现达到 fail-on 阈值，不是执行失败。请求指标按 `llm_requests` 中带 Agent ID 的成功调用计算，排除一条预检；所有 TTFT 字段为空，不推算首 token 延迟。模型请求可并行，不能用平均请求延迟乘请求数得到总耗时。

Ergo 本次总耗时更短，但单次请求平均延迟更长，工具调用约为 GLM 的 1.98 倍，Agent 数量也更多，反映不同的任务拆分与并行安排，不能认定 Ergo 单次推理更快。Ergo 有 15 次输出恰好达到 8,192 tokens；记录未提供足够的结束原因，不能把它们全部判为截断。

成本来自 `run.json.llm_usage.cost`（Strix/LiteLLM 记录），未与 AWS 账单核对；Flex 折扣与缓存计价是否完全对应账单未独立核验。因此 35.0% 是记录值的差异，不能直接当成实际账单节省比例。

## 发现与完成度

| 指标 | GLM 5.3 | Ergo |
| --- | ---: | ---: |
| 全部报告条目 | 56 | 40 |
| Critical / High / Medium / Low / Info | 4 / 16 / 26 / 5 / 5 | 3 / 20 / 16 / 1 / 0 |
| 去掉 Info 后 | 51 | 40 |
| 业务代码类 / 依赖 CVE 类 | 42 / 14 | 30 / 10 |
| 依赖报告中的 reachable / not_reachable | 10 / 4 | 10 / 0 |
| 删除重复报告 | 0 | 3 |
| coverage.complete | true | false |
| coverage.gaps | 3 | 15 |
| needs_follow_up 条目 | 1 | 5 |

业务代码类按扫描器 `finding_class=dynamic` 计数；该标签并不保证每条都执行了动态验证。例如 GLM 的 WebSocket 和注册问题说明中明确写了仅源码审查。

GLM 的 56 项包含 5 项 Info，其中 4 项是记录为不可达的依赖问题；两者认为可达的依赖条目数量都是 10。Ergo 将知识库/RAG 等报告合并，并删除 3 项重复，因此发现数量还受报告拆分方式影响。

### 为什么 Ergo 的覆盖标记未完成

**Ergo 的扫描任务已经完成，报告已生成；`complete=false` 指的是覆盖完整性。** 原始 `strix.log` 记录了两次 Agent 主动调用 `stop_agent`：

| 时间（UTC） | 被停止的子任务 | 日志中的停止原因 |
| --- | --- | --- |
| 13:18:05 | Workspace Symlink Verifier（符号链接复核） | “Findings and coverage are complete; remaining review is redundant.” 即认为已有发现和覆盖足够，剩余验证重复。 |
| 13:46:13 | Residual SCA Resolver（剩余依赖复核） | “Time budget reached; residual dependency rows will be closed from existing evidence and marked appropriately.” 即以时间预算为由，决定根据已有证据收尾。 |

这是 Agent 自己的收尾决定。状态记录中的 `budget_stopped`、`reserve_stopped`、`budget_paused`、`operator_paused` 均为 false，任务也未触及控制台 120 分钟上限，未记录到模型调用失败。

Strix 的覆盖计算会把任何 `stopped` 子任务视为未完整结束，不会因停止理由是“重复工作”而豁免。规则见固定版本的 [coverage.py](https://github.com/usestrix/strix/blob/a1ccf777d80e812edf23fc8b82bdc17def6143ac/strix/report/coverage.py#L334)。这解释了为什么任务状态为 `completed`，覆盖完整性仍为 false。

Ergo 的 15 个 gaps 包含 5 项待跟进、3 个未记录风险类别和 7 个 Agent 未登记覆盖的记录，不等于 15 个遗漏漏洞。GLM 的 `complete=true` 也不代表穷尽覆盖：它仍有 3 个 gaps，其中 1 项依赖分析待跟进。

## 内容互补与分级差异

两者都报告了认证配置、租户隔离、workflow eval、npm 生命周期执行、workflow SSRF、公开 webhook/WebSocket 等风险。

| 对比方向 | 报告中的代表性条目 |
| --- | --- |
| GLM 额外报告或重点展开 | OAuth 回调反射型 XSS（G-0006）、RAG PDF 提取命令注入（G-0044）、部署默认管理员凭据（G-0003）、MCP stdio 执行（G-0018）、ws/sharp 依赖可达性 |
| Ergo 额外报告或重点展开 | workspace 符号链接/相邻目录隔离（E-0018、E-0021）、skill localPath 文件读取（E-0013）、Cognito 成员关系回退（E-0040）、用户组技能/MCP 授权（E-0041） |
| 同类风险分级不一致 | WebSocket：GLM Low 3.7（G-0013），Ergo High 7.5（E-0039）；本地注册加入已有组织：GLM High 8.2（G-0010），Ergo Critical 9.1（E-0026） |

G/E 分别表示 GLM/Ergo，数字对应原始 `vuln-xxxx`。这里只列代表性差异，未做全部条目的独立复测或严格根因去重，也未独立核验各 CVE 的公告与可达性结论。

WebSocket 分级差异有具体原因：GLM 将执行 UUID 难以获知作为降低严重度的前提，且仅做源码审查；Ergo 记录了实际网关的本地 WebSocket 验证，但同样假设攻击者能够获得执行 UUID。两者的证据强度与前提不同，需要按实际部署复核，而不是直接采用更高分级。

## 适用判断与限制

这次记录支持将 Ergo 作为成本估算较低、并行验证积极的首轮选择；GLM 在本轮的覆盖收尾和部署/依赖风险分析更完整，适合做补充复核。对重要项目，应合并两者的候选发现，按根因去重，先复核共同的高影响问题，再补 Ergo 未完成的覆盖项。

这不是严格的同条件模型基准：每个模型只有一次样本；虽然同日、同仓库、同执行引擎、同 standard/full 模式及相同指令，但检查到的 run 元数据未保存仓库提交 SHA，输出预算也不同。发现数量、严重度和 coverage 标记均由扫描器产生，不是独立确认的安全结论。

结构化指标及原始 S3 产物键见 [comparison.json](comparison.json)。原始报告可能包含敏感信息，本目录只保存汇总。
