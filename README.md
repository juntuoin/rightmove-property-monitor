# Rightmove Property Monitor — 新房源与降价提醒

> **当前状态（2026-11-28，验收通过）：已上 Console（heralded_variety，
> Actor `oziyc6hE8fHyFJFxA`），14 个构建、29 次运行；构建 0.0.14 为
> list-only 定稿。验收试跑 Run `UkufOtUfgHnOeB5tx`：5 行、53 秒、
> $0.036，一次跑通；`priceHistory` 全为空数组、日志无详情页加载行，
> 与 list-only 宣称完全一致。未发布、无商店页；定价：Pay per usage，
> 无单价。代码在 GitHub 私有库 `juntuoin/rightmove-property-monitor`。
> 本 README 对应构建 0.0.14。

## 1. 概述

盯住英国 Rightmove 上一个目标区域的在售房源，返回当前挂牌价、房型、
卧浴与链接，并在有新房源上架或挂牌价变化时提醒你——降价提醒就是
产品本身。

只做在售（BUY），租房不在 v0.1.0。纯列表模式（list-only，第十二轮，
2026-11-28，用户已定）：详情页不再抓，`priceHistory` 恒为 `[]`、
`originalPrice` 恒为 null——第十一轮补跑证明详情页没有任何价格历史
数据源（见 §7），这不是抓取失败，是定稿行为。

## 2. 为什么使用本 Actor

- 英国买房人：在目标区域（如 London）盯着合预算的房子，第一时间知道新上房源与降价，不用每天刷站。
- 房产投资者 / buy-to-let 房东：跟踪一片区域的挂牌价走势，降价房源出现时立刻收到提醒，好去谈价。
- 房产中介 / 买方代理：帮客户盯着指定区域的新房源，把新上房源与变价自动推到工作群或邮箱。
- 搬家 / 换房家庭：只关心某几个区域的 3 卧房源，设好筛选后只收符合条件的房源提醒，不被无关房源打扰。

## 3. 输入参数

必填二选一：`location` 或 `locationIdentifier`（给一个即可；两个都给
时 `locationIdentifier` 赢；schema 里 `required` 为空）。其余全是选填。
默认值以 `.actor/input_schema.json` 为准。

| 参数 | 类型 | 说明 | 默认值 |
|---|---|---|---|
| `location` | string | 区域名，如 `London`。14 个内置映射城市直接解析，不走 typeahead：London → `REGION^87490`、Bristol → `REGION^219`、Camden Town → `REGION^85262`、Manchester → `REGION^904`、Manchester City Centre → `REGION^94019`、Birmingham → `REGION^162`、Edinburgh → `REGION^475`、Glasgow → `REGION^550`、Glasgow City Centre → `REGION^93616`、Leeds → `REGION^787`、Leeds City Centre → `REGION^96885`、Liverpool → `REGION^813`、Liverpool City Centre → `REGION^94022`、York → `REGION^1498`。每个值均来自实测 Rightmove 搜索 URL 或 LOS typeahead 实测回包。注意 Leeds（`REGION^787`）与 Leeds City Centre（`REGION^96885`）是两个不同区域，别混淆；"Edinburgh, City Of"（`REGION^61464`，议会区）没进映射，与 Edinburgh 市（`REGION^475`）也是两个不同区域。其他城市走站内 typeahead；typeahead 全失败时直接传 identifier，或把 `apifyProxyGroups` 切到 `["UNBLOCKER"]` 再跑（见 §7） | —（与 `locationIdentifier` 二选一） |
| `locationIdentifier` | string | 覆盖项：直接给 `REGION^87490` 这类值时忽略 `location`。在浏览器 Rightmove 搜索 URL 里找 | — |
| `propertyType` | string（select） | 房型筛选。允许值：`""`（全部）、`detached`、`semi-detached`、`terraced`、`flat`、`bungalow`、`land`、`park-home`。URL 值未实页核实，抓回后客户端再筛一次（客户端为准） | `""` |
| `bedroomsMin` | integer | 最少卧室数，如 2；服务端 URL 参数 + 抓回后客户端再筛一次 | — |
| `priceMin` | integer | 最低挂牌价（GBP），如 300000；无价房源保留 | — |
| `priceMax` | integer | 最高挂牌价（GBP），如 600000 | — |
| `sortBy` | string（select） | 排序。允许值：`""`（站内默认）、`"6"`（最新）、`"10"`（价升）、`"11"`（价降）。映射未实页核实，见 §7 | `""` |
| `maxItems` | integer | 最多收集条数，去重 + 筛选之后数；每页 24 条 | 50 |
| `maxPagesPerSearch` | integer | 每轮最多翻页数；0 = 不限（到 `maxItems` 或末页为止）；1 = 只第一页 | 0 |
| `onlyNew` | boolean | 开：只推新房源与变价房源；命名 KV store `rightmove-property-state` 记 id → 上次价，新房源与变价才推、价不变跳过。关：每轮返回全量、不通知 | `false` |
| `resetState` | boolean | 开（配合 `onlyNew`）：先清空已记价格，本轮全部当新房源 | `false` |
| `pollSeconds` | integer | 每页等真实房源页的最长轮询秒数 | 90 |
| `requestDelayMs` | integer | 页请求之间的礼貌延迟（毫秒） | 300 |
| `proxyConfiguration` | object | Apify Proxy 标准字段；默认住宅组 GB 出口（运行期默认值）。住宅代理失败时把 `apifyProxyGroups` 改成 `["UNBLOCKER"]` 再跑，代码自动切 `geoip=False` + `ignore_https_errors` context | 住宅组 / GB |
| `webhookUrl` | string | 增量通知 webhook；只在 `onlyNew` 有新/变价时 POST 一次 | — |
| `webhookHeaders` | object（JSON） | webhook 附加头，如 `{"Authorization": "Bearer <token>"}` | — |
| `slackWebhookUrl` | string | Slack Incoming Webhook URL；只在 `onlyNew` 有新/变价时用 | — |
| `telegramBotToken` | string | Telegram 机器人 token（来自 @BotFather）；需配 `telegramChatId` | — |
| `telegramChatId` | string | Telegram 接收方 chat ID（频道、群组或用户 ID） | — |

