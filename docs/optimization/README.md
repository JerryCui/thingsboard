# ThingsBoard 优化与落地计划

> 用于长期维护 ThingsBoard 作为 BuildingBlock 物联网底座的优化事项。目标是降低后续项目的接入、部署、维护和验收成本，并在真实项目中验证通用能力；不为追求功能齐全而重构上游。

- 初版：2026-12-10
- 基础版本：ThingsBoard CE v4.3.1.9（Apache 2.0），[固定源码提交](https://github.com/JerryCui/thingsboard/commit/d13c25a6f73880a6a4cd65fe5bcac981cda822b7）。
- 当前阶段：P0 仓库级代码及 CI 验收完成，PR #1 已合入 master（60aef35），108 项测试及应用候选构建通过。真实国内部署、客户业务与最终现场验收尚未完成。P1 中文已完成代码与集成候选构建并合入 master（a041e83）；人工 UI 走查仍待。P1/P2 通知及原生互操作原始 CI 通过，PR #3 在此基础上复验。
- 证据范围：74 个选取的源码、配置和测试文件，非全量审计。依赖与功能以该提交为准，供应商、法规、版本支持期限等外部信息需要在实施时复核。
- 适配目标：中国大陆项目，包括公网部署和客户内网部署；具体行业、设备、客户、合规范围和性能指标待实际项目确认。

## 1. 优化原则

1. 保留官方核心能力与升级路径，优先使用配置、已有规则节点、REST API、IoT Gateway 和可独立维护的适配层；有证据表明无法满足需求时才修改核心。
2. 通用能力在本仓库维护；业务审批、工单等流程归业务系统，设备遥测和视频媒体分开。不同项目不重复开发同一接入能力。
3. 先验证单体部署与主流 Linux/PostgreSQL 基线；按实测负载、可靠性和客户要求决定是否采用 Kafka、独立服务、国产 OS/数据库等，不预设高可用集群。
4. 优先做影响交付和数据正确性的事项。每个任务必须有可重复的验收和成本/收益依据；源码存在某功能，并不表示已经通过实际测试。
5. 维护上游安全修复、许可证和升级差异。配置、测试样本、接口及发布说明一并维护。

## 2. 优化事项总表

优先级：**P0** = 第一阶段交付前必须验证；**P1** = 常见国内项目适配，依真实需求逐项实施；**P2** = 有明确需求或收益时再启动。优先级为初始建议，并非已经批准的实施范围。

状态：待验证 / 待实施 / 实施中 / 待验收 / 已完成 / 暂缓。下列事项均未完成实际部署与业务运行验收；「待实施」表示已确认配置/能力差异，不表示已承诺开发。

| ID | 优先级 | 事项 | 当前状态 | 预期产物 |
| --- | --- | --- | --- | --- |
| TB-001 | P0 | 国内构建、制品与部署可重复性 | 待验收（目标部署） | 固定版本部署基线、依赖清单、安装手册 |
| TB-002 | P0 | 消息可靠性、数据完整性和时间戳 | 待验收（目标部署） | 队列选型、端到端回归测试 |
| TB-003 | P0 | 国内网络与外部依赖治理 | 待验收（目标部署） | 出站依赖清单、隔离部署配置 |
| TB-004 | P0 | 安全、数据保护与项目合规 | 待验收（目标部署） | 安全部署基线、项目合规检查表 |
| TB-005 | P0 | 业务系统接入与租户/权限边界 | 待验收（目标部署） | API 接入规范、实体映射、接口回归 |
| TB-006 | P0 | 告警、命令状态及运维闭环 | 待验收（目标部署） | 告警模板、命令结果与闭环验收记录 |
| TB-007 | P0 | 基线版本与持续维护 | 待验收（目标部署） | 版本记录、升级和回退方案 |
| TB-008 | P1 | 中文界面、术语及本地格式 | 待验收（UI） | 中文核心路径检查、翻译修订 |
| TB-009 | P1 | 国内地图服务及坐标一致性 | 待验证 | 地图配置、坐标及授权验收 |
| TB-010 | P1 | 国内短信与企业 IM 通知 | 实施中（飞书/企微模拟通过） | 可复用通知适配层及回执测试 |
| TB-011 | P1 | 工业协议、网关和设备接入 | 实施中（网关原生测试通过） | 协议及设备兼容清单、接入模板 |
| TB-012 | P1 | 业务统一认证/SSO | 待验收（真实身份源） | 认证方案、账号与租户映射测试 |
| TB-013 | P2 | 专有设备协议与视频平台集成 | 待验证 | 按项目确定的边界与适配方案 |
| TB-014 | P2 | 信创环境兼容 | 待验证 | 按客户指定软硬件组合出具验证报告 |
| TB-015 | P2 | 国内 AI 服务可选适配 | 实施中（配置测试通过） | 按需验证模型接口、成本与数据边界 |

首批实施记录：[依赖版本一致性与自建更新服务](p0-dependency-update-service.md)。第二批：[可执行 P0 验收与部署基线](p0-acceptance.md)。P1/P2：[国内适配实施记录](p1-p2-implementation.md)、[通知和原生互操作落地](p1-p2-native-adapters.md)。依赖声明指纹以 [dependency-baseline.json](dependency-baseline.json) 为准，实际制品仍需核定。

## 3. 事项详细说明

### TB-001 国内构建、制品与部署可重复性（P0）

- **现状/风险**：Java 17 为源码编译目标，Spring Boot 3.5.15，Angular 20.3.34；Maven 依赖 Maven Central 和 ThingsBoard 仓库，前端构建工具配置 Node v22.23.4、Yarn 1.22.22。国内环境的访问速度和可用性可能影响首次构建、镜像拉取及安装，不能仅凭源码判断必然不可用。证据：[根 POM](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/pom.xml)、[前端 POM](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/ui-ngx/pom.xml)。
- **实施**：固定 JDK、构建工具、依赖/镜像及配置版本；从可信上游获取并校验制品，通过可信国内镜像或内部缓存交付。首期以 Linux + PostgreSQL + 单体应用为候选，不引入无实际需求的服务；准备数据库初始化、备份恢复及故障回退手册。
- **验收**：在目标国内网络的干净环境构建或使用可追溯制品安装、启动、登录、创建模拟设备并成功读取数据；具备缓存/离线交付要求时额外验证不依赖外网的安装。记录耗时、失败依赖、资源使用和可重复步骤。

### TB-002 消息可靠性、数据完整性和时间戳（P0）

- **现状/风险**：[默认配置](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/resources/thingsboard.yml) 为 monolith、in-memory 队列、caffeine 缓存和 SQL 时序存储（并非实际部署结论）；内存队列不自动保证进程故障后的消息持久性。遥测的历史、最新值、WebSocket 和计算字段有独立策略；设备协议应答或页面有值不等于历史数据已落库。证据：[MqttTransportHandler.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/common/transport/mqtt/src/main/java/org/thingsboard/server/transport/mqtt/MqttTransportHandler.java)、[DefaultTransportService.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/common/transport/transport-api/src/main/java/org/thingsboard/server/common/transport/service/DefaultTransportService.java)、[TbMsgTimeseriesNode.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/rule-engine/rule-engine-components/src/main/java/org/thingsboard/rule/engine/telemetry/TbMsgTimeseriesNode.java)、[DefaultTelemetrySubscriptionService.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/java/org/thingsboard/server/service/telemetry/DefaultTelemetrySubscriptionService.java)、[BaseTimeseriesService.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/dao/src/main/java/org/thingsboard/server/dao/timeseries/BaseTimeseriesService.java)。
- **实施**：先确定设备端缓存、队列、保存和重试策略，按真实数据量/丢失容忍度选择 in-memory 或持久化队列；保留原始设备时间和时区约定，处理延迟上报、重复、TTL；业务消费者按稳定事件标识保证幂等。
- **验收**：使用合成设备发送 5 条带已知时间戳的数据（含延迟上报），核对 API 历史、最新值及界面显示；按选定可靠性承诺验证隔离环境应用重启后的数据、恢复及重复处理结果。记录丢失/重复/顺序与恢复时间，不承诺未经实测的零丢失或 exactly-once。复用 [TelemetryControllerTest.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/test/java/org/thingsboard/server/controller/TelemetryControllerTest.java)、[AbstractMqttTimeseriesIntegrationTest.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/test/java/org/thingsboard/server/transport/mqtt/mqttv3/telemetry/timeseries/AbstractMqttTimeseriesIntegrationTest.java)、[TbMsgTimeseriesNodeTest.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/rule-engine/rule-engine-components/src/test/java/org/thingsboard/rule/engine/telemetry/TbMsgTimeseriesNodeTest.java)。

### TB-003 国内网络与外部依赖治理（P0）

- **现状/风险**：默认配置启用版本检查；[DefaultUpdateService.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/java/org/thingsboard/server/service/update/DefaultUpdateService.java) 定期向 updates.thingsboard.io 发起包含版本、平台、实例 UUID 的检查，并有 Edge 版本信息查询。它不构成设备遥测外传的证据。帮助链接、IoT Hub、地图、网关/Edge 制品、移动应用链接以及可选 AI/通知等属于需逐项核实的外部依赖候选。
- **实施**：区分构建、部署和运行网络，登记必要域名、目的、传输数据及失败影响；按客户网络策略配置本地替代服务或关闭不需要的可选依赖，并保留独立的版本与安全公告检查流程。
- **验收**：在获准的隔离环境观测应用运行所需出站访问；禁用不可用的可选外部服务后，验证平台登录、设备接入、历史数据和本地告警仍可用。每类必要联网功能单独确认，不能把未观测到流量当作全面保证。

### TB-004 安全、数据保护与项目合规（P0）

- **现状/风险**：国内项目可能涉及网络数据安全、个人信息、地理位置、数据出境、等保、ICP 及行业规定；内网与公开互联网服务适用范围不同。不能依据平台品牌认定合规，也不能预设所有数据必须境内存储或同一等保级别。
- **实施**：按实际项目确认数据分类、存储及处理地、访问权限、设备凭证、TLS、日志审计、备份和恢复、数据保留/删除；原则上优先境内数据、日志及备份，涉及跨境处理和公共地图服务时评估对应要求。保护密钥、敏感信息和客户数据，不纳入公开仓库。核实项目运营主体与实际业务对应的备案/许可、测绘地图及行业要求，必要时由合规专业人员确认。
- **验收**：使用授权的隔离测试账号确认正常权限与数据归属；检查配置、日志、备份恢复、保留/删除策略和出站依赖；按客户实际要求完成合规事项确认及证据留存。
- **参考（实施时复核）**：[网络数据安全管理条例](https://app.www.gov.cn/govdata/gov/202409/30/520076/article.html)、[促进和规范数据跨境流动规定](https://www.cac.gov.cn/2024-03/22/c_1712776611775634.htm)、[个人信息保护法](https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/bgt/art/2023/art_f374e8245320413181742e6d1baf4366.html)、[互联网信息服务管理办法](https://cqca.miit.gov.cn/zwgk/zcwj/flfg/art/2026/art_3aa3d50dbe1648fda74aeab4f39b2db1.html)。

### TB-005 业务系统接入与租户/权限边界（P0）

- **现状/风险**：TB 已具有 Tenant、Customer、Device、Asset、EntityRelation、DeviceProfile 等模型；设备档案管理传输、规则链、队列和仪表板设置。TB 的 Tenant/Customer 与业务系统租户、组织、项目并非天然一一对应。证据：[DeviceProfile.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/common/data/src/main/java/org/thingsboard/server/common/data/DeviceProfile.java)、[DeviceControllerTest.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/test/java/org/thingsboard/server/controller/DeviceControllerTest.java)、[Java REST 客户端](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/rest-client/src/main/java/org/thingsboard/rest/client/RestClient.java)。
- **实施**：梳理首个使用方的实体和身份映射，明确数据所有权、接口及同步规则；以官方支持的 API 为优先，通用接口至少涵盖设备登记、数据查询、告警及实际需要的命令；配置化维护 device profile、规则链、仪表板等可复用模板。避免直接修改 TB 数据库表、复制整套 TB 用户模型或为尚不存在的业务需求搭建复杂中间层。
- **验收**：两组虚拟业务租户分别创建、绑定并读取其模拟设备；核对授权数据边界、标识稳定性、更新与注销的正常业务流程。第二个真实使用方出现后，以其接入工作量验证复用价值。

### TB-006 告警、命令状态及运维闭环（P0）

- **现状/风险**：4.3 已提供 Alarm Rules 2.0、计算字段、告警及 RPC；告警创建/清除、通知送达、命令发送与设备执行/业务处理是不同状态。证据：[AlarmRuleController.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/java/org/thingsboard/server/controller/AlarmRuleController.java)、[AlarmRulesTest.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/test/java/org/thingsboard/server/cf/AlarmRulesTest.java)、[DefaultTbCoreDeviceRpcService.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/java/org/thingsboard/server/service/rpc/DefaultTbCoreDeviceRpcService.java)。
- **实施**：建立可复用规则和告警字段约定，用标准告警事件连接业务系统，明确确认/清除与业务处理完成的区别；如确有控制需求，区分提交、设备回应、超时、最终业务结果。补充日志、健康、资源、数据滞后和异常指标，按实际业务要求约定恢复目标。
- **验收**：模拟数据触发告警、确认并清除；验证必要通知回执及业务侧状态回写。仅在批准的模拟设备上验证无害命令及状态、超时；不得以消息提交成功代替真实执行结果。记录启动、异常告警和恢复结果。

### TB-007 基线版本与持续维护（P0）

- **现状/风险**：选定 CE v4.3.1.9，Apache 2.0。根据 [官方版本支持表](https://thingsboard.io/docs/releases/releases-table/)（2026-12-10 核对），4.3 LTS 支持期至 2027-07-20；4.4.1 的 [LICENSE](https://github.com/thingsboard/thingsboard/blob/v4.4.1/LICENSE) 与 4.3 不同，商用免费授权有使用范围限制，不能直接认为等价升级。保留 [v4.3.1.9 官方发布记录](https://github.com/thingsboard/thingsboard/releases/tag/v4.3.1.9) 及当前许可证作为来源。
- **实施**：记录上游版本、依赖、定制差异、许可证与升级策略。持续评估 4.3 安全补丁，在支持期结束之前重新评估维护方案及商业授权；移植定制内容前先识别上游变化。保留上游版权和许可证声明，不随意迁移许可不同的版本。
- **验收**：基线和定制变更可追溯；新版本在隔离环境完成部署、数据库迁移、备份恢复及核心回归，有清晰回退路径。参考 [现有 Maven 测试说明](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/TEST_FAST.md)；测试存在并不代表已经通过。

### TB-008 中文界面、术语及本地格式（P1）

- **现状/风险**：已支持简体中文。对 [英文 locale](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/ui-ngx/src/assets/locale/locale.constant-en_US.json) 和 [简体中文 locale](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/ui-ngx/src/assets/locale/locale.constant-zh_CN.json) 递归比较 JSON 叶子键：英文 9,962 个、中文 9,499 个，英文中有 472 个键缺少对应中文条目，213 个匹配键的值相同（包含 MQTT 等无需翻译的术语）。这是静态键统计，不是受影响页面数，未验证运行时回退表现。
- **实施**：先覆盖登录、设备、资产、遥测、告警、规则链、用户管理、仪表板等实际交付路径；建立简体中文术语约定及键差异检查，对时间/时区、数字、单位、文案布局及导出格式进行检查。不要机械翻译合法技术名称或批量干预上游 UI。
- **验收**：核心业务路径无未处理的翻译键、明显错译和截断；补充翻译的 JSON 可正常加载，日期及单位一致，英文及其他已有语言不受影响。剩余低频键按实际使用优先级归档。

### TB-009 国内地图服务及坐标一致性（P1）

- **现状/风险**：[地图类型](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/ui-ngx/src/app/shared/models/widget/maps/map.models.ts) 和 [地图实现](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/ui-ngx/src/app/modules/home/components/widget/lib/maps/map-layer.ts) 包含 OpenStreetMap、Carto、Google、HERE、Tencent、自定义瓦片等选项，已有腾讯地图实现。国内可访问性、地图授权、坐标系、覆盖及显示精度仍待验证，不能直接把已有枚举等同于可交付。
- **实施**：依据客户批准的地图来源（先评估已有腾讯或自定义瓦片能力），保留来源坐标与坐标系，建立必要的合规坐标适配及归属说明；内网地图按实际授权和资料准备。未经明确需求不新增多个地图 SDK。
- **验收**：用合规的已知测试点验证定位、缩放、标记、轨迹与地图的匹配程度；确认网络、地图来源、授权和归属标识。参考 [官方地图组件](https://thingsboard.io/docs/reference/widgets/maps/map/) 与 [地图管理条例](https://xzfg.moj.gov.cn/front/law/detail?LawID=421&Query=)。

### TB-010 国内短信与企业 IM 通知（P1）

- **现状/风险**：[DefaultSmsSenderFactory.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/java/org/thingsboard/server/service/sms/DefaultSmsSenderFactory.java)、[SmsProviderType.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/common/data/src/main/java/org/thingsboard/server/common/data/sms/config/SmsProviderType.java) 确认当前内置短信供应商为 AWS SNS、Twilio、SMPP；[NotificationDeliveryMethod.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/common/data/src/main/java/org/thingsboard/server/common/data/notification/NotificationDeliveryMethod.java) 包含 Web、Email、SMS、Slack、Microsoft Teams、Mobile App，未列阿里云/腾讯云短信、企业微信/钉钉/飞书原生类型。已有规则引擎 REST 调用能力可复用；国内服务的签名、模板、企业授权及回执规则需要按真实供应商核实。
- **实施**：优先通过配置的规则及项目独立通知适配服务接入实际需要的国内渠道，统一消息模板、发起结果、渠道回执、重试和幂等处理；国内邮件 SMTP 可按实际提供商评估。确认无法用现有扩展完成再考虑增加 TB 原生渠道；无需一开始全部实现。
- **验收**：在批准的测试账号/沙箱中，核对告警生成、实际送达、失败处理、重复消息、回执及状态展示；渠道不可用不阻塞必要的设备数据存储；不向真实客户发送测试通知。[官方短信配置](https://thingsboard.io/docs/user-guide/ui/sms-provider-settings/)。

### TB-011 工业协议、网关和设备接入（P1）

- **现状/风险**：TB 有 MQTT、HTTP、CoAP、LwM2M、SNMP 传输模块。Modbus、OPC-UA、BACnet 等需进一步评估独立 ThingsBoard IoT Gateway 的对应连接器，不能作为当前服务器内部功能或已验证的设备兼容性。[官方网关连接器目录](https://thingsboard.io/docs/iot-gateway/connectors/)。
- **实施**：先收集目标设备清单、协议版本、点表、上报频率、数据类型与网络限制；选定网关版本和许可，配置协议映射、设备标识、数据质量、断线缓存及凭证；保留可复用设备模板，不预先适配没有使用方的所有协议。
- **验收**：优先模拟设备完成注册、采集、原始时间戳、单位、数据展示与告警链路；之后再用批准的实际设备验证兼容性、断开及恢复。按设备类型记录支持/有限支持/待验证及实测版本。

### TB-012 业务统一认证/SSO（P1）

- **现状/风险**：[OAuth2ClientMapperProvider.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/application/src/main/java/org/thingsboard/server/service/security/auth/oauth2/OAuth2ClientMapperProvider.java) 有 BASIC、CUSTOM、GITHUB、APPLE 等 mapper；国内统一认证或企业身份源的实际兼容性未验证，不能推定微信登录等已经实现。
- **实施**：根据实际业务统一账号与租户生命周期，优先利用支持的 OAuth2 及映射配置，必要时在业务侧做适配；避免把同一用户和权限维护两份、避免无需求扩展登录渠道。与 TB-005 实体/权限边界协同。
- **验收**：测试身份源登录、正常授权、退出、停用、租户变更与账户关联，确认身份映射及业务权限符合预期；没有统一认证的首期可以采用正常 TB 登录方式。

### TB-013 专有设备协议与视频平台集成（P2）

- **现状/风险**：厂商私有协议、摄像头/NVR 的视频流与普通传感器遥测是不同类型；标准协议支持不等于特定品牌型号或接口兼容性。
- **实施**：仅针对实际设备和正式提供的协议/SDK 建立独立适配器；视频保留在独立视频平台或媒体服务，TB 负责设备状态、事件、元数据及所需业务关联。以成本、维护性和业务价值决定是否复用。
- **验收**：以获准的模拟数据及合法的实际接口验证所需事件、设备状态、授权媒体引用以及业务关联；分别确认遥测和视频可用性。无实际设备或需求不进入实现。

### TB-014 信创环境兼容（P2）

- **现状/风险**：Java 和 PostgreSQL 基线不代表麒麟、统信、国产 CPU、达梦、人大金仓等任意组合可用，尤其是数据库驱动、SQL 方言、初始化、索引、时序存储和迁移兼容性。
- **实施**：先取得客户指定 OS、CPU 架构、数据库名称/版本和采购要求；评估现有支持、制品可获得性、改造与维护成本。标准基线满足需求时不强行迁移。
- **验收**：在客户批准的指定组合中验证构建/部署、数据库初始化和迁移、设备注册、遥测、告警、查询、备份恢复与约定负载；仅对实测组合作兼容性承诺。

### TB-015 国内 AI 服务可选适配（P2）

- **现状/风险**：[AiProvider.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/common/data/src/main/java/org/thingsboard/server/common/data/ai/provider/AiProvider.java) 枚举了多个境外服务和 Ollama 等，[OpenAiProviderConfig.java](https://github.com/JerryCui/thingsboard/blob/d13c25a6f73880a6a4cd65fe5bcac981cda822b7/common/data/src/main/java/org/thingsboard/server/common/data/ai/provider/OpenAiProviderConfig.java) 支持自定义 baseUrl；支持自定义地址不等于任何国内模型 API 均兼容。
- **实施**：仅在实际业务依赖 AI 时，评估国内服务或本地模型的接口、鉴权、调用限制、成本、时延及数据边界；优先复用配置或独立适配层，不把 AI 可用性作为基础遥测链路的必要条件。
- **验收**：使用非敏感合成样本验证真实需要的功能、错误/超时处理、费用和数据去向；关闭可选 AI 服务后核心设备业务仍可工作。

## 4. 实施顺序与验收门槛

| 阶段 | 推荐范围 | 完成条件 |
| --- | --- | --- |
| A：可部署、可运行基线 | TB-001～004、TB-007 | 干净环境可重复交付；网络依赖、安全基础、版本与恢复策略明确；保留合成测试证据 |
| B：可复用的业务闭环 | TB-005～006，联动 TB-002 | 注册设备 → 上报 → 规则处理 → 存储 → 查询/展示 → 告警及业务状态，实测完整；身份/租户映射明确 |
| C：国内常用能力 | TB-008～012 | 根据首个实际项目需求选择，逐项经过中文、地图、通知、网关与认证验收 |
| D：特定需求 | TB-013～015 | 有明确客户要求、投入收益与验证环境后才立项 |

第一阶段最小样板：一个隔离的模拟设备接入、5 条已知时间戳遥测（含延迟）、历史/最新值和页面对照、一次告警产生/清除及必要业务状态映射。按选择的队列和业务要求验证停机恢复；需要指令的项目另以模拟设备验证正常结果。测试使用合成数据和获准环境，不操作真实生产设备。

## 5. 长期维护方式

- 本文件为优化事项的唯一总入口。后续新增、拆分、状态变化均更新相应 ID 和总表；小事项直接补充在此文件，只有独立方案确有复杂度才新增子文档并在本入口链接。
- 每个实施任务启动前写明目标、范围、负责人/执行方、前置依赖、预估投入及约定验收；实施后记录变更提交、测试环境及结果链接、遗留问题/回退方法。没有实际接受标准和复现证据，不能标「已完成」。
- 未知问题先标「待验证」，明确现象、来源版本与待验证项；不要把源码评估的潜在风险登记为已确认生产缺陷。待实施事项在需求确认后再安排。
- 关注实际收益：首次部署时间、同类设备接入工时、数据正确性、异常恢复、升级成本及下一项目的复用节省。首项目尚未确定，暂不设虚假工期、成本或性能指标；后续用实测结果填写。
- 仓库中的计划与最终交付物应只包含可公开的工程信息。客户、设备凭据、生产配置、个人数据及内部商业资料另行保管。

## 6. 变更记录

| 日期 | 变更 | 实施结果 |
| --- | --- | --- |
| 2026-12-10 | 建立优化规划入口，以 CE v4.3.1.9 的源码调研和国内适配评估为依据登记 TB-001～015 | 只建立文档；所有实际实施及运行验收尚未开展 |
| 2026-12-10 | P0 首批实现：锁定 ThingsBoard Docker 默认版本、三个 Yarn 安装启用 frozen-lockfile、登记依赖声明指纹、版本检查地址配置化 | 待完整构建、单元测试与目标部署环境验收；其余 P0 尚未启动开发 |
| 2026-12-10 | P0 第二批：加入部署预检、22 项应用集成验收（含 MQTT 重连/乱序、业务边界、告警/命令、SQL 备份恢复与 schema 检查）及应用候选包构建 | 已通过配置脚本合成单测和报告门禁自测；真实集成/候选构建 CI 及目标环境验收待完成 |
| 2026-12-10 | 补充自建更新服务参考实现与版本目录、HTTP 合约测试 | 5 项合成/localhost 测试通过；真实域名及部署待确认 |
| 2026-12-10 | P0 最新 5 项 CI 成功、108 项测试和 Boot JAR 候选构建；经批准合入 master（60aef35） | 仓库级门禁完成，实际部署验收仍待；P1 中文分支以此基线复验 |
| 2026-12-10 | 中文 PR #2 以 P0 master 复验四项 CI 后合入（a041e83）；PR #3 原始 17 项适配和 105 项回归通过 | 本分支同步 master 后重新确认全部 CI；实际 UI/设备/身份源/供应商验收仍待 |
