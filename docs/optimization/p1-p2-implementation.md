# P1/P2 国内适配实施记录

日期：2026-12-10  
基线：ThingsBoard CE v4.3.1.9（`d13c25a6f73880a6a4cd65fe5bcac981cda822b7`）。本工作与 P0 构建、外部依赖和更新服务验收并行；不擅自提升上游版本或改变许可行为。

## 当前进度

| 任务 | 已开展的工作 | 状态/下一项交付 |
| --- | --- | --- |
| TB-008 中文界面 | 补齐全部 472 个缺失键，新增中文键/参数校验及 CI | 源码实现及静态测试通过；待 UI 构建和人工走查 |
| TB-009 国内地图 | 核实腾讯地图及自定义瓦片真实配置，整理可用设置和验收 | 配置准备完成；实际地图来源、坐标系及授权待验证 |
| TB-010 国内通知 | 核实 REST 规则节点，确定复用边界及告警事件合同 | 接入方案准备，待选定实际通知渠道与沙箱 |
| TB-011 工业网关 | 核实 3.8.6/3.8.7 发布及依赖差异 | 版本筛选完成，待 TB 4.3.1.9 互操作实验 |
| TB-012 SSO | 核实 BASIC/CUSTOM mapper 等现有入口，明确业务身份映射 | 待确认实际身份源及权限设计 |
| TB-013 专有协议/视频 | 明确独立适配和视频/遥测边界、验收输入 | 技术准备，待厂商/设备/SDK |
| TB-014 信创 | 明确 OS/CPU/DB 组合验证门槛 | 技术准备，待目标组合 |
| TB-015 国内 AI | 核实 OpenAI 兼容 Provider 自定义 URL 入参 | 技术准备，待明确需求及目标服务 |

本记录不代表相关服务、设备或国内环境已经测试通过。未进行真实短信/IM 发送、联网地图调用、设备控制、付费模型调用或生产部署。

## TB-008 中文本地化

- 上游英文 9,962 个叶子键，原简体中文 9,499 个叶子键，9 个是已有中文额外键。缺失的 472 个分成通用及其他界面 111 个（包括 28 种语言的自称）、社区授权 117 个、IoT Hub 244 个。
- 全部缺失键已补齐；新增后简体中文 9,971 个叶子键，英文有对应中文键 9,962 个，缺失为 0。保留全部原 9,499 个键值，不修改英文资源、依赖、运行逻辑、品牌、许可或登记流程。语言名称、CARTO、JavaScript 等技术名称按需保留。
- 新增文本中插值变量、原有 HTML 标签及链接逐一与英文核对；所有共同键的插值变量一致。新增的许可说明只是上游界面文案的中文翻译，授权资格及条款以官方原文、实际许可为准。
- 新增 `tools/src/main/python/check_zh_locale.py`，检查 JSON 合法性、重复键、英文键覆盖、空值、数据类型、双大括号插值和 `$(...)` 参数一致；在 CI 中运行。不依赖第三方 Python 包。

  ```sh
  python3 tools/src/main/python/check_zh_locale.py
  ```

- 本次实际静态验收：检查全部 9,962 个英文键及参数通过；用隔离副本分别制造缺失键、删除插值、空值，检查均返回非零；恢复后通过。未运行 Angular 编译或浏览器人工测试。
- 下一步：在已构建中文 UI 走查登录、设备、资产、遥测、告警、规则链、租户/客户、仪表板及实际选用的 IoT Hub 页面，核对术语、长文案换行、时间/单位和危害性操作告警；原先英文与中文值相同的 213 个键需区分协议、品牌、固定输入短语和真正漏译，不机械批量替换。

## TB-009 国内地图

源码依据：[地图配置模型](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/ui-ngx/src/app/shared/models/widget/maps/map.models.ts)、[地图图层实现](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/ui-ngx/src/app/modules/home/components/widget/lib/maps/map-layer.ts)。该版本已包含 Tencent（普通、卫星、地形）和 Custom 选项；腾讯通过现有图层插件加载，源码包含供应商归属声明，但不证明实际授权、国内访问、合规或坐标准确性。自定义图层默认仍是 OpenStreetMap URL，使用时必须明确替换成经批准的来源。

