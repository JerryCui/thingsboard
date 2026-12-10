# P1/P2 并行落地：国内通知与原生互操作验收

基线：P0 已合入 master（60aef350afd4207，CE 4.3.1.9）；本批没有新增 Maven/Yarn 依赖、没有修改 TB 生产核心。独立配置和模拟验收优先，未经授权不连接真实客户、设备、群聊、付费 API 或生产服务器。

| 任务 | 本批实际交付 | 仍需实际输入/验收 |
| --- | --- | --- |
| TB-009 国内地图 | Tencent/Custom 图层配置样本和坐标/授权验收 | 批准的地图来源、实际坐标系及国内运行环境 |
| TB-010 国内通知 | 飞书签名群机器人、企业微信消息推送适配代码，9 项模拟/localhost 单测通过；稳定事件 ID 与状态回执 | 批准的真实群机器人、安全设置；短信、钉钉企业应用机器人按实际渠道另行接入 |
| TB-011 工业网关 | 新增双子设备 MQTT 网关注册、历史和最新值互操作测试 | 真实网关 Python/制品版本与目标 Modbus/OPC-UA/BACnet 型号 |
| TB-012 SSO | 原生 OAuth2 配置及租户用户映射回归 | 实际身份源、租户和账号生命周期 |
| TB-013 专有协议/视频 | 继续采用独立协议与媒体服务边界，未写无目标适配器 | 厂商、型号、固件、正式 SDK/协议及授权 |
| TB-014 信创 | 原生架构依赖核查，列出实际风险 | CPU/OS/DB 指定组合和现场验证 |
| TB-015 国内 AI | 新增 OpenAI 兼容 Base URL 配置断言，复用已有模型配置/保存测试 | 批准的供应商、模型/API 版本、数据分类、实际调用验收 |

## TB-010：独立通知适配器

TB 的 REST 规则节点调用自有通知入口，无需重写 TB 通知中心或把供应商 webhook 凭据嵌入仪表板。参考实现入口 `tools/src/main/python/cn_notification_adapter.py`，使用 Python 标准库，默认仅监听 loopback；同一个实例绑定一个租户和一个经过批准的群通知路由。不向外部服务发任何请求，除非部署方显式配置真实供应商地址、凭据并向已授权本地接口发布事件。

### 已支持

