# Strix on AgentCore Runtime microVM

独立的部署适配，构建时应用仓库现有的 Bedrock 参数与上下文补丁，保留上游固定版本。Strix 控制器、扫描工具、Caido 在同一个 AgentCore Runtime 会话 microVM 中运行，通过 UnixLocal backend 执行工具，不需要 Docker daemon 或 Docker socket。

新增按任务选择模型：`model_provider` 为 `gpu`（兼容旧请求及部署的模型配置）、`bedrock`（GLM-5.3 Flex）或 `bedrock-ergo`（Ergo 1.0 Flex）。兼容旧版 `provider` 字段，两个字段同时提供时必须一致。两种 Bedrock 模型均使用 `ap-south-1` 端点和全球推理配置；模型设置仅传给扫描子进程，报告上传仍使用 Runtime 自身的区域。Ergo 无需 GPU；适配镜像及模型调用权限已部署，Runtime 版本 12 的只读工具与报告自检通过，见 [Ergo 部署验证](../reports/bedrock-ergo/README.md)。

部署区域为孟买 `ap-south-1`，CloudFormation stack 为 `strix-agentcore-microvm`。Runtime 使用私网连接现有 GPU EC2 `i-0b33a1d2ee1a2065f` 上的 GLM-5.3，模型地址为 `http://172.31.46.222:8000/v1`。部署与验证状态见 [deployment.json](deployment.json)。

Runtime ARN：`arn:aws:bedrock-agentcore:ap-south-1:632930644527:runtime/strix_microvm-XyCxJLGrBM`。

```text
调用方 → AgentCore Runtime /invocations
         └─ 每会话独立 microVM
            ├─ HTTP 控制服务（8080）
            ├─ Strix → 外部 OpenAI-compatible 模型
            ├─ UnixLocal 工具执行 + Caido（127.0.0.1:48080）
            └─ 扫描报告 → S3
```

隔离边界是 Runtime microVM。UnixLocal 不提供控制器与工具之间的额外隔离：工具与控制器共享用户、文件系统和可访问的凭据，因此请使用专用模型密钥和受限 Runtime IAM role。仅对已授权的目标执行扫描。

## 构建

在仓库根目录执行。正式部署应从当前 Strix 源码构建工具镜像，并生成 ARM64 镜像：

```bash
docker buildx build --platform linux/arm64 \
  -f strix-agentcore-microvm/Dockerfile.sandbox \
  -t strix-sandbox:microvm --load strix-src
docker buildx build --platform linux/arm64 \
  -f strix-agentcore-microvm/Dockerfile \
  -t strix-agentcore:microvm --load .
```

需要 ARM64 构建节点或配置好的 QEMU。把最终镜像推送到部署区域、同账号的 ECR 仓库，部署时优先使用 digest URI。镜像必须满足 Runtime 的镜像大小限制（10 GB）。

`Dockerfile.sandbox` 基于上游工具镜像，禁用可选的 systemd 包及推荐依赖安装，并设置离线容器环境；服务由 `entrypoint.sh` 启动。这样避开 Kali systemd 包在 CodeBuild ARM 容器中的安装失败。`buildspec.yml` 在 AWS ARM64 CodeBuild 节点构建两层镜像、检查架构和大小并推送 ECR。

## 部署

`template.yaml` 创建 Runtime、受限执行角色及保留删除策略的报告 S3 bucket。使用默认 microVM 运行方式，没有配置 Instances capacity provider。

部署参数：

| 参数 | 内容 |
|---|---|
| `ImageUri` | ARM64 ECR 镜像 URI |
| `Model` | LiteLLM 模型名，例如 `openai/glm-5.3` |
| `ModelBaseUrl` | Runtime 能访问的 OpenAI-compatible API 地址；可留空先验证部署 |
| `ModelSecretArn` | Secrets Manager secret ARN，JSON 字段为 `api_key`；私网无鉴权模型可留空 |
| `VpcSubnets` | VPC 模式的私有子网 ID，逗号分隔 |
| `VpcSecurityGroup` | Runtime 安全组 ID；留空则使用 PUBLIC 网络 |

可通过 CloudFormation 控制台上传模板；需要确认创建 IAM 资源。密钥通过 CloudFormation 动态引用注入环境，部署身份需要读取 secret 的权限（自定义 KMS key 还需解密权限）。应用不读取或输出 secret；密钥轮换后需要更新 Runtime 环境。

孟买部署采用 `VPC` 网络。[network-mumbai.yaml](network-mumbai.yaml) 创建两个私有子网、NAT 和 Runtime 安全组，并仅允许 Runtime 安全组访问 GPU 的 8000 端口。GPU 实例需要单独启动；Runtime 不会自动启动 GPU。调用方需要 `bedrock-agentcore:InvokeAgentRuntime` 权限。