图层配置示例（为类型字段示例，不是完整仪表板导入包）：

```json
{"provider":"tencent","layerType":"Tencent.Normal"}
```

或根据授权的内网/国内瓦片配置填写真实 URL 和归属说明：

```json
{"provider":"custom","tileUrl":"https://tiles.example.invalid/{z}/{x}/{y}.png","customAttribution":"地图提供方要求的归属声明"}
```

验收：使用批准的地图源、合规的测试坐标，记录源坐标系与展示坐标系，核对 3 个已知测试点、缩放、轨迹、网络请求和归属信息。原始设备坐标单独保留；确需转换时使用符合所用地图服务要求的方式，不在不了解数据坐标系时进行固定偏移。无需为现有适配重复开发腾讯插件；实际需要高德或其他供应商时另行确认授权、API 与覆盖后实现。

## TB-010 国内通知

源码依据：[短信供应商工厂](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/java/org/thingsboard/server/service/sms/DefaultSmsSenderFactory.java)、[通知类型](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/common/data/src/main/java/org/thingsboard/server/common/data/notification/NotificationDeliveryMethod.java)、[REST 规则节点配置](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/rule-engine/rule-engine-components/src/main/java/org/thingsboard/rule/engine/rest/TbRestApiCallNodeConfiguration.java)、[REST 规则节点](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/rule-engine/rule-engine-components/src/main/java/org/thingsboard/rule/engine/rest/TbRestApiCallNode.java)。已有短信为 AWS SNS、Twilio、SMPP，未发现直接原生国内短信和企业微信/飞书/钉钉的通道类型；但 REST 节点已支持 POST、headers、超时、并发、凭据和响应处理。优先复用，不重写通知核心。

第一批共用业务出口：设备告警 → 规则链 → 业务通知出口。先统一事件字段（源告警标识、租户授权上下文、类型、严重性、状态和事件时间），使用不含客户敏感内容的合成事件测试。通道适配器按实际需求实现，独立处理供应商签名/模板/授权、回执、节流、重试和幂等。通道密钥只在受控配置中保存，不提交代码或规则链导出。

REST 节点关键字段示例（仅供模拟环境，不可直接作为完整导入配置；生产需配置认证及授权 HTTPS 服务）：

```json
{
  "restEndpointUrlPattern": "https://notification.example.invalid/v1/events",
  "requestMethod": "POST",
  "headers": {"Content-Type": "application/json"},
  "readTimeoutMs": 5000,
  "maxParallelRequestsCount": 4,
  "ignoreRequestBody": false
}
```

验收：先在自有模拟接收端核对一个告警事件的内容、成功/失败响应、状态关联、重复事件处理与数据存储独立性。再用批准的渠道测试账号核对实际短信/IM 回执；没有渠道选择、真实凭据和授权前不请求第三方发送服务。

## TB-011 工业协议与 IoT Gateway

ThingsBoard 服务器和独立 Python IoT Gateway 不是同一个版本体系。根据 2026-12-10 核对的原始发布记录、setup.py 与依赖清单：