## 4. 输入示例

仓库里的 `test-input.json`（验收试跑用的同一份输入，试跑时把
`maxItems` 降到 5）：

```json
{
  "bedroomsMin": 2,
  "location": "London",
  "maxItems": 10,
  "onlyNew": false,
  "pollSeconds": 90,
  "priceMax": 600000,
  "priceMin": 300000,
  "propertyType": "",
  "proxyConfiguration": {
    "apifyProxyCountry": "GB",
    "apifyProxyGroups": ["RESIDENTIAL"],
    "useApifyProxy": true
  },
  "resetState": false,
  "sortBy": "6"
}
```

## 5. 输出

**去向：** Apify dataset。运行中逐条推送（`pushed <id>`），跑完在
Dataset 里下载 JSON / CSV，或经 API 取。输出 18 个字段，`id` 第一列；
每行是搜索页上的一条房源。

**记录结构：** 必填字段（正常跑下来一定有值）是 `id`、
`currency`、`listingUrl`、`images`、`priceHistory`、`scrapedAt`；其余
12 个字段 key 恒在、值可能为 null 或空（见 §6，下游一律 null-check）。
幂等键是 **`id`**（站方 property id，字符串）：同一轮内按 `id` 去重
（推广位重复出现不会被当成新房源）；`onlyNew` 开时跨轮按 `id` 查 KV
store 记的上次价，只推新房源与变价。

**完整示例记录**（验收 Run `UkufOtUfgHnOeB5tx` 中的 95881521，构建
0.0.14）：

```json
{
  "id": "95881521",
  "title": "East End Road, N2",
  "price": 450000,
  "currency": "GBP",
  "originalPrice": null,
  "propertyType": "Apartment",
  "bedrooms": 3,
  "bathrooms": 1,
  "sizeSqft": null,
  "tenure": null,
  "location": "East End Road, N2",
  "listingUrl": "https://www.rightmove.co.uk/properties/95881521",
  "imageUrl": "https://media.rightmove.co.uk/<first-image>",
  "images": ["https://media.rightmove.co.uk/<first-image>"],
  "priceHistory": [],
  "soldPrice": null,
  "description": null,
  "scrapedAt": "2026-11-28T<run-time>Z"
}
```

