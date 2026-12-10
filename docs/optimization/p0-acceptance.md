# P0 第二批：可执行验收与部署基线

日期：2026-12-10。以 CE v4.3.1.9 为基础版本。所有 CI 设备、用户、租户、数据库和 RPC 均为隔离测试环境的合成对象；不连接生产环境、客户设备或真实通知服务。

## 1. P0 七项落地状态

| ID | 本批交付 | 合入前检查 | 目标部署剩余条件 |
| --- | --- | --- | --- |
| TB-001 | 固定 100 项依赖输入、Yarn 锁，增加完整应用候选包构建/实际依赖树和 SHA-256 证据 | 依赖门禁及应用候选构建 CI | 确定实际 Linux/CPU、JDK、PostgreSQL 镜像/制品 digest、可信国内制品源；干净环境安装 |
| TB-002 | 五条 MQTT 数据（含晚到、重连及重复）的真实 SQL 历史/最新值断言，复用时序规则节点测试 | 数据链路 CI | 按约定数据丢失容忍度确定队列；验证真实持久化队列、服务重启、恢复及 UI 读数 |
| TB-003 | 自建更新服务基础 URL、三个接口/失败/禁用测试；补国内部署出站依赖选择和自建版本目录参考服务 | 更新客户端 CI、自建服务合约测试及部署预检 | 实际自建服务地址和三接口兼容；目标网络及断网运行验证 |
| TB-004 | 新增适用单体 SQL 的部署预检、合成配置测试和安全检查项 | 配置预检 CI、正常业务权限验收 | 实际 TLS/证书、身份权限、设备凭据、数据分类、保留/删除、备份、合规审核 |
| TB-005 | 业务接口与实体映射约定、上游租户/客户/设备归属与正常访问权限回归 | 实际 API 测试 CI | 首个真实业务使用方的账号/租户映射及适配后端；第二个使用方验证复用收益 |
| TB-006 | 规则告警严重性/清除、用户确认、RPC 模拟响应/离线、持久命令状态测试 | 实际告警/RPC CI | 告警到业务系统的处置/回执、监控、实际设备执行或业务结果 |
| TB-007 | 上游版本和锁维护，补 PostgreSQL 备份/还原演练、现有 schema 更新顺序测试 | 备份/还原与 schema CI，记录候选包 | 实际目标数据库版本与完整产品升级回退演练、支持期之前的决策 |