| Gateway | 上游证据 | 对 4.3.1.9 的判断 |
| --- | --- | --- |
| [3.8.6](https://github.com/thingsboard/thingsboard-gateway/releases/tag/3.8.6) | Python >=3.10，tb-mqtt-client 1.13.14；[setup.py](https://github.com/thingsboard/thingsboard-gateway/blob/3.8.6/setup.py) 多个依赖未固定，测试依赖 tb-rest-client 未固定 | 先作为兼容候选而非已认证版本；需锁定真实解析依赖和测试 |
| [3.8.7](https://github.com/thingsboard/thingsboard-gateway/releases/tag/3.8.7) | 2026-12-01 发布，最低 Python 3.11；发布说明迁移 ThingsBoard REST Client 4.4，更多 Gateway/连接器依赖精确固定；[测试依赖](https://github.com/thingsboard/thingsboard-gateway/blob/3.8.7/tests/requirements.txt) 明确 tb-rest-client==4.4 | 不直接升到最新版；4.4 REST 客户端的迁移不证明与 TB 4.3.1.9 不兼容，也不证明兼容。另行评测 |

下一步：先在独立网关的隔离环境固定 Python、网关 tag/commit、依赖及镜像/包摘要，优先通过官方提供的 MQTT 网关接口和实际所需 Modbus、OPC-UA 或 BACnet 连接器测试。使用合成设备点表，小批量上报已知时戳/数据值（包括断开恢复），核对 TB 设备注册、遥测、告警、数据一致性。验证通过后记录实际版本及设备型号才纳入稳定部署基线；不要为了追新版本改动服务器依赖。

## TB-012 统一认证

[OAuth2 mapper](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/java/org/thingsboard/server/service/security/auth/oauth2/OAuth2ClientMapperProvider.java) 已有 BASIC、CUSTOM 以及特定身份源 mapper，不能推定已有国内企业 OAuth/身份平台的完整对接。先明确业务租户与 TB Tenant/Customer 对应关系、账号创建和注销权威来源、统一登录退出和权限映射；若项目只使用 TB 原生登录，首期无需额外接入 SSO。实际身份源、租户策略、域名、回调和授权需由项目确认。

验收：在授权隔离环境用合成身份及两个租户测试正常登录、用户映射、权限、停用及变更，记录 RBAC/业务权限边界。真实身份源配置不得出现在公开仓库。

## P2 适配：准备与启动条件

| 事项 | 可立即开展的基础准备 | 实施所需输入 | 验收门槛 |
| --- | --- | --- | --- |
| TB-013 专有协议与视频 | 维护独立厂商适配边界；TB 统一设备 ID、状态、告警/媒体引用，不直接承担视频流与录像服务 | 具体厂家、型号、固件、正式协议/SDK、使用授权；需要的流/录像/事件功能 | 在批准环境真实对接，核对设备状态/事件与授权视频引用；只承诺实测型号 |
| TB-014 信创 | 以 CE 固定基线、Linux + PostgreSQL 为对照，建立软硬件组合测试表 | 指定 OS 版本、CPU 架构、DB 厂家与版本、采购和兼容要求 | 构建/安装、SQL 初始化迁移、设备接入、遥测与告警、查询、备份恢复及约定负载；不以“Java 跨平台”替代实测 |
| TB-015 国内 AI | 核实 [OpenAI Provider](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/common/data/src/main/java/org/thingsboard/server/common/data/ai/provider/OpenAiProviderConfig.java) 与 [模型配置实现](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/java/org/thingsboard/server/service/ai/Langchain4jChatModelConfigurerImpl.java) 支持自定义 Base URL；优先复用现有 API 配置，AI 不参与核心遥测必要链路 | 实际使用场景、国内模型或本地服务版本、接口/费用、数据出境边界 | 先以合成样本与模拟服务验证输入输出、超时及降级；正式验证实际接口并记录成本与数据去向 |

P2 并非全部立即改造：目前没有足够的真实硬件、数据库、认证或 AI 目标信息，不能写出无证据的兼容承诺或随意替换上游依赖。待一个目标项目确定，优先在样板环境验证真实组合。P1 的中文改造不依赖这些前置条件。

## 联动 TB-003：其他外部依赖

中文资源复查发现本基线包含独立 IoT Hub 和 Community Grant 登记界面。[配置文件](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/resources/thingsboard.yml) 中 `IOT_HUB_BASE_URL` 默认为官方 IoT Hub，`COMMUNITY_GRANT_ENABLED` 和 `COMMUNITY_GRANT_BASE_URL` 属于独立的可选社区授权登记功能。它们不是普通版本检查的 URL，不能把自建更新服务视为所有外部服务的替代。对隔离部署审查实际联网需求；未使用可选登记流程时据 CE 官方支持的配置治理，不代建或模拟官方许可门户、修改许可验证或签名。实际授权或升级按上游规定执行。未跑联网观测，不能宣称所有外部依赖均已关闭。

## 下一轮执行顺序

1. P1 中文 PR 合并前完成静态门禁与实际 UI 验收。
2. 独立推进地图、网关和通知模拟验收，优先使用真实项目将用到的设备、地图或通道；同时等待 P0 构建验收。
3. P1/P2 未指定目标的适配按实际项目安排，不阻塞稳定的基础物联网能力，不编造测试结果。