注：`imageUrl` / `images` 与 `scrapedAt` 的确切时间是每条房源、每轮
运行都不同的值；验收数据集未随报告存档，此处以占位表示、不编造具体
链接与时间（实跑里 `imageUrl` 取 `images` 首条，都是搜索页 payload
给的 `media.rightmove.co.uk` 链接；`scrapedAt` 是本轮抓取时间的 UTC
ISO 8601）。其余字段均为该条记录的真实值：价格、地址、房型、卧浴已
与原站逐条核对；`sizeSqft` / `tenure` / `soldPrice` / `description`
在该条记录里为空——搜索页 payload 未提供（见 §7）。

## 6. 字段参考

本输出没有嵌套对象字段；`images` 是字符串数组，`priceHistory` 是
数组（list-only 下恒为空）。"必填"指正常跑下来一定有值，"选填"指
key 恒在、值可能为 null 或空数组。

| 字段 | 必填 / 选填 | 说明 |
|---|---|---|
| `id` | 必填 | 站方 property id（字符串），去重与增量的锚点 |
| `title` | 选填（通常有值） | 展示地址；Rightmove 卡片标题就是地址，站上没有单独的 title 字段 |
| `price` | 选填（通常有值） | 挂牌价，GBP 数字；POA（价格面议）时为 null |
| `currency` | 必填 | 恒为 `GBP`（只做英国在售） |
| `originalPrice` | 选填 | 恒为 null——没有价格历史可推导（list-only，见 §7） |
| `propertyType` | 选填 | 如 `Apartment`；搜索页 payload 给什么就是什么 |
| `bedrooms` | 选填 | 卧室数，整数 |
| `bathrooms` | 选填 | 浴室数，整数 |
| `sizeSqft` | 选填 | 面积（平方英尺）；搜索页常不给（原站写 Ask agent 时为空） |
| `tenure` | 选填 | 如 Freehold / Leasehold；搜索页常不给 |
| `location` | 选填（通常有值） | 与 `title` 相同（展示地址） |
| `listingUrl` | 必填 | `https://www.rightmove.co.uk/properties/<id>` |
| `imageUrl` | 选填 | `images` 首条；无图时为 null |
| `images` | 必填 | 图片 URL 字符串数组；可为空数组 |
| `priceHistory` | 必填 | 恒为 `[]`——不是抓取失败，是 list-only 定稿（见 §7） |
| `soldPrice` | 选填 | Land Registry 成交价；搜索页常不给，通常为 null |
| `description` | 选填 | 房源描述；搜索页常不给，通常为 null |
| `scrapedAt` | 必填 | 本轮抓取时间的 UTC ISO 8601，如 `2026-11-28T…Z` |

## 7. 数据保证与处理

- **尽力提取，不编数据：** 字段以搜索页 `__NEXT_DATA__` 的
  `props.pageProps.searchResults.properties` 为准（每页 24 条）；
  payload 没给的字段留 null，不猜、不拿详情页补——详情页根本不抓。
- **选填字段一律 null-check：** `price`（POA）、`title`、
  `propertyType`、`bedrooms`、`bathrooms`、`sizeSqft`、`tenure`、
  `location`、`imageUrl`、`soldPrice`、`description` 都可能为 null；
  `images` 可能是空数组。`priceHistory` 恒为 `[]`、
  `originalPrice` 恒为 null 是定稿行为，不是失败。
- **去重键：** `id`。同一轮内按 `id` 去重；`maxItems` 在去重与筛选
  之后数。翻页用 `index` 参数（0 / 24 / 48 …）；一页 < 24 条即末页。
