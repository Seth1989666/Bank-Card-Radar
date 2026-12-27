# 匿名推送服务（v0.3 试点）
当前未配置云账号及服务地址，公开网页不会假装已订阅。先在 Cloudflare Workers Free 试点，最多25台设备；不购买服务器，不加入付费计划。
- 在 Cloudflare 授权登录后创建 D1 数据库并执行 schema.sql；复制 wrangler.example.toml 为私有 wrangler.toml，填数据库ID。通过 Wrangler 在 Free 计划部署，确认 Cron 09:45 北京时间及 HTTPS。
- 生成一次 VAPID 公钥和私钥以及随机32字节 DATA_KEY。VAPID_PRIVATE_KEY / DATA_KEY / VAPID_PUBLIC_KEY 设置到 Worker Secrets。公钥可通过 /config 读；其余绝不提交 GitHub、不得写日志或聊天。
- 部署后确认 GET /config、来源限制、真实浏览器主动订阅/发送测试/取消删除。实际通知到达、翌日自动触发、去重和取消后静默均须单独验收。通过后把 Worker 的**确切HTTPS origin**填入根 push-config.js 与 index.html CSP connect-src；没有配置时网页推送按钮禁用。
- 订阅记录仅设备通知地址、产品名和地区/场景；加密储存，访问令牌仅本机，D1 主键为令牌 hash。无用户姓名、邮箱、卡号、账单，90天到期删除。取消服务端删除，浏览器解绑。不要把密钥、订阅数据、真实日志、.wrangler 或数据库导出写入仓库。
- 每日按当日核验规则匹配明确卡种、新增/实质变化/临期一次发送；不把未知资格、库存当确定。通知仅显示匹配条数，不暴露持卡详情；打开网页查看。无变化静默。每人每天最多一次正式尝试及一次主动测试。浏览器收到消息由设备确认。
- iOS/iPadOS 需添加到主屏幕、主动允许通知；桌面/Android 根据浏览器支持情况。个人 AI 渠道使用网页生成的私有指令，一次在自己的 AI 中确认计划；不在URL中传卡片数据。不要同时启用两个提醒渠道。
- 本地执行 `npm ci`、`npm test`。测试采用合成 Web Push 订阅与模拟发送，不向实际用户发消息。Free 额度/平台限制以实际账户为准。
