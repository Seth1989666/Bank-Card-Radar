# 银行卡权益雷达

[发现优惠](https://seth1989666.github.io/Bank-Card-Radar/) · [银行卡库](https://seth1989666.github.io/Bank-Card-Radar/#catalog) · [我的权益](https://seth1989666.github.io/Bank-Card-Radar/#mine) · [提醒设置](https://seth1989666.github.io/Bank-Card-Radar/#alerts) · [覆盖记录](https://seth1989666.github.io/Bank-Card-Radar/#coverage)

首页直接浏览公开优惠，无须登录、建档或下载。搜索银行、商户和平台，查看消费门槛、支付路径、限制与原始公告。金额可能是上限、积分兑换或有成本的券包。实际资格、余量和支付结果请以银行或平台显示为准。

## 选卡与提醒

- 从银行卡库选正式产品。可以追加多张卡，在我的权益勾选场景、平台，按需选主附卡、发卡地及消费地区。组内任选，组间同时满足。地区留空只匹配全国活动，境外活动需要额外关注跨境。开卡礼单独选择。
- 只看我的会套用上述条件。活动详情可标记报名、领取、已使用或不符合。后两类从个人匹配中隐藏，可在我的权益底部恢复。收藏在首页查看。
- 保留原浏览器存储键 bank-card-radar-local-v2。未改名时沿用产品 ID，旧卡名只有在同银行同类别中唯一命中正式名或别名才会识别。未匹配的旧名称留在浏览器，不能据此推断专属资格。仅在正式库中选择新卡。产品反馈和活动匹配分离。
- 在提醒设置复制指令，交给支持联网、定时和私聊的个人 AI 确认创建，取消时在该 AI 删除任务和对应数据。复制和导出是主动操作，修改关注条件后应同步修改外部任务。个人 AI 的去重、静默、权限与实际送达依赖运行环境。参见 [个人提醒](SCHEDULE.md) 和 [匹配规则](SKILL.md)。
- [网页通知试点](push/README.md) 尚未上线，默认不注册推送、不请求通知权限。未登录或部署 Cloudflare，未验收真实消息。只有主动订阅时才允许发送必要信息。不要在仓库、公开反馈或个人配置中填写卡号、密码、手机号、身份证、账单、验证码或交易记录。

## 数据和更新

| 数据 | 用途 |
|---|---|
| [权益 JSON](https://seth1989666.github.io/Bank-Card-Radar/data/feed.json) | 结构化活动和生成时的状态。读取端须按北京时间重算日期 |
| [RSS](https://seth1989666.github.io/Bank-Card-Radar/data/feed.xml) | 生成时当天已复核且在活动期内的规则，按稳定活动 ID 去重 |
| [卡库](data/catalog.json) · [口径和采集方法](docs/catalog.md) | 监管名单快照、银行别名、官方产品、来源、核对时间和市场预留 |
| [官网活动核对记录](docs/offers.md) · [数据契约](offers.schema.json) | 规则摘要、适用卡种、明确排除、参与平台与原文 |
| [扫描日志](https://seth1989666.github.io/Bank-Card-Radar/data/scan.json) · [扫描说明](docs/discovery.md) | 读取状态、疑似下架、内容变化、失败原因和覆盖缺口 |
| [复核清单](https://seth1989666.github.io/Bank-Card-Radar/data/review.json) · [每日运营](docs/operations.md) | 按官网页面合并复核任务，未核验线索分列 |

截至北京时间 2026 年 12 月 28 日，监管快照 2,796 家，已录入 22 家的 512 款产品。68 条公开规则中，当期已核验 60 条、预告 4 条、待核验 1 条、过期 3 条。10 家银行有当期已核验规则，7 条借记卡活动均来自邮储。部分银行产品仅有历史目录，未列明的卡组织、等级保持为空。地区筛选覆盖已入库城市，不定位、不推测发卡地。开户指南为空。实时数字以覆盖记录及生成时间为准。

[定时扫描工作流](https://github.com/Seth1989666/Bank-Card-Radar/actions/workflows/radar.yml) 按北京时间 08:17、14:17、20:17 尝试运行。定时触发可能延迟或失败。扫描器只读登记的公开来源，尊重访问限制，不复制全文。公开公告的核验时间不得由抓取成功、页面无变化或搜索摘要刷新。发现撤回、404、410 或原文变化，须完成新一轮复核。无法确认访问与确认失效分别记录。

每日复核由获授权的 AI 或维护者完成。GitHub 扫描任务不调用收费模型，不读取用户配置，不代替个人 AI 创建任务。跨日后页面自动降级为待核验，过期归档。过期优先于其他状态。已发布的 RSS 为静态快照，消费时请检查生成时间和活动期。

## 复现与发布

Python 3.11+，推送测试用 Node.js 24。从根目录运行。

```sh
python3 -B -m unittest discover -s scripts -p 'test_*.py'
python3 -B scripts/radar.py --demo
python3 -B scripts/publish.py --site
(cd push && npm ci --ignore-scripts --no-audit --no-fund && npm test)
python3 -m http.server 8000 --directory _site --bind 127.0.0.1
```

浏览器验收需要本机 Chrome 和可解析的 playwright-core。在独立环境执行 node scripts/browser-smoke.cjs http://127.0.0.1:8000/ 。该脚本使用隔离的临时浏览器环境与测试选卡，检查当前样本中的银行、平台、三张卡和地区。历史演示使用冻结样例，不代表当日优惠。

[Pages](https://github.com/Seth1989666/Bank-Card-Radar/actions/workflows/pages.yml) 仅部署静态白名单文件。不得把仓库根目录、任何私人配置、.env、令牌、推送数据或密钥打入制品。出现加载失败时检查上一版制品和浏览器网络请求，保留数据提交与个人配置，使用普通回退提交恢复，不强推主分支。
