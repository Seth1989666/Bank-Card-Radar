# 银行与卡种目录

## 数据边界

[监管总局法人名单](https://www.nfra.gov.cn/cn/view/pages/governmentDetail.html?docId=1268142&itemId=863)于 2026 年 8 月 14 日发布，登记时点为 **2025 年 12 月 31 日**。从[原始 PDF](https://www.nfra.gov.cn/chinese/docfile/2026/1dcdad9de86f4d9d889356bb64cb313e.pdf)的 3,619 个法人中按机构类型选取 2,796 家。每家保留监管机构编码和原始页码，名称去掉公司组织形式后缀。后续吸收合并、改名、退出及实际发卡情况仍须另查。

| 登记类型 | 法人数 | 已收录卡种的机构数 |
| --- | ---: | ---: |
| 国有大型商业银行 | 6 | 6 |
| 股份制商业银行 | 12 | 12 |
| 城市商业银行 | 123 | 3 |
| 农村商业银行 | 1,398 | 1 |
| 村镇银行 | 1,177 | 0 |
| 外资法人银行 | 41 | 0 |
| 民营银行 | 19 | 0 |
| 农村合作银行 | 18 | 0 |
| 直销银行、住房储蓄银行 | 2 | 0 |

2026 年 12 月 28 日首批核对 22 家银行、512 款产品。19 家有信用卡，共 420 款。16 家有借记卡，共 92 款。有卡组织信息的 120 款，有等级信息的 209 款。未确认的字段保留 null。卡种核对只确认银行公开列示过该产品，包含历史持卡人仍可能使用的产品。活动参与、具体等级、发卡区域、库存、在发状态需分别核对。

产品记录见 [data/catalog.json](../data/catalog.json)。每条 url 指向银行官方网站的具体产品、分类目录、产品识别表或点名该产品的官方条款。示例可查[邮储信用卡](https://www.psbc.com/cn/grfw/xyk/xxplzq/xykqjf/)、[邮储借记卡](https://www.psbc.com/cn/grfw/yxk/jjkqjf/)、[中行信用卡](https://www.boc.cn/bcservice/bc1/index.html)、[中行借记卡](https://www.boc.cn/bcservice/bc2/)、[北京农商银行凤凰卡](https://www.bjrcb.com/pc/cn/card/fhjzk/xyk/list_1.shtml)。[华夏等级表](https://creditcard.hxb.com.cn/creditcard/khfw/cjwt/2026081622260613736/index.shtml)注明数据截至 2022 年 7 月，记录单列 source_as_of。每条 checked_at 指核对目录名称的时间，不代表核验优惠的时间。

## 重跑与更新

从仓库根目录运行。离线测试仅用标准库，重读 PDF 和采集网页时使用独立环境。保持临时文件在仓库外。

```sh
python3 -B -m unittest discover -s scripts -p 'test_catalog.py'
scratch=$(mktemp -d)
python3 -m venv "$scratch/venv"
"$scratch/venv/bin/python" -m pip install beautifulsoup4==4.15.0 pypdf==6.21.4
curl --fail --max-time 45 -o "$scratch/banks.pdf" https://www.nfra.gov.cn/chinese/docfile/2026/1dcdad9de86f4d9d889356bb64cb313e.pdf
"$scratch/venv/bin/python" scripts/catalog.py --registry "$scratch/banks.pdf" > "$scratch/registry.json"
"$scratch/venv/bin/python" scripts/catalog.py > "$scratch/review.json"
```

- 名单按固定摘要、序号及分类计数验证。新版本需重新检查登记时间、机构口径和附件，更新 REGISTRY、COUNTS 后按监管编码比对增删改。保留旧 ID 映射，避免把合并前的卡自动标成新银行的产品。
- 产品发现脚本单独运行，沿用公共扫描的 HTTPS、robots、禁止自动跳转、超时、大小和限速限制。每次列出访问结果和未审核候选，不写入生产目录，不会自动刷新 checked_at。首次对 11 个入口读通 9 个，中行 2 个入口因 robots 无法确认跳过。其余银行通过查阅官方公开产品页补录。目前尚未实现所有官网自动增量采集。
- 候选需人工检查主体、卡种、发行市场、是否为系列或旧称、卡组织及等级。一个系列含多个可独立匹配版本时优先分列，例如招行经典版白金卡磁条版与芯片版。不得以持有系列中任意一款推断具体版本。境外发行卡、申请表、推广跟踪链接、个人输入和无法识别的名称排除。保留必要的产品名称和事实字段。
- 新卡通过 scripts/catalog.py 中的 card 函数生成初始 ID，依据机构、信用或借记类别及标准化名称区分。ID 发布后冻结。产品更名时保留原 ID，原名并入 aliases，来源换址只更新 url。跨银行同名产品不能共用 ID。新增发卡行时为 test_catalog.py 补充官方域名白名单。
- 更新后执行全量 Python 测试，确保卡种来源、唯一 ID、别名冲突和优惠适用范围均通过。优惠中的 product_ids 与目录产品一一对应。目录缺失或只有用户反馈时，暂缓关联专属优惠。

## 地区与开户指南

markets 预留 CN、HK、MO、TW。其他市场后续使用独立地区代码，银行 ID 需全局唯一。开户指南 guides 当前为空。未来各条可包含 id、market、bank_id、可选 product_ids、materials、eligibility、fees、channels、notes、url、checked_at 和有效期。只有官方要求核验后才可发布。仅记录材料类型，不保存申请人的证明文件、证件或账号。
