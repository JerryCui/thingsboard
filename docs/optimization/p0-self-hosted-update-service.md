# 自建更新服务参考实现（P0 / TB-003）

ThingsBoard CE v4.3.1.9 客户端版本检查已在本仓改为可配置 `UPDATES_BASE_URL`。为了不依赖原厂更新服务，提供一个不依赖第三方 Python 包的最小版本元数据服务，供已经批准的内部部署或现有企业后端实现参考。**不提供许可证校验、授权登记、Edge 制品下载或自动升级，不模拟官方许可门户。**

## 本仓入口

- `tools/src/main/python/local_update_service.py`：读取明确审核的版本目录（JSON），只处理三个原客户端版本检查接口。
- `update-catalog.example.json`：4.3.1.9 没有新版本广告；Edge 兼容矩阵未核实时为空。不存在的版本不会自动推荐新版本。
- `tools/src/main/python/test_local_update_service.py`：合成数据和 localhost HTTP 合约测试，不调用任何生产服务。

在测试机启动（默认仅监听 127.0.0.1，不对公网开放）：

```sh
python3 tools/src/main/python/local_update_service.py \
  --catalog docs/optimization/update-catalog.example.json
```

`GET /healthz` 可用于部署方的内部健康检查。正式使用由部署方提供受批准的真实 HTTPS 域名和受信任的反向代理、访问范围/限流和证书，并管理目录版本、备份、审查和服务进程。此轻量参考实现不是已部署的生产级公共服务，未进行压力或长期可用性验收。也可直接在现有应用后端按此合约实现，不必单独运行 Python 进程。

## 数据与更新规则

- `POST /api/v2/thingsboard/updates`：按请求中的 version 查明确审核的发布目录。客户端附加的 instanceId、platform 等字段不记录、不回显、不转发；服务器无数据库、无外部请求，反向代理也不应记录请求体。
- 只在目录明确设置 `updateAvailable=true`、不同且已审核的 latestVersion 和升级说明 HTTPS 链接时发布更新提示；不自动从官方检索或猜测版本。更换版本、许可变更、设备规模和升级路径必须另行评估。
- `POST /api/v1/edge/installMapping` 和 `/api/v1/edge/upgradeMapping`：仅返回明确验证的匹配关系；缺失的映射返回 204，不编造兼容的 Edge 版本。使用 Edge 的项目必须补真实验证。
- 客户端设置了自建地址后不自动回退到官方更新服务；帮助、IoT Hub、授权登记等独立外部服务仍按实际需求分别管理。

部署方配置真实地址后，显式设置 `UPDATES_ENABLED=true` 和 `UPDATES_BASE_URL`；未提供真实服务时继续关闭更新检查。流程仍需在获准的目标环境通过 实际客户端与真实 HTTPS 服务联调，核实出站流量、接口返回、版本提示及故障时核心业务表现。

本次实际验证：5 项 Python 测试通过，含一个临时 loopback HTTP 实例（三个端点、缺失映射等）；示例目录校验通过，无真实网络服务访问或部署。 
