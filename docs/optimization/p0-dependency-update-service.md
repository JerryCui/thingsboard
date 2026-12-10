# P0 首批：外部依赖一致性与更新服务

日期：2026-12-10  
范围：TB-001、TB-003、TB-007。以 CE v4.3.1.9 为基线，保持原有依赖版本和许可证。

## 一、依赖版本一致性

### 已实现

1. `docker/.env` 的 `TB_VERSION` 默认从 `latest` 固定为 `4.3.1.9`；上游 `msa/pom.xml` 中发布镜像版本取 `${project.version}`。未验证具体仓库中所需镜像标签能否拉取；本仓定制制品应使用区分于官方镜像的内部仓库及发布标识。
2. `ui-ngx`、`msa/js-executor`、`msa/web-ui` 的 Maven Yarn 安装统一加 `--frozen-lockfile`。三个 `yarn.lock` 保留原始版本和内容；若 manifest 与 lock 无法匹配，构建失败而非自动重新解算锁文件。
3. [dependency-baseline.json](dependency-baseline.json) 固定 100 个 Git 已跟踪的依赖输入文件的 Git blob SHA-1 指纹，涵盖 Maven POM、npm manifest/Yarn 锁、Gradle、Dockerfile、Docker Compose、相关包管理配置。使用仓库根目录执行：

   ```sh
   python3 tools/src/main/python/check_dependency_baseline.py
   ```

   脚本检查工作区中的现有文件内容及已跟踪的新增、删除依赖输入，非零退出代表与已审查的基线不一致。无须联网；不修改文件，亦不自动刷新基线。经批准的版本变更需要同时评估兼容性、更新指纹、审查差异并重跑验收。源代码本身无需被此检查锁定。

### 基础版本原样保留

| 依赖/工具 | 基线值 |
| --- | --- |
| ThingsBoard 平台 | 4.3.1.9 |
| Java 编译目标 | 17（不是实际运行 JDK 版本） |
| Spring Boot | 3.5.15 |
| Spring Boot Test | 3.5.13（官方有意单独锁定） |
| Angular core | 20.3.34（CDK、Material 为 20.2.14） |
| Node.js / Yarn | 22.23.4 / 1.22.22（三个前端模块） |
| Maven frontend plugin | 2.0.0 |
| PostgreSQL JDBC | 42.7.14 |
| Kafka Java client | 3.9.2 |

### 尚需验证：源码版本一致不等于实际制品一致

- Maven POM、BOM 和锁文件记录了声明，不证明所有传递依赖、插件、仓库返回的二进制制品和编译环境均一致。实际构建时记录 JDK/Maven/Gradle/Node/Yarn 版本、effective POM、依赖树、插件版本和制品摘要。对国内 Maven 镜像保留原仓库标识与校验；ThingsBoard 自有制品必须可获得，禁止为迁就镜像而替换版本或关闭校验。Yarn 镜像须保留锁文件指定版本与 integrity，不能任意重写 lock。
- Docker 基础及第三方镜像仍有可变标签：例如 PostgreSQL 16、Cassandra 5.0、Kafka 4.0、Valkey 8.0、无显式版本的 Grafana、部分 JDK 基础镜像。基线只证明引用未被悄悄改动，不证明标签内容固定；需要在目标 CPU 架构和正式镜像仓库中实际核验并记录镜像 digest。未确定可用性及兼容性前不猜测具体 digest 或换成其他版本。
- 国内交付前应成功从干净环境获取同一批制品，保存 SHA-256 摘要和可信来源，核对两次依赖解析及镜像摘要；配置内部制品缓存和离线安装。暂不宣称构建可重复。上述检查纳入实际构建流水线作为前置门禁后再标记完成。

## 二、版本检查地址配置化

`DefaultUpdateService` 原先固定请求 https://updates.thingsboard.io，版本检查启动后每小时运行一次。首批改为以下配置（兼容上游原默认行为）：

| 环境变量 | 作用 |
| --- | --- |
| `UPDATES_ENABLED` | 启用/关闭版本检查；保持原默认 true |
| `UPDATES_BASE_URL` | 更新服务基础 URL；保持原默认 https://updates.thingsboard.io |

