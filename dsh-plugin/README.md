# dsh-muxone

DeepSeek Harness 插件：在设置页注册「MuxOne Model Hub」入口，按渠道卡片展示 MuxOne 统一网关的五个独立渠道。

- TRAE (MuxOne)
- Loomy (MuxOne)
- MiniMax Code (MuxOne)
- 曙光 (MuxOne)
- DuMate (MuxOne)

每个渠道卡片显示连接状态、账号数、模型数、轮换策略和渠道启停开关；点击「管理」在卡片内展开账号与配额面板。面板顶部提供「检查更新」状态和「立即更新」按钮，并包含「渠道 / 数据看板 / 额度中心」三个标签页。面板使用 DSH 主题变量，自动适配明暗主题；额度中心聚合 TRAE、Loomy、MiniMax Code 与 SCNet 的账号余额/免费额度；DuMate 自动读取本机桌面端或浏览器登录会话，展示真实模型清单、积分余额，支持每日领取；在 DuMate「管理」中可直接点击「浏览器登录」在独立浏览器登录百度账号。

插件默认读取本机网关 `http://127.0.0.1:8792`，通过 `/api/dsh-muxone/channels` 代理 `/api/channels`，因此不受跨域限制。
