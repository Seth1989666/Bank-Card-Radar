# 银行卡权益雷达 · 0.2 框架
**公共优惠数据，私人持卡配置。** 不需要自建服务器、银行账号或者 API 密钥。不代办开卡、不代领券、不进行交易。

## 立即使用

- [网页版：本地选卡与筛选](https://seth1989666.github.io/Bank-Card-Radar/)
- [公共权益 feed（JSON）](https://seth1989666.github.io/Bank-Card-Radar/data/feed.json) · [RSS](https://seth1989666.github.io/Bank-Card-Radar/data/feed.xml)
- [扫描线索与覆盖日志](https://seth1989666.github.io/Bank-Card-Radar/data/scan.json) · [自动扫描运行记录](https://github.com/Seth1989666/Bank-Card-Radar/actions/workflows/radar.yml)
- 安装 Skill 后仍须在自己的 AI 中开启定时任务；网页版不收集持卡配置，也不直接替人发通知。

## 路线

银行官网 / 公开 App 分享页 / 公众号公开文章 / 云闪付 / 支付宝 / 微信支付 / 电商与生活平台 → 发现线索（机器） → 核验官方细则（独立 AI 或维护者） → 公共 JSON / RSS → 个人 AI 筛选 → 私聊提醒。

- 自动扫描：`scripts/scan.py` 每轮访问已登记公开入口，遵循 robots、限速、域名白名单，不绕过认证。发现新链接和正文变化；不会爬登录态、不会保存正文、不会把标题当成有效权益。失败标明覆盖缺口。
- 核验目录：`offers.json` 保存审核过的结构化条款；不因自动抓取更新 `checked_at`。`data/feed.json` 用北京时间标识当日核验、待复核、未开始、过期。`data/scan.json` 是 **未核验** 线索。`data/feed.xml` 仅列当日已核验且在活动期内的条款。
- 个人匹配：`scripts/radar.py` 读取自己的本地配置；默认只筛持有的卡。地区可留空（仅全国活动）。开卡信息独立 opt-in，不引导为赠品办卡。状态只保存活动 ID 和提醒类型，已领/不符、重复及过期项静默。
- 网页 `index.html` 用浏览器本地存储筛选卡种及地区，默认没有任何个人信息，零第三方脚本和上报代码；页面本身不触发后台推送。
- `channels.json` 是来源矩阵：银行 App、公众号、支付平台、电商平台的公开页逐步纳入。列入矩阵不等于已经自动抓通；需登录的个性化活动不抓、未知条件标待核验。如站点不允许自动访问，人工或用户自己的 AI 可通过合法的公开搜索核验。

## 本机试用 (Python 3.10+)

```sh
python3 -B -m unittest discover -s scripts -p 'test_*.py'
python3 -B scripts/radar.py --demo
python3 -B scripts/publish.py
# 网页仅在自己的电脑查看：
python3 -m http.server 8000 --bind 127.0.0.1
```
访问 http://127.0.0.1:8000/ 。选卡后导出自己的 profile.json 到 ~/.config/bank-card-radar/，不要放回仓库。目录权限设置为仅本人（例如 mkdir -m 700）。个人配置不须提供卡号、账单、姓名、手机号、身份证、验证码、登录 Cookie。历史演示固定 2026-12-26，虚构样例，不是当天优惠。

## 无服务器部署

公开仓库 GitHub Actions [官方定时触发说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) 的工作流每天 08:17、14:17、20:17（北京时间）尝试执行，每次只提交公共扫描和 feed。定时存在延迟和失败可能；公开库 60 日无活动可能被 GitHub 暂停定时工作流，不能承诺实时扫描或全网覆盖。不需要服务器，但需要启用 Actions 和工作流 contents 写权限；首次手动触发并查看 Actions 日志及实际提交。GitHub Pages 已启用 GitHub Actions 方式部署；独立 Pages 工作流在扫描完成或核验目录更新时生成静态页面，仅上传公开数据。

## AI 个性化提醒

安装或导入根目录 SKILL.md 及脚本，选择本人使用且具备联网检索和定时任务的 AI（如 ChatGPT / Codex / OpenClaw 的相应任务宿主）。仅安装不会定时；由用户开启提醒。具体模板见 SCHEDULE.md。每次从公共数据读取、对与用户选择可能匹配的新线索进一步核验，按当天官方规则填写本地 offers.json，再运行本地匹配。对 AI 只有网页读取而不能运行 Python 的情况，可用 SKILL.md 同等检查并私聊提醒，状态保存在自己的宿主。不得自动启用无权限的任务，不向公共仓库上传本地资料。

扫描结果与核验结果分别维护。若需要中央 AI 自动审核全部活动，需另行选择有权限的联网检索/模型执行环境及预算；本框架没有假装已经获得付费 AI 或全网接入。当前先用无密钥扫描器与使用者的现有 AI，降低费用和个人数据集中存储的风险。

## 贡献、安全和边界

公开来源 URL 与最小必要的事实摘要；不复制完整公号文章或活动正文。贡献新的公开官方链接时不得附个人截图、返佣/邀请链接或隐私信息；未审核线索不直接推送。无追踪与无代办；用户只在实际支付前自己验证资格、库存与折扣。所有活动以银行/平台公告和实际收银台为准。未指定开源许可证，发布前由仓库所有者选定；公开可见不等于授权任意再分发。

当前 v0.2 已公开部署；首次 GitHub Actions 实际成功扫描 24 个来源，13 个读取成功，11 个无法确认，共发现 27 条候选。网页版已完成空白选择、添加测试卡匹配、清空本机配置的检查。每日继续核验公开候选。已验证 20 项本地测试通过；真实初次轮询 3 个来源，1 个官网正常发现并实际读取 5 个候选详情，2 个 robots/访问状态未确认。公开搜索已获取下一季度农行开卡礼及邮储跨年积分活动规则。