先前 P0 [PR #1 首批 CI](https://github.com/JerryCui/thingsboard/actions/runs/48494598252) 实际运行更新服务单测 3 项，0 失败/错误/跳过。P1 [独立前端 CI](https://github.com/JerryCui/thingsboard/actions/runs/48495971872) 已用 Node 22.23.4 / Yarn 1.22.22 执行三个冻结安装并完成 Angular 生产构建，全部六个 manifest/lock 不变。两 PR 的依赖文件相同，除 P0 明确的冻结参数和默认镜像版本修改；不将其他 PR 的 CI 当作本批最新提交结果。本批新增应用候选构建和集成测试 CI 需以最新 head 的真实结果验收。

## 2. 单体交付配置预检（TB-001/002/003/004）

候选部署：Linux + SQL 历史/最新数据 + PostgreSQL + 单体。不要默认引入微服务与 Kafka 集群；若项目要求重启期间消息耐久，选持久化队列并做独立恢复验收。内存队列仅在已明确数据丢失容忍度和恢复策略时使用。

新建的 `tools/src/main/python/check_p0_deployment.py` 对当前进程环境执行无联网、只读的配置检查，不打印密码或密钥，不修改任何服务器。以实际服务将使用的环境变量为输入：

```sh
python3 tools/src/main/python/check_p0_deployment.py --fresh-install --tls-mode direct
```

若 TLS 在受信任反向代理终止，可选择 `--tls-mode proxy` 并验证后端不可直接从公网访问；已有数据库用 `--existing-install`，并从支持的管理界面核实实际 JWT 设置。仅在项目已接受内存队列故障数据损失策略后允许 `--accept-in-memory-risk`。脚本通过不表示安全、可用性或合规验收完成。

| 类别 | 预检输入（来自原配置，更新 URL 为本仓首批新增） |
| --- | --- |
| 单体与 SQL | TB_SERVICE_TYPE=monolith，DATABASE_TS_TYPE=sql，DATABASE_TS_LATEST_TYPE=sql |
| 队列 | TB_QUEUE_TYPE 明确选型，不用未审查默认 |
| 数据库 | SPRING_DATASOURCE_URL、SPRING_DATASOURCE_USERNAME、SPRING_DATASOURCE_PASSWORD（真实秘密由受控部署环境注入） |
| HTTPS 与 CORS | SSL_ENABLED（直连 TLS 时）；TB_CORS_ALLOWED_ORIGIN_PATTERNS 填精确授权 HTTPS origin 列表或明确同源；TB_CORS_ALLOW_CREDENTIALS 按应用需求 |
| JWT | 新安装 JWT_TOKEN_SIGNING_KEY 为至少 512 bit 随机数据 Base64 编码；已有数据库实际管理设置可能覆盖 YAML/ENV，应从授权管理界面确认 |
| 版本检查 | UPDATES_ENABLED 显式选择；启用时使用批准的自建 HTTPS UPDATES_BASE_URL，示例域名不能部署 |
| 其他联网 | COMMUNITY_GRANT_ENABLED 显式选择是否需要 CE 4.3 的可选登记流程；此项不替代、伪造或绕过任何正式授权或许可检查。IoT Hub、文档、地图等另行盘点 |

上线时还要核实证书有效性、后端网络隔离、MQTT/MQTTS及其他实际启用监听、专用数据库账户和最小权限、设备凭据轮换、安全日志、备份/恢复，监控接口不对无关人员开放；按照项目实际业务判断数据分类、保留期限、跨境处理和合规要求。所有真实秘密独立保管。没有实际项目和部署环境之前不声明已符合具体等保级别或认证。

[自建版本元数据服务参考实现](p0-self-hosted-update-service.md) 已通过 5 项 Python 测试（含 localhost HTTP），可供实际自有 HTTPS 服务部署或已有后端实现参考；未与生产域名联调。

出站依赖登记：平台更新地址和两个 Edge 映射由首批配置治理；社区授权登记（独立官方许可门户）、IoT Hub 资源下载、UI 帮助、外部地图、通知、AI 等按真实功能逐项批准。不能由于更新服务改为本地就认为全部外部流量已治理。对可选服务失效及关闭的场景，用合成设备在独立网络实测核心流程可用；安全/许可证公告监控仍需保留合法渠道。

## 3. 业务复用接口（TB-005/006）

优先使用已有 REST/Java 客户端：

- 设备：业务设备标识、业务租户和 ThingsBoard Tenant UUID/Device UUID 的持久映射由业务系统维护；设备档案与规则链配置模板统一维护。设备凭据仅由授权服务获取，不在普通终端接口和日志中暴露。
- 资产、客户与权限：TB Customer 是平台内的客户归属概念，业务租户、组织、项目不自动等价。创建/分配/注销采用受支持 API，按需同步；不通过直接写 TB 数据库实施业务集成。
- 遥测：接口区分历史数据（原始时间戳、单位与来源）和最新值；业务处理以实际存储/查询证据确认，设备协议 ACK 不是业务处理完成。
- 告警：以 TB Alarm UUID、设备映射、严重性、发生时间与当前状态作为共用事件合同；确认/清除与业务工单处置完成是不同状态。外部通知/P1 渠道结果通过业务状态关联。
- 指令：仅在业务确有必要、合法授权且设备支持时接入 RPC；区分提交、设备返回、超时、业务结果，业务端可保持稳定请求标识和审计。平台持久状态不代表设备真实执行。测试仅模拟无害响应，不联系真实设备。

使用方适配边界先以受支持 API 和版本化配置验证。实际子系统接入时按其实体和权限需求收敛可复用接口；在没有真实第二个使用方前避免另建大而全的服务。

## 4. 可执行 P0 测试门禁

`p0-acceptance.yml` 在隔离 GitHub CI 运行。选取 22 个应用测试用例，在 `p0_acceptance_suite.py` 中登记并从实际 Surefire XML 执行报告确认每个用例都实际运行、没有被跳过或失败；另执行现有 `TbMsgTimeseriesNodeTest`。配置预检 4 项合成环境单测。

| 测试 | 具体目的 |
| --- | --- |
| P0MqttTelemetryAcceptanceTest | 模拟设备先上报 1、2、4、5，断开/重连后上报延迟的 3 两次；用正常 REST 查询历史恰好 5 条、各原始时间戳和值准确、latest 保持 5 |
| TelemetryControllerTest（选定方法） | 真实 SQL 历史查询及正常授权数据归属 |
| Tenant/Customer/DeviceControllerTest（选定方法） | 正常客户、设备创建、设备凭据与分配、租户/客户权限边界 |
| AlarmRulesTest/AlarmControllerTest（选定方法） | 告警产生、升级、清除、确认及正常业务权限 |
| MqttServerSideRpcDefaultIntegrationTest / RpcControllerTest（选定方法） | 合成设备回应/离线及持久化命令状态 |
| P0PostgresBackupRestoreTest | 临时 PostgreSQL 使用上游真实 TB schema，写入合成实体/时序样本，pg_dump/pg_restore 到独立的空恢复库，核对设备名称、历史与最新时间戳和值；不直接写生产库 |
| SchemaUpdateSqlUpgradeOrderTest（选定方法） | 现有 schema 更新顺序检查，不等同于完整产品升级 |

测试采用上游 `DaoSqlTest` 使用的 PostgreSQL 18 测试容器结构。每次 CI 记录实际测试镜像 digest；本次测试不代表已认证生产 PostgreSQL 16、18 或其他版本，不将测试容器 tag 当作生产不可变镜像。默认内存队列的正常链路/重连测试不证明应用崩溃零丢失，Kafka 等选择需按真实恢复目标追加测试。

本地实际静态验证：配置预检 4 个合成单测通过；Surefire 检查器以合成 XML 验证通过/跳过/缺失的正确判定（这不是实际 22 项运行结果）。本批真实 Maven/SQL 集成测试、应用候选包构建等待 CI。

## 5. 发布制品与最终 P0 验收（TB-001/007）

`p0-build-candidate.yml` 使用完整 UI 和应用 Maven reactor、原固定依赖，生成 boot jar 候选包并保存实际 runtime 依赖树、工具链、源提交、boot jar SHA-256 以及内含库列表。跳过 deb/rpm/zip 分发包；boot jar 候选包不是完整可部署发行版。

第一轮真实构建（[日志](https://github.com/JerryCui/thingsboard/actions/runs/48497545413)）完成 UI 和所有前置 Maven 模块，却在上游 Gradle 7.3.3 打包插件执行时因 Java 21 classfile 65 失败。依据 [Gradle 兼容性表](https://docs.gradle.org/current/userguide/compatibility.html) 与 [ThingsBoard 官方源码构建说明](https://thingsboard.io/docs/installation/building-from-source/)，将候选包构建工具链修正为 Corretto 17.0.21（[厂商发布](https://github.com/corretto/corretto-17/releases/tag/17.0.21.1.2)），保持 Gradle 7.3.3、Maven 插件及所有项目依赖不变。集成测试沿用已经实测的 Corretto 21.0.13 patch（[厂商发布](https://github.com/corretto/corretto-21/releases/tag/21.0.13.1.2)）；CI 显式检查 Maven 3.10.2，记录实际完整工具版本。构建日志另有部分候选 Maven 仓库元数据 401/证书过期警告，当前不是最终失败根因；国内制品源需核实真实使用的仓库，不关闭 TLS/校验来规避。修正后候选包需重新真实构建验收。实际 CI 发现所用 setup-java 的 Corretto provider 仅支持 major 版本选择，因此改为直接下载上述官方固定 Corretto 17/21 Linux x86_64 tar.gz 并核对官方发布页 SHA-256，再将 JAVA_HOME 设置到该已验证目录；禁止自动改为最新 patch。Maven 仍显式检查 3.10.2。它作为后续正式打包的证据，不将测试构建发布至生产仓或组织的 registry。

正式国内交付仍需要：

- 确定目标 OS/CPU、实际 JDK/Maven、PostgreSQL 及队列版本和对应架构镜像 digest；记录真实制品来源、摘要、仓库归属、受批准的国内缓存，不能随意换依赖文件版本。
- 以经验证的同一源提交生成正式分发包/自有 registry 镜像，记录依赖清单与制品摘要，至少两次从批准源解析依赖并核对版本和摘要。保留上游 Apache 2.0 声明。不得使用官方同名镜像假称包含本仓改造。
- 在获准的目标环境做干净部署、合成设备数据/告警闭环、浏览器抽查、网络边界及故障恢复；生产数据库迁移、备份恢复和更新回退用独立数据副本演练。目标 RPO/RTO 与性能由实际业务确认。
- 4.3 LTS 支持期到 2027-07-20（核对官方版本表，实施时复核）。在支持期结束前评估安全修复与许可/维护路线；升级另行评审，不自动升 4.4。

各项以实际证据标记完成。P0 代码和 CI 通过后先形成明确的可交付候选，真实目标环境的验收仍需在目标确定时完成，不把模拟测试当生产验收。