- **限制（主动写）：**
  - **无价格历史：** 十轮复试、五种诊断手段（outcome 分类、证据后缀、
    page-structure 行、响应嗅探）最终证明详情页没有任何价格历史数据
    源——无 `__NEXT_DATA__`、无 JSON-LD、无带历史键的 JSON 块、无业务
    接口（嗅探到的只有 OneTrust 同意端点），DOM 文字里 reduced on 只
    覆盖 1/5，不做提取。`fetchDetails` / `sniffDetailResponses` 输入
    已删，详情抓取阶段整个去掉。完整证据链见 TEST_REPORT.md
    第十、十一、十二轮。
  - **`sortBy` 映射未实页核实：** 6 = 最新、10 = 价升、11 = 价降是常见
    值，未经实页核实；`propertyTypes` / `minPrice` / `maxPrice` /
    `minBedrooms` URL 参数名同样未实页核实。即使服务端参数名错了，
    客户端二次筛选保证输出不错，但会丢覆盖量。
  - **`resultCount` 真实字段名未核实：** 代码按候选顺序试
    `resultCount` → `totalResults` → `resultsCount` → `count` →
    `numberOfProperties` → `totalCount`，都没有时翻页靠"末页 < 24 条"兜底。
  - **一页 25 条：** 曾一页数到 25 条（预期 24），很可能是多 1 条置顶 /
    推广房源；去重逻辑已就绪，推广位重复 id 不会被当成新房源。
  - **typeahead：** 未进 14 城映射的城市走 typeahead，住宅代理下 LOS
    与旧端点双双 403；暖会话重试已证伪（构建 0.0.4 Manchester 复试：
    暖会话后 LOS 仍 403——住宅出口 IP 在边缘层被标记，不是会话门控）。
    出路只有两条：直接传 `locationIdentifier`（在浏览器 Rightmove
    搜索 URL 里找），或切 `apifyProxyGroups` 到 `["UNBLOCKER"]` 再跑。
    typeahead 解析器同时接受 JSON 与 XML 回包。
  - **数据位置与反爬：** 纯 HTTP（数据中心出口）搜索页与
    `/api/_search` 均 403、Varnish `Error 54113`，边缘直接拒绝；只走
    Camoufox + 住宅代理（GB 出口）读浏览器里的 `__NEXT_DATA__`，
    不要直接调 `/api/_search`。住宅代理失败时不用重建：输入
    `apifyProxyGroups` 改成 `["UNBLOCKER"]` 再跑。

## 8. 如何运行（How to Run）

三步跑起来：

1. **填输入：** `location` 填区域名（如 `London`；14 个内置映射城市直接解析，不走 typeahead），或直接填 `locationIdentifier`（如 `REGION^87490`）。再加筛选：`bedroomsMin`、`priceMin` / `priceMax`、`propertyType`、`sortBy`（`6` 最新、`10` 价升、`11` 价降，映射未实页核实）。代理不用填：默认住宅组 GB 出口。
2. **点运行：** Console → 本 Actor → 点 Start。5 条约 1 分钟；日志里应只有搜索页行（`Page N: M listings`、`pushed <id>`），没有任何详情页加载行——这是 list-only 定稿的正确表现（`priceHistory` 恒为 `[]`、`originalPrice` 恒为 null，不是失败）。
3. **排定时：** 下面配方照抄，打开 `onlyNew` 只收新房源与变价。

### 定时配方（Monitoring recipe）

每天早上盯 London 新房源与降价，只推有变化的：

- Input: `location: "London"`, `bedroomsMin: 2`, `priceMin: 300000`, `priceMax: 600000`, `sortBy: "6"`, `maxItems: 50`, `onlyNew: true`, `webhookUrl: <你的接收端>`。
- Schedule: 每天 09:00（Console → Actor → Schedules）。
- Result: webhook 每轮只收到新房源与变价房源（全量字段、不限条数）；Slack / Telegram 只推 id、标题、链接、状态四字段（状态词英文 `— NEW` / `— Price changed`，超长拆多条）。

## 9. 如何在 Apify 上运行

1. **打开 Actor：** Apify Console → Rightmove Property Monitor（Actor
   `oziyc6hE8fHyFJFxA`）→ 点 Start / Try it。
2. **配参数：** `location` 填区域名（如 `London`；14 个内置映射城市
   直接解析，不走 typeahead），或直接填 `locationIdentifier`
   （如 `REGION^87490`）。再加筛选：`propertyType`、`bedroomsMin`、
   `priceMin` / `priceMax`、`sortBy`（`6` 最新、`10` 价升、`11` 价降，
   映射未实页核实）。代理不用填：默认住宅组 GB 出口。
3. **设上限：** `maxItems`（最小验证规模 5；默认 50，去重与筛选之后
   数）；Run options 选内存 **4096 MB**、超时 **300 秒**（验收试跑实测
   配置；`.actor/actor.json` 里的默认值仍是 2048 MB——平台试跑的内存与
   超时是每次运行的 Run options 设置，不是仓库默认值；实测内存峰值
   ≤ 1.7 GB，2048 MB 也装得下，但以跑通的 4096 MB / 300 秒为准）。
4. **点 Start：** 等运行结束（5 条约 1 分钟）。日志里应只有搜索页行
   （`Page N: M listings`、`pushed <id>`），没有任何详情页加载行——
   这是 list-only 定稿的正确表现。
