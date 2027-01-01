# MuxOne

**独立多模型聚合网关：把 TRAE、Loomy、MiniMax Code、曙光智算「计算服务」、DuMate、TeleAgent、Freebuff 七个渠道接入 OpenAI 兼容 API 与 dsh，提供 `/v1/models`、`/v1/chat/completions`、七渠道独立分组与启停、独立账号池与多账号轮换、SCNet 免费额度查询、浏览器登录自动创建并添加 API Key、DeepSeek Harness 模型中心卡片面板与内联管理、CNB/GitCode/Gitee 国内镜像自动更新。**

MuxOne 是一个独立的多渠道路由网关：对外提供 OpenAI 兼容的 `/v1/models` 与 `/v1/chat/completions`，内部按渠道拆分账号、模型和调用路径。

支持七个彼此独立的渠道：

- **TRAE**（字节）— `trae/*`
- **Loomy**（讯飞）— `loomy/*`
- **MiniMax Code** — `minimax/*`
- **SCNet（曙光）** — `scnet/*`
- **DuMate（百度千帆）** — `dumate/*`（读取本机已登录桌面端或「浏览器登录」保存的百度账号会话，真实模型清单、积分余额与每日签到；本机桌面端不可用时直连云端网关）
- **TeleAgent（中国电信）** — `teleagent/*`（本地 Go sidecar 复用本机 TeleAgent 桌面登录态，自动启动）
- **Freebuff（Codebuff）** — `freebuff/*`（本地 Node sidecar，走官方 Freebuff 目录模型，自动启动）

> MuxOne 是独立项目，不依赖 scnet2api-hub 或 dsh-scnet-gateway 的进程、文件或后端。SCNet 渠道在 MuxOne 内通过 `api.scnet.cn` 官方接口独立实现。

## 启动

```bash
python muxone_server.py --port 8792
```

默认监听 `127.0.0.1:8792`，只服务本机。打开 `http://127.0.0.1:8792/` 进入控制台，按渠道添加账号或 API Key。

## API

- `GET /v1/models` — 所有渠道模型，带渠道前缀
- `POST /v1/chat/completions` — 模型名以 `trae/`、`loomy/`、`minimax/`、`scnet/`、`dumate/`、`teleagent/`、`freebuff/` 开头即可路由
- `GET /api/channels` — 渠道概览
- `POST /api/channels/accounts` — 按渠道添加 / 删除账号
- `POST /api/channels/settings` — 启停渠道

## DeepSeek Harness

`dsh-plugin/` 是 DSH 设置页的独立插件，设置列表名称为 **MuxOne Model Hub**，每个渠道独立成卡片并可展开管理，面板内另有「数据看板」「额度中心」标签页，并自动跟随 DSH 明暗主题。额度中心会读取 TRAE、Loomy、MiniMax Code 与 SCNet 的账号余额/免费额度。`llm-pi-ai` 中的五个名称是实际写入 DSH 配置的 provider 标识，不是链接、不能点击打开；在 DSH 的模型选择器中选中对应模型即可调用。五个 provider 均可在 DSH 模型选择器中选择；DuMate 会自动读取本机已登录桌面端或浏览器会话的真实模型清单，并在额度中心显示积分、支持每日领取；未安装桌面端时可在「管理」里点击「浏览器登录」在独立浏览器完成百度账号登录。

- `TRAE (MuxOne)` → `http://127.0.0.1:8792/v1`
- `Loomy (MuxOne)` → `http://127.0.0.1:8792/v1`
- `MiniMax Code (MuxOne)` → `http://127.0.0.1:8792/v1`
- `曙光 (MuxOne)` → `http://127.0.0.1:8792/v1`
- `DuMate (MuxOne)` → `http://127.0.0.1:8792/v1`
- `TeleAgent (MuxOne)` → `http://127.0.0.1:8792/v1`
- `Freebuff (MuxOne)` → `http://127.0.0.1:8792/v1`

## 本地 sidecar 渠道

TeleAgent 与 Freebuff 使用本机 sidecar，通过登录器完成授权，MuxOne 启动时会自动拉起（缺少密钥时跳过）：

- TeleAgent：`sidecars/teleagent/teleagent-shim.exe`，端口 `8788`。在面板点「登录器」打开 TeleAgent 客户端，登录后自动同步本机凭据。
- Freebuff：`sidecars/freebuff/freebuff_sidecar.mjs`，端口 `18081`。在面板点「登录器」打开 Freebuff 客户端，登录后自动同步本机凭据。
- 公开的 Freebuff 目录模型会实时同步；当前暴露的 0 Freebucks 模型有 `beam-1.0`、`flint-1.1`、`nemotron-3.5-lightning`、`glyph-cluster`、`solar-mini-4.5`、`solar-pro-4`。
- 额度中心统一收录 TRAE、Loomy、MiniMax Code、SCNet、DuMate、TeleAgent、Freebuff，并提供「一键刷新全部额度」与统一余额统计。

## 自动更新

MuxOne 每隔 6 小时检查一次更新，优先从国内镜像读取 `version.json` 与文件：**CNB → GitCode → Gitee → GitHub**。下载后自动备份到 `.update-backup`、原子替换文件并重启。设置 `MUXONE_UPDATE_BASE` 可指向自建镜像，设置 `MUXONE_AUTO_UPDATE=0` 可关闭后台检查。

## 许可

MuxOne 采用三重许可：GPL-3.0-or-later、Apache-2.0、MIT。三项许可必须同时遵守。

SPDX-License-Identifier: `GPL-3.0-or-later AND Apache-2.0 AND MIT`