GPU 安装 [glm53-idle-stop.service](glm53-idle-stop.service) 和 [gpu-idle-stop.py](gpu-idle-stop.py)，每 10 秒读取 SGLang 请求和队列指标；连续 600 秒无模型请求活动后执行系统关机，EC2 的 shutdown behavior 已设置为 stop。使用请求数、输入和输出 token 的计数变化识别两次轮询之间的短请求，排除后台调度和 CPU 计数。模型加载期间和指标不可用时不计为空闲。健康检查不算模型请求活动；此策略也不以 SSH 活动作为保活信号。

## 调用

调用环境需要 boto3 和 AWS 身份。以下命令从仓库根目录执行：

```bash
python strix-agentcore-microvm/invoke.py \
  --region REGION --runtime-arn RUNTIME_ARN \
  --target https://YOUR_AUTHORIZED_TARGET
```

使用 Ergo 时追加 `--model-provider bedrock-ergo`；Bedrock GLM 使用 `--model-provider bedrock`，省略时保留原有 GPU 路径。

保存 stderr 输出的 session ID；后续查询必须使用同一 ID：

```bash
python strix-agentcore-microvm/invoke.py \
  --region REGION --runtime-arn RUNTIME_ARN --session SESSION_ID --action status
python strix-agentcore-microvm/invoke.py \
  --region REGION --runtime-arn RUNTIME_ARN --session SESSION_ID --action result
python strix-agentcore-microvm/invoke.py \
  --region REGION --runtime-arn RUNTIME_ARN --session SESSION_ID --action cancel
```

`start` 立即返回，扫描在后台运行。每个会话只接收一次扫描，同一个 `request_id` 重试返回现有状态。新扫描使用新会话。`result` 返回状态和 S3 artifact URI，不直接返回报告正文。

直接调用 `/invocations` 支持：

```json
{
  "action": "start",
  "request_id": "11111111-1111-4111-8111-111111111111",
  "targets": ["https://YOUR_AUTHORIZED_TARGET"],
  "scan_mode": "quick",
  "timeout_seconds": 3600,
  "instruction": ""
}
```

支持 quick / standard / deep，最多 10 个 HTTP(S) URL，包括 GitHub 仓库、Web 和 API 目标。控制台的 ECS 与 AgentCore 入口均校验地址格式并要求确认测试授权，不限制目标必须出现在管理员列表；GitHub 仓库名称保留输入大小写。仓库克隆后通过只读源目录授权导入 microVM 工具工作区。扫描超时上限 7 小时，Runtime 会话寿命 8 小时。扫描期间 `/ping` 返回 `HealthyBusy`。完成或取消后导出报告；不上传 `.state`、符号链接及适配器的 `scan.log`；Strix 报告目录中的 `strix.log` 随报告上传。会话回收后本地状态丢失，持久报告从 S3 读取。

使用非特权工具模式，例如 `nmap -sT`。依赖 raw socket、NET_ADMIN、嵌套 Docker 的工具流程不属于此适配的支持范围。进程退出 0 或 2 记为 completed，仍需检查实际报告确认扫描覆盖和模型调用结果。

## 验证

```bash
strix-src/.venv/bin/python -m unittest discover \
  -s strix-agentcore-microvm/tests -v
```

测试覆盖真实 UnixLocal 命令执行、会话幂等、输入拒绝、取消、超时及报告筛选。完整云端测试使用本账号内的临时合成 SQL 注入测试应用。

本地验证：13 项测试通过（含仓库源目录授权、空闲停机的时间阈值、短请求、排队、遥测缺失及健康检查行为），`cfn-lint` 模板检查通过。使用缓存的 `strix-sandbox:1.4.1` amd64 镜像完成适配镜像构建，并在移除全部 Linux capabilities、禁止提权的容器中验证健康检查、状态接口、CLI 加载及真实工具命令执行。

云端构建：AWS CodeBuild 从当前源码成功构建 ARM64 工具及适配镜像，推送到孟买 ECR。部署使用固定镜像 digest。早期弗吉尼亚部署通过了状态接口测试；孟买 Runtime 已为 READY，GLM-5.3 的工具调用测试返回 42；完整扫描成功识别临时测试应用中的 SQL 注入（High），8 个报告文件已持久化到 S3。临时站点、端口规则及扫描会话已清理。停机验证结果以 `deployment.json` 为准。

参考：[Runtime 容器协议](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-http-protocol-contract.html)、[CloudFormation Runtime](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-bedrockagentcore-runtime.html)。
