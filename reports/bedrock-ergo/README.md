# Bedrock Ergo 接入验证（2026-12-19）

模型：`amazon.ergo-1.0`，推理配置：`global.amazon.ergo-1.0`，API 区域：`ap-south-1`。保留 GPU GLM-5.3 和 Bedrock GLM-5.3，新增独立的 Ergo 选项。

- 默认服务层：最小文本请求返回 `ThrottlingException`（Too many tokens）。这是本次账号/时段的调用结果，不能据此认定模型不支持默认服务层。
- Flex：文本请求返回 `OK`；通过项目固定版本的 Strix → OpenAI Agents SDK → LiteLLM → Bedrock Converse 发起工具调用，工具返回 42，模型最终输出 `42`。
- 配置：`LLM_EXTRA_BODY={"max_tokens":8192,"service_tier":"flex"}`，使用现有补丁把标准 Bedrock 参数传到 LiteLLM 顶层；AWS 凭据链认证。
- 控制台 23 项测试、Runtime 16 项测试、前端构建及 Lambda 打包通过。测试覆盖旧 GLM 路径、新模型选择、工具子进程环境、共享队列上限和 Bedrock 不延长 GPU 租约。

脱敏调用结果见 [validation.jsonl](validation.jsonl)。复现命令：

```bash
bash setup-strix.sh
strix-src/.venv/bin/python scripts/check-bedrock-ergo.py
# 仅测试 Flex
strix-src/.venv/bin/python scripts/check-bedrock-ergo.py --tier flex
```

已部署到 https://dddps7roghlvq.cloudfront.net/ 。API 修订版 13、Worker 修订版 9、Runtime 版本 12 均已稳定运行，DEFAULT 端点指向版本 12；后续目标列表变更见控制台部署记录。

线上 Ergo Flex 通过 ECS（28 秒）和 AgentCore Runtime（74 秒）分别完成只读 README 自检，两个任务均成功退出、生成报告，在线读取报告返回 HTTP 200。Chromium 验证登录、三个模型选项、两种执行引擎及 390px 布局通过，无脚本错误。GPU 始终停止，任务租约已释放。脱敏部署证据见 [deployment.json](deployment.json)。

这些自检验证模型、工具和报告集成，不代表完整漏洞覆盖或漏洞结论准确率。

2026-12-19 后续更新：取消目标白名单，原列表改为可选常用目标建议，API 更新至修订版 14。六种引擎/目标类型组合的线上校验通过；未列入原列表的本站首页 Ergo 只读自检 28 秒完成，报告读取成功。常用建议为空时仍可提交，浏览器验证通过。见 [目标限制移除部署记录](targets-deployment.json)。
