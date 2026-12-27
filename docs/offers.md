# 权益规则核对记录

## 2026 年 12 月 28 日，北京时间

[权益目录](../offers.json) 含 68 条规则，来自 11 家银行的 63 个公开页面。原有 14 条均保留原 ID，并逐页回看官方条件，另增 54 条。每条记录的 `url` 指向核对页面，`checked_at` 记录本次读取该版本的时间。下表是该次核对的快照，后续状态见[线上 JSON](https://seth1989666.github.io/Bank-Card-Radar/data/feed.json)。

| 银行 | 当日核对且在活动期 | 尚未开始 | 待核验 | 已过期 |
|---|---:|---:|---:|---:|
| 工商银行 | 3 | 0 | 0 | 0 |
| 农业银行 | 7 | 3 | 0 | 0 |
| 中国银行 | 1 | 1 | 0 | 0 |
| 建设银行 | 2 | 0 | 0 | 0 |
| 交通银行 | 1 | 0 | 0 | 1 |
| 邮储银行 | 19 | 0 | 0 | 0 |
| 招商银行 | 3 | 0 | 0 | 0 |
| 中信银行 | 7 | 0 | 0 | 1 |
| 兴业银行 | 15 | 0 | 0 | 0 |
| 浦发银行 | 2 | 0 | 0 | 0 |
| 光大银行 | 0 | 0 | 1 | 1 |
| 合计 | 60 | 4 | 1 | 3 |

60 条当期规则中，信用卡 53 条，借记卡 7 条。借记卡样本均来自邮储。10 条跨年，49 条于 12 月 31 日结束，1 条仅限 12 月 28 日。换年后须重点补充新一期规则。上述数字仅统计官方规则，不表示当天有余量、本人有资格或当前时段可领取。

| 涉及的平台 | 当期已核对 | 尚未开始 | 待核验 | 已过期 |
|---|---:|---:|---:|---:|
| 云闪付 | 7 | 0 | 0 | 0 |
| 支付宝 | 13 | 1 | 0 | 2 |
| 微信支付 | 16 | 1 | 1 | 1 |
| 淘宝 | 1 | 0 | 0 | 1 |
| 京东 | 7 | 1 | 0 | 0 |
| 拼多多 | 7 | 1 | 0 | 1 |
| 得物 | 0 | 0 | 0 | 1 |
| 美团 | 5 | 3 | 0 | 0 |

按 `payments` 或 `platforms` 计入，一条可涉及多家平台。银行公告能证实合作场景，不能据此认定平台自己的公开入口或账户内活动已被完整扫描。得物仅找到可核实的[中信双十一历史规则](https://creditcard.ecitic.com/heyue/xieyi504.html)。

## 编辑边界

- 按独立领取和核销条件计数。相同官方页可包含不同商户、门槛或渠道，如[中信精彩365](https://creditcard.ecitic.com/h5/youhui/250530/index.html)。同一档位可能共享额度，不能将各门店的名额相加。正文里出现的笼统最高额不能替代商户对应的档位。
- 周期性活动按可使用窗口记录。[浦发京东PLUS周一满减](https://ccc.spdb.com.cn/miniSite/2064/157f044/tk.shtml) 本期仅限 12 月 28 日 10 点至当天结束。[光大肯德基](https://yghsh.cebbank.com/static/coupon/batch/share/new/526651.html) 的最后一个周五是 12 月 25 日。按最后可用日归档，避免在公告结束前的非活动日误报。
- [光大海南椰刷刷](https://yghsh.cebbank.com/static/coupon/batch/share/new/528036.html) 同时列出活动总名额及每月释放名额，两数与参与月份难以直接对应。保留 `review_required`，待核实实际批次、领取时间和名额后再发布到已核验流。
- 有 16 条规则明确限定产品，已按同一发卡行、卡类关联 19 个官方产品 ID。银行只列系列名时，仅关联已确认的相关产品样本，如北京龙卡。未列全的具体产品仍须向发卡行核实。要求特定卡号前缀、特定渠道受邀或换卡历史的条款写入 `card_requirement`，不要求用户提供卡号。
- 活动城市与发卡地分别处理。[农行公交地铁积分抵扣](https://www.abchina.com/CN/PERSONALSERVICES/ABCPromotion/National/ysfcgjdtxjf20261202.htm) 和[中信京东折扣超市](https://creditcard.ecitic.com/heyue/xieyi500.html) 使用 `cities`，具体线路、地址仍以公告为准。北京分行核发的卡用 `issuer` 标记，不以当前所在城市代替。

## 哪些卡不能自动匹配

本次有 28 条规则设置了 `excluded_product_ids`，涉及 12 个产品。每张卡分别判断。持有受限卡的用户如另有符合条件的卡，仍可通过其他卡匹配。未覆盖的产品版本、特殊商户和个人资格还要查看原文。

- 邮储 12 条。按[分享卡](https://www.psbc.com/cn/grfw/xyk/xxplzq/xykqjf/zsxl/202610/t20261014_471909.html)的普通支付限制、[Visa 巴黎奥运主题卡](https://www.psbc.com/cn/grfw/xyk/xxplzq/xykqjf/zsxl/202610/t20261014_471904.html)的境内消费限制，以及[悦享分期商圈卡](https://www.psbc.com/cn/grfw/xyk/xxplzq/xykqjf/zsxl/202612/t20261202_490518.html)、[悦享分期卡升级版](https://www.psbc.com/cn/grfw/xyk/xxplzq/xykqjf/zsxl/202610/t20261014_471912.html)、[装修分期卡](https://www.psbc.com/cn/grfw/xyk/xxplzq/xykqjf/zsxl/202610/t20261014_471913.html)的渠道限制逐项排除。另按[支付宝积分抵现细则](https://www.psbc.com/cn/grfw/xyk/tyhd/qgthhd/202611/t20261126_488526.html)排除无法累计普通积分的指定产品。
- 农行 2 条。按[快捷支付积分加赠](https://www.abchina.com/cn/PersonalServices/ABCPromotion/National/kjzfmyq20261214.htm)及[公交地铁积分抵扣](https://www.abchina.com/CN/PERSONALSERVICES/ABCPromotion/National/ysfcgjdtxjf20261202.htm)对航空联名卡的限制排除东航联名信用卡。
- 兴业 14 条。[6 积分抽奖](https://creditcard.cib.com.cn/promotion/national/20261008.html)不支持仅持指定航空里程卡或外币单标卡的用户。[全币种国际信用卡](https://creditcard.cib.com.cn/apply/products/ZTseries/World.html)在产品库中尚未拆分 Visa 与万事达版本。凡活动排除 Visa 单品牌卡或外币单标卡，暂时不向这一未区分版本的产品自动推荐。支持境内支付的万事达版本可在公开列表中自行核对。

## 更新流程

1. 打开原始规则，逐项比对资格、可用时段、门槛、非现金成本、次数、名额、操作步骤和排除条件。若条款变化，保留同一期原 ID。独立新一期使用新 ID。
2. 在 [JSON Schema](../offers.schema.json) 约定的字段内记录摘要。对照 [产品目录](../data/catalog.json) 写入产品名称与 ID。只有查到公开原文并完成逐项核对，才能更新 `checked_at`。遇到矛盾、失效或无法确认的条件，保留待核验标记。
3. 执行 `python3 -B -m unittest discover -s scripts -p 'test_*.py'`，再执行 `python3 -B scripts/publish.py`。核对 [JSON](../data/feed.json)、[RSS](../data/feed.xml) 与[待核验清单](../data/review.json)，确保过期、未开始及存疑记录不进入已核验 RSS。