国内部署暂时未提供自建服务时：

```sh
export UPDATES_ENABLED=false
```

自建服务准备就绪后，由部署方配置真实的、受信任的 HTTPS 地址：

```sh
export UPDATES_ENABLED=true
export UPDATES_BASE_URL=https://updates.example.invalid
```

示例域名不可运行，不代表真实服务器。Docker 多服务部署可将变量写入 `docker/tb-node.env` 等核心服务实际读取的环境配置中；单体安装由其应用服务环境传入。重启后生效。配置的地址用于全部三个版本检查接口，末尾斜杠可省略；没有自动回退到官方服务的代码逻辑。关闭更新检查同时也停止 Edge 版本映射更新，使用 Edge 的项目需单独验证。通知中的发布和升级文档 URL、其他外部依赖不由该基地址统一替换，应另行治理。

### 自建服务兼容接口（由本仓 DTO 与调用路径确定）

下表描述现有客户端合约。已新增 [自建版本元数据服务参考实现](p0-self-hosted-update-service.md) 与示例目录，实际企业服务器尚未部署或配置。请用真实已批准的发布信息响应，不能伪造存在的新版本。

| HTTP POST 路径 | 请求 JSON 字段 | 返回 |
| --- | --- | --- |
| `/api/v2/thingsboard/updates` | platform, version, instanceId | UpdateMessage JSON |
| `/api/v1/edge/installMapping` | version | 与平台版本兼容的 Edge 版本字符串 |
| `/api/v1/edge/upgradeMapping` | version | EdgeUpgradeMessage JSON（edgeVersions 映射，每个值含 requiresUpdateDb、nextEdgeVersion） |

自建服务可维护批准的发布清单及文档地址；若没有更新，返回 `updateAvailable: false` 并正确填写 `currentVersion`、`latestVersion`、`upgradeInstructionsUrl`、`currentVersionReleaseNotesUrl`、`latestVersionReleaseNotesUrl`。Edge 映射必须由实际支持矩阵确定。不要将实例 ID、平台、版本再转发到官方更新站点；不上传设备遥测或客户业务数据。实例信息的用途、保留期限和访问权限由自建服务的实际策略决定。上线前校验 TLS、网络边界、服务可用性和响应合约。

### 验收

- `DefaultUpdateServiceTest` 使用 Spring MockRestServiceServer 断言三个调用都指向设置的测试地址、原有请求及返回处理契约、自建服务失败时不回退至其他服务器、关闭更新时不启动定时请求。所有请求为模拟，不访问官方或真实服务。
- 实际构建环境执行（先根据 `TEST_FAST.md` 完成上游模块依赖准备）：

  ```sh
  mvn test -pl application -Dtest=DefaultUpdateServiceTest
  ```

- 目标国内隔离环境：自建服务可用/不可用、关闭检查后三种场景分别观测版本检查及外部流量，确认不回退访问官方更新地址；验证告警、设备接入和历史查询不受影响。启用 Edge 时另测映射、安装/升级文档。

### 本次实际验证记录

- 抽取并核对基线的全部 100 个依赖文件：除计划内的三个 POM 和 Docker `.env` 外，其余 96 个 Git blob SHA-1 与提交 `d13c25a6` 一致，三个 Yarn 锁文件未改变。
- 运行指纹检查：100 个匹配；模拟修改 `.env`、删除工作区文件、新增已跟踪的 package.json 均返回 1；恢复后重新通过。
- 官方 `tools/src/main/python/check_yml_file.py` 通过；全部 POM 可被 XML 解析，三个 `--frozen-lockfile` 参数、YAML 和 Docker 默认值通过静态断言。
- 尚未运行 Maven/Java 单元测试、Yarn 安装、镜像拉取/构建和真实部署：当前验证环境没有 Maven、JDK 编译器或 Docker。新增 Java 测试需在完整开发环境执行后再合入主分支。

未修改任何实际服务器或部署。 