5. **下载结果：** Dataset → Download（JSON / CSV），`id` 第一列；或
   直接调 API 取。`priceHistory` 恒为 `[]`、`originalPrice` 恒为
   null——预期内，不是失败。

## 10. 定时与自动化

- **定时：** Console → Schedules → Create schedule → 选本 Actor →
  Cron（如每天 09:00）→ 填好保存的输入 → Save。定时跑建议把
  `onlyNew` 打开，只收新房源与变价，不重复推全量。
- **Webhook：** 配 `webhookUrl`，`onlyNew` 有新/变价时每轮 POST 一次
  JSON（`{source, newOrChanged, total, items}`，全量字段、不限条数）；
  自建接收端收下后自行入库或转发。
- **Zapier：** Apify app → 以"Run finished"或"New dataset items"为触发
  → 接 Google Sheets（追加成行）、Slack、Email 等后续步骤。
- **Make：** Apify 模块（Watch Dataset Items / Run an Actor）→ 后续
  模块接 Google Sheets、Slack、Gmail。
- **Google Sheets：** 经 Zapier / Make 把新条目追加成行；或 webhook
  接收端直接写表。
- **Slack / Discord：** Slack 直接配 `slackWebhookUrl`（只推 id /
  title / url / 状态四字段，状态词英文 `— NEW` / `— Price changed`，
  超长拆多条）；Discord 用 `webhookUrl` 填 Discord Webhook 地址，收
  到的是原始 JSON，如需按 Discord 格式排版走 Zapier / Make 中转。
- **Email：** Actor 本身不直接发邮件；经 Zapier / Make 把新/变价条目
  发邮件，或 webhook 接收端发信。
- **通知与增量（与 §3、§5 对应）：** 通知只在 `onlyNew` 有新/变价时
  发；各渠道独立，通知失败不影响主流程；`resetState` 开一次即清空
  重记。

## 11. 性能

| 规模 | 条数 | 耗时 | 费用 | 口径 |
|---|---|---|---|---|
| 小 | 5 | 53 秒 | $0.036 | **实测**：验收 Run `UkufOtUfgHnOeB5tx`，构建 0.0.14，一次跑通 |
| 中 | 25（1 页） | 约 1.5–2 分钟 | 约 $0.06–0.18 | 推算：按 10 条历史实测（47 秒，构建 0.0.5，详情页加载全部失败、实际以列表为主）推边际速率；按 5 条实测单条成本线性外推的上限是 4.5 分钟 / $0.18 |
| 大 | 50（默认 `maxItems`，2–3 页） | 约 2–3 分钟 | 约 $0.12–0.36 | 推算：同上口径；按 5 条实测单条成本线性外推的上限是约 9 分钟 / $0.36 |

说明：53 秒里大部分是浏览器启动等固定成本，条数上去后单条成本摊
薄——线性外推是保守上限，实际值偏向边际速率一档。Run 超时 300 秒按
边际速率够用。费用按平台实际账单为准，上表为实测与推算。

## 12. 合规与伦理

- **只采公开数据：** Rightmove 公开搜索页，不登录、不绕过账号墙，不
  碰任何需要身份验证的内容。
- **合规使用：** 遵守 Rightmove 服务条款，尊重站方 robots.txt 与访问
  频率；数据仅供个人监控自用（盯自己的目标区域），不转售、不批量
  倒卖房源库。
- **隐私：** 房源是公开广告，Actor 不提取中介电话等私人联系方式；
  通知只发房源 id / 标题 / 链接 / 状态四字段，不含额外个人信息。
- **反滥用：** 默认请求延迟 300 毫秒、每页轮询有上限；不要用高频大
  并发刷站；`maxItems` 按需设，不要全站拉取。

## 13. 支持

有问题去 GitHub 仓库 Issues tab（`juntuoin/rightmove-property-monitor`
→ Issues）提问，附上已脱敏的输入（去掉 webhook URL、bot token、
chat ID 等凭据）与 Run ID。

---

- 测试：`tests/test_logic.py`（unittest，纯函数）：
  `python -m unittest discover -s tests -v`；`npx -y apify-cli
  validate-schema`（不带路径，按 actor.json 引用校验；直接拿路径验
  output 文件会误跑 input 校验器，是已知假阳性）。浏览器实路只能在
  平台跑（免费账号未开 Proxy external access，外部机器连不上
  proxy.apify.com）。
- 完整开发与取证记录见 TEST_REPORT.md。