- 飞书自定义群机器人：正式 webhook 文本格式、秒级 timestamp 与官方 HMAC 签名，验收检查真实供应商响应的 code（不能拿 HTTP 200 直接当成功）。[官方指南](https://open.feishu.cn/document/client-docs/bot-v3/add-custom-bot?lang=zh-CN)。
- 企业微信消息推送/群机器人：官方群机器人示例中的文本 JSON 和 errcode 处理，真实 webhook key 从部署端配置获取。[企业微信官方示例](https://github.com/WecomTeam/RobotSample/tree/9915b81427ff7dc9b668d6a53a2e4f3e32336aac)；[开发文档](https://developer.work.weixin.qq.com/document/path/91770)（此次文档页面工具不可访问，接口证据来自官方代码示例）。
- 钉钉：官方开发者百科提示传统群自定义 Webhook 机器人存在下线安排，已建立的机器人不受影响；新对接应评估支持的应用机器人方式，不新增已提示淘汰的通道。[钉钉官方百科](https://open-dingtalk.github.io/developerpedia/docs/learn/bot/webhook/overview/)。
- 短信：原有 SMPP 继续保留，国内云短信按实际选定供应商、签名/模板、号码及回执要求适配，不承诺尚未对接阿里云或腾讯云短信。

### 接入配置

在自有授权服务环境中设置变量（真实值由 Secret 或部署工具注入，不提交仓库）：

| 变量 | 含义 |
| --- | --- |
| TB_NOTIFY_PROVIDER | feishu 或 wecom |
| TB_NOTIFY_WEBHOOK | 真实已授权供应商的官方 HTTPS webhook，仅允许对应指定域名/路径 |
| TB_NOTIFY_SIGN_SECRET | 飞书签名密钥，企业微信无需该字段 |
| TB_NOTIFY_TENANT_ID | 此实例唯一授权的 TB/业务租户路由 |
| TB_NOTIFY_TOKEN | 供 TB REST 节点认证的随机内部 Bearer token，至少 24 字符 |
| TB_NOTIFY_LEDGER | 只允许服务账号访问的独立持久文件位置，按租户/路由分开 |

在明确的测试部署环境启动（未配置凭据不能运行真实发送）：

```sh
python3 tools/src/main/python/cn_notification_adapter.py
```

默认 `127.0.0.1:8090`，可由平台使用已批准的 HTTPS 反向代理/内部服务入口。部署方需核实 TLS、访问范围、限流、秘密保管和日志脱敏；此参考实现未进行生产压力测试，不应直接暴露公网。

TB REST 规则节点 POST `/v1/events`，Content-Type application/json，Authorization: Bearer 由受控配置提供。合成事件示例：

```json
{"eventId":"synthetic-alarm-1-active","tenantId":"tenant-a","title":"测试告警","message":"模拟温度超限"}
```

事件 ID 必须稳定且唯一对应告警生命周期的某一次状态变化（不能为同一次重试生成新 ID）；租户与路由由授权服务映射。正文应使用最小必要通知信息，避免客户敏感数据或设备凭据。适配器不允许请求选择外部目标、不生成提及名单、不跟随 HTTP 重定向。小型持久通知记录仅保存事件 ID、内容哈希和结果，不保存正文、签名或 webhook；隔离文件需备份/保留管理，可由实际业务平台的已有持久化机制替代。重复同一事件不再发送；同一 ID 不同内容标记冲突。网络中断或发送后进程中断等不确定状态标记 unknown，不能盲目重发，也不能声称 exactly-once 到达。

- HTTP 200 + state=accepted 表示供应商接口确认接受，不表示操作人员已阅读或处理。
- HTTP 422 + rejected 表示供应商拒绝。
- HTTP 409 + unknown/conflict 要审核发送状态，不自动重试；重复已接受事件仍返回 accepted，duplicate=true。
- 401/403 为未授权或租户路由不符。

本次在隔离环境执行 9 项 Python 测试，包含飞书签名、企微 payload、供应商回执、重启后重复/冲突、进程中断状态、租户授权、正文限制、localhost HTTP 接口和重定向拒绝。全部通过，**所有供应商调用均为模拟；未发送真实消息**。实际群需按项目审核后进行一次授权发送验收。

## TB-009：国内地图

源码 v4.3.1.9 已有 Tencent 与 Custom 图层。保留平台原默认，不依据语言强制转换坐标或连接外部图层；在用户已批准地图来源时使用现有配置：

```json
{"provider":"tencent","layerType":"Tencent.Normal"}
```

或经批准的内网/国内瓦片服务：

```json
{"provider":"custom","tileUrl":"https://tiles.example.invalid/{z}/{x}/{y}.png","customAttribution":"实际地图提供方规定的归属声明"}
```

这是图层字段样例，不是完整仪表板导入包。没有实际地图授权及坐标来源前不声明国内定位已适配；选择合规的地图 SDK/转换服务，原始坐标与展示坐标分离，执行已知点位置/缩放/轨迹/归属及网络验收。

## TB-011 / TB-012：原生接口验收

新增 `P1GatewayAcceptanceTest`：合成 MQTT 网关产生两个名称不同的子设备，各自发送不同时间戳及值，读取两者独立历史与最新值并断言设备 ID 不同。它验证 TB 服务器端标准网关链路，不等同于外部 ThingsBoard IoT Gateway 进程及 Modbus/BACnet/OPC-UA 真实兼容。此前已核实 [3.8.6](https://github.com/thingsboard/thingsboard-gateway/releases/tag/3.8.6) 与 [3.8.7](https://github.com/thingsboard/thingsboard-gateway/releases/tag/3.8.7) 的依赖区别，后者迁移 REST Client 4.4；既不盲目升级，也不将其视为已兼容。实际网关选择要按真实设备固定制品/依赖，进行协同实验。

复用 `OAuth2ClientMapperTest`（正常用户匹配、租户边界及创建映射）、`Oauth2ClientControllerTest`（保存配置）。这是原生身份映射和配置测试，不是飞书/企微/钉钉或业务自有身份源实测。实际 SSO 需要合法授权身份源、回调域名及账号生命周期映射，不保存真实客户凭据。

## P2：技术验证边界

- 专有协议/视频：先确定厂商正式 SDK、设备型号、所需功能与实际权限；保留媒体流/录像和 TB 设备状态、告警与媒体关联分离，不编造厂商协议。
- 信创：基线源码 `application/pom.xml` 明确引用 linux-x86_64 Netty native epoll；`dao/pom.xml` 也有同 classifier，但属 test scope；`packaging/js/build.gradle` 中 Debian 包 arch=amd64；`msa/pom.xml` 和 `msa/tb/pom.xml` 确有 amd64/arm64 多架构制品构建命令。多架构构建声明不证明任意国产 CPU、操作系统、数据库已适配。首个真实组合需分别验证 Java native 库与网络路径（包括实际 fallback）、分发包架构、数据库初始化/迁移/时序和性能。不要擅自改 classifier 或替换 DB 驱动，必须在指定组合实测后才改。
- AI：新增 `P2OpenAiProviderConfigTest` 验证显式兼容 HTTPS Base URL 在配置对象中保留、不回退默认；复用已有模型配置及租户模型保存测试，不调用任何真实模型。源码具有外部端点安全校验，私网/localhost 服务可能不允许直接使用；须按安全和部署要求设计合法、受批准的接口，不关闭已有安全保护。选择实际国内供应商后再以合成非敏感样本验证模型 API、结构化输出、超时、费用与数据去向。

## 本批 CI

`p1-p2-acceptance.yml` 使用 P0 固定 Corretto 及依赖门禁，在独立环境运行通知合约及 8 项选定原生网关、SSO、AI 配置测试，检查真实 Surefire 报告中每个用例均执行而未跳过。实际 PostgreSQL 18 测试镜像 digest 仅为 fixture，非生产选型。已有 P0 回归门禁另行持续运行。

当前：原始 PR #3 head ce6dd21 的 9 项通知测试、8 项原生 Java/SQL 测试及 105 项 P0 回归均已通过；中文 PR #2 合入后本分支同步 master 并重新验收。在选定真实目标之前，测试仅证明模拟和原生接口能力。在选定目标和通过现场验收之前，各任务不得标记为完整交付。
