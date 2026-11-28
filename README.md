# Rightmove Property Monitor — New Listings & Price Drop Alerts

> **当前状态（2026-11-28，验收通过）：已上 Console（heralded_variety，
> Actor `oziyc6hE8fHyFJFxA`），14 个构建、29 次运行；构建 0.0.14 为
> list-only 定稿。验收试跑 Run `UkufOtUfgHnOeB5tx`：5 行、53 秒、
> $0.036，一次跑通；`priceHistory` 全为空数组、日志无详情页加载行，
> 与 list-only 宣称完全一致。未发布、无商店页、未定价（发布与定价
> 按用户要求本轮不管）。代码在 GitHub 私有库
> `juntuoin/rightmove-property-monitor`。

## 这是什么（阶段 0：需求）

给英国买房人 / 房产投资者盯目标区域房源的**挂牌价变化**，不是“能抓
Rightmove”：

- 输入一个区域（如 London）+ 筛选，返回当前在售房源：价格、房型、
  卧室/浴室、面积、tenure、链接；
- 纯列表模式（list-only，第十二轮，2026-11-28，用户已定）：详情页
  不再抓——第十一轮补跑证明它没有任何价格历史数据源；`priceHistory`
  恒为 `[]`、`originalPrice` 恒为 null，`description` / `soldPrice` /
  `tenure` / `sizeSqft` 只有搜索页 payload 里带才有值（通常没有）；
- `onlyNew` 开时，记住 id → 上次价，只推新房源与变价房源到
  webhook / Slack / Telegram —— 降价提醒是产品本身，不是附加功能。

建议商店名：**Rightmove Property Price Monitor — New Listings &
Price Drop Alerts**。只做在售（BUY），租房是另一套搜索与周价，
v0.1.0 不做。

## 技术选型（探针依据）

| 路线 | 结果 |
|---|---|
| 纯 HTTP（数据中心出口） | 搜索页与 `/api/_search` 均 403 / 425 B ×3，Varnish `Error 54113`，无厂商特征、无 JS 挑战 —— 边缘直接拒绝，出局 |
| Camoufox + 住宅代理（GB 出口） | 平台试跑 `yzivbgQvpuXWTF9kf`（构建 0.0.2）`passed_waf=true`、HTTP 200、无挑战、1.4 MB 页 —— **已验证** |
| 直接调 `/api/_search` | 同样被边缘层拦，**不要调**；只在浏览器里拿页面 `__NEXT_DATA__` 解析 |

- 数据位置（2026-11-28 诊断核实）：搜索页 `__NEXT_DATA__` 的
  `props.pageProps.searchResults.properties`，每页 24 条。
- 不要用字面子串计数判定数据：`"propertyData"` 在售房搜索页上根本不
  存在，`"soldPrice"` 是详情页 Land Registry 成交价字段 —— 两者在
  真实页上都是 0。
- 25 条问题：一页曾数到 25 条（预期 24），很可能多 1 条置顶/推广房源。
  完整版按 property id 去重（`dedupe_items`），推广位重复出现不会被当成
  新房源；`maxItems` 在去重与筛选之后数。
- 住宅代理失败时不用重建：输入 `apifyProxyGroups` 改成 `["UNBLOCKER"]`
  再跑，代码自动切 `geoip=False` + `ignore_https_errors` context
  （KW / #6 / #11 同款）。
- 内存：跑的时候选 **4096 MB**（验收试跑实测配置；Camoufox 需要，
  2026-11-28 构建 0.0.14 的 Run `UkufOtUfgHnOeB5tx` 即以 4096 MB 跑
  通，53 秒）；Run options 超时设 **300 秒**（同次实跑配置）。
  注意 `.actor/actor.json` 里的默认值仍是 2048 MB——平台试跑的内存与
  超时是每次运行的 Run options 设置，不是仓库默认值；实测内存峰值
  ≤ 1.7 GB，2048 MB 也装得下，但以跑通的 4096 MB / 300 秒为准。

## 输入

必填二选一：`location` 或 `locationIdentifier`（给一个即可；两个都给
时 `locationIdentifier` 赢）。其余全是选填：

- 内置映射（Round 3 建、Round 4 扩到 12 个、Round 5 加 Leeds 到 13 个、Round 6 加 York 到 14 个，2026-11-28）：London →
  `REGION^87490`、Bristol → `REGION^219`、Camden Town → `REGION^85262`、
  Manchester → `REGION^904`、Manchester City Centre → `REGION^94019`、
  Birmingham → `REGION^162`、Edinburgh → `REGION^475`、Glasgow →
  `REGION^550`、Glasgow City Centre → `REGION^93616`、Leeds → `REGION^787`、
  Leeds City Centre → `REGION^96885`、Liverpool → `REGION^813`、Liverpool City Centre →
  `REGION^94022`、York → `REGION^1498`。每个值均来自实测、真实 Rightmove 搜索 URL 或 LOS typeahead
  实测回包（见 `src/main.py::KNOWN_LOCATION_IDENTIFIERS` 注释），填城市名即直接用，
  不走 typeahead —— 即使两个 typeahead 端点都 403 也能跑。注意：Leeds
  （`REGION^787`，Round 5，2026-11-28 UNBLOCKER 下 LOS 回的是 XML
  `<TypeaheadDTO><matches><matches><id>787</id><type>REGION</type>
  <displayName>Leeds, West Yorkshire</displayName>`）和 Leeds City Centre
  （`REGION^96885`）是两个不同区域，别混淆；York（`REGION^1498`，Round 6，
  2026-11-28 UNBLOCKER 下 LOS typeahead 实测回包
  `<displayName>York, North Yorkshire</displayName>`）也是同一路数进的映射；"Edinburgh, City Of"
  （`REGION^61464`，议会区）也没进，与 Edinburgh 市（`REGION^475`）
  是两个不同区域。其他城市仍走 typeahead；typeahead 全失败时直接传
  identifier，或把 `apifyProxyGroups` 切到 `["UNBLOCKER"]` 再跑。
  **暖会话重试已证伪（Round 4，2026-11-28，构建 0.0.4 Manchester
  复试：暖会话后 LOS 仍 403）**——住宅出口 IP 在边缘层被标记，不是会话
  门控；代码里第 4 路还留着（一次廉价请求，显式 30 秒超时），但不要再
  指望它。typeahead 解析器同时接受 JSON 与 XML（Round 5）：先按
  content-type 分流，再按内容嗅探兜底。
- 详情页诊断史（Round 4–11）→ 第十二轮定论：十轮复试、五种诊断手
  段（outcome 分类、证据后缀、page-structure 行、响应嗅探）最终证明
  详情页没有任何价格历史数据源——无 `__NEXT_DATA__`、无 JSON-LD、
  无带历史键的 JSON 块、无业务接口（嗅探到的只有 OneTrust 同意端
  点），DOM 文字里 reduced on 只覆盖 1/5。用户已定改走纯列表模
  式：详情抓取阶段整个去掉，`fetchDetails` / `sniffDetailResponses`
  输入已删，`priceHistory` 恒为 `[]`。完整证据链见 TEST_REPORT.md
  第十、十一、十二轮。

| 输入 | 说明 |
|---|---|
| `location` | 区域名；经站内 typeahead 解析为 locationIdentifier，解析不到时报错并提示直接传 identifier |
| `locationIdentifier` | 覆盖项：直接给 `REGION^87490` 这类值时忽略 `location` |
| `propertyType` | 下拉：detached / semi-detached / terraced / flat / bungalow / land / park-home（URL 值未实页核实，见下） |
| `bedroomsMin`、`priceMin`、`priceMax` | 筛选；服务端 URL 参数 + 抓回后客户端再筛一次（客户端为准） |
| `sortBy` | 下拉：`""` 站内默认、`6` 最新、`10` 价升、`11` 价降（映射未实页核实，见下） |
| `maxItems` | 默认 50，去重+筛选之后数 |
| `maxPagesPerSearch` | 默认 0 = 不限（到 maxItems 或末页为止）；1 = 只第一页 |
| `onlyNew` / `resetState` | 增量开关；KV store `rightmove-property-state` 存 id → 上次价 |
| `pollSeconds` | 默认 90，每页等真实页的最长轮询 |
| `proxyConfiguration` | Apify Proxy 标准字段；默认住宅组 GB 出口 |
| `webhookUrl` / `webhookHeaders`、`slackWebhookUrl`、`telegramBotToken` / `telegramChatId` | 通知三渠道；只在 `onlyNew` 有新/变价时用 |

## 输出（18 字段，id 第一列）

顺序按“标识 → 价格 → 房子 → 链接 → 交易背景”分组，相近字段挨着：

```
id, title, price, currency, originalPrice, propertyType, bedrooms,
bathrooms, sizeSqft, tenure, location, listingUrl, imageUrl, images,
priceHistory, soldPrice, description, scrapedAt
```

- `id` = 站方 property id（字符串），稳定唯一，去重与增量的锚点。
- `title` = display address（Rightmove 卡片标题就是地址，站上没有单独
  的 title 字段）。
- `currency` 恒为 `GBP`（只做英国在售）。
- `originalPrice` 恒为 null —— 没有价格历史可推导（见下）。
- `priceHistory` 恒为 `[]` —— 不是抓取失败，是站点详情页没有价格
  历史数据源（见下）。
- `soldPrice` 只有搜索页 payload 里带才有值（通常没有），无则 null。
- `description` / `tenure` / `sizeSqft` 只有搜索页 payload 里带才
  有值（通常没有）；详情页不再抓。

**纯列表模式（list-only，第十二轮，2026-11-28，用户已定）**：第十一轮
补跑（构建 0.0.13，住宅代理，伦敦 5 条，59 秒）证明详情页拿不到价格
历史——5 条详情页全部完整取证：无 `__NEXT_DATA__`、无 JSON-LD、最大
的内联脚本全是 JS 代码、10 个标记里只有 `propertyData=true`（仅 1 条
有 DOM 文字 "reduced on"）；响应嗅探到的全部是 OneTrust cookie 同意
端点，没有任何一条 Rightmove 业务接口。结论：价格历史不在详情页的
任何结构化载体里，DOM 文字提取覆盖率只有 1/5、不做。`fetchDetails`
与 `sniffDetailResponses` 两个输入已从 schema 删除，详情页抓取阶段
整个去掉；`priceHistory` 字段保留在输出里恒为空数组（下游兼容），
`originalPrice` 恒为 null。证据原文见 TEST_REPORT.md 第十一、十二轮。
- 翻页：`index` 参数，0 / 24 / 48 …；一页 < 24 条即末页；
  `resultCount` 若能读到也用于停页判断。

## 怎么跑（How）

一次运行 = 一个区域 + 一组筛选，返回当前在售房源列表：

1. **填输入**：`location` 填区域名（如 `London`；14 个内置映射城市
   直接解析，不走 typeahead），或直接填 `locationIdentifier`
   （如 `REGION^87490`）。再加筛选：`propertyType`、`bedroomsMin`、
   `priceMin` / `priceMax`、`sortBy`（`6` 最新、`10` 价升、`11` 价降，
   映射未实页核实）、`maxItems`（默认 50，去重与筛选之后数）。
   代理不用填：默认住宅组 GB 出口；住宅代理失败时把
   `apifyProxyGroups` 改成 `["UNBLOCKER"]` 再跑。
2. **跑**：Run options 选内存 **4096 MB**、超时 **300 秒**（验收试跑
   实测配置）。最小验证规模：`maxItems` 5，London，约 1 分钟、
   约 $0.04（验收试跑 Run `UkufOtUfgHnOeB5tx`：5 行、53 秒、$0.036）。
3. **拿结果**：数据集 18 字段，`id` 第一列；每行是搜索页上的一条
   房源，含价格、房型、卧室/浴室、链接与图片。`priceHistory` 恒为
   `[]`、`originalPrice` 恒为 null——这是 list-only 定稿的正确表现，
   不是失败：Rightmove 详情页没有任何价格历史数据源（第十二轮
   定论，证据见 TEST_REPORT.md 第十一、十二轮），详情页根本不抓。
   `description` / `soldPrice` / `tenure` / `sizeSqft` 只有搜索页
   payload 里带才有值，通常为空。
4. **增量与通知**：想只收新房源与变价，把 `onlyNew` 打开（默认关）：
   命名 KV store `rightmove-property-state` 记 id → 上次价，新房源
   与变价才推、价不变跳过；`resetState` 开一次即清空重记。通知配
   `webhookUrl` / `slackWebhookUrl` / `telegramBotToken` +
   `telegramChatId` 三选一或全配，跑完 POST 一次：webhook 发全量
   字段，Telegram / Slack 只推 id / title / url / 状态四字段
   （`— NEW` / `— Price changed`），超长自动拆多条。通知只在
   `onlyNew` 有新/变价时发；各渠道独立，通知失败不影响主流程。

## 通知与增量（照搬 DBA / Guloggratis 模式）

- `onlyNew` 开：命名 KV store `rightmove-property-state`，`seen-prices`
  存 id → 上次价；新房源与变价推送、价不变跳过；`resetState` 清空重记。
- 跑完 POST 一次；webhook 发全量字段（`{source, newOrChanged, total,
  items}`，每条带 id，不限条数）；Telegram / Slack 只推
  id / title / url / 状态四字段，状态词英文 `— NEW` / `— Price changed`，
  超长拆多条（Telegram 4096 字、Slack 40000 字），不截断、不丢条。
- 各渠道独立，通知失败不影响主流程；通知只在 `onlyNew` 有新/变价时发。

## 尚未核实（平台试跑时必须核对，见 TEST_REPORT.md）

1. **`resultCount` 真实字段名**：探针试跑时 `searchResults.resultCount`
   未找到（null）。代码按候选顺序试
   `resultCount` → `totalResults` → `resultsCount` → `count` →
   `numberOfProperties` → `totalCount`，都没有时翻页靠“末页 < 24 条”
   兜底。试跑时看数据集日志里 `resultCount=` 到底是多少、来自哪个键。
2. **`sortBy` 映射**：6 = 最新、10 = 价升、11 = 价降是任务简报给的常见值，
   未经实页核实。试跑时在浏览器里点一次排序，看地址栏实际的 `sortType`。
3. **`propertyTypes` / `minPrice` / `maxPrice` / `minBedrooms` 参数名**：
   同样未实页核实；即使服务端参数名错了，客户端二次筛选保证输出不错，
   但会丢覆盖量 —— 试跑时核对返回条数是否符合预期。
4. **详情页价格历史 —— 已定性：拿不到，改走纯列表模式（第十二轮，
   2026-11-28，用户已定）**：第十一轮补跑（构建 0.0.13，住宅代理，
   伦敦 5 条）5 条详情页 page-structure 行全部完整：`ld=[]`、最大内联
   脚本全是 JS 代码、10 个标记里只有 `propertyData=true`（仅 1 条有
   "reduced on"）；api-response 嗅探到的全部是 OneTrust cookie 同意端
   点，无任何 Rightmove 业务接口；priceHistory 0/5。结论：详情页无
   `__NEXT_DATA__`、无 JSON-LD、无带历史键的 JSON 块、无业务接口；
   DOM 文字提取只覆盖 1/5，不做。`priceHistory` 恒为 `[]`，
   `originalPrice` 恒为 null，`fetchDetails` / `sniffDetailResponses`
   输入已删，详情抓取阶段整个去掉。证据原文见 TEST_REPORT.md
   第十一、十二轮。
5. **typeahead 端点**（`los.rightmove.co.uk/typeahead?query=…&limit=10&exclude=STREET`，
   2026-11-28 第二轮修复后主路径；旧 `www…/typeahead/uknostreet/<query>.json` 仅作回落）：
   住宅代理下 LOS 与旧端点双双 403（2026-11-28 两轮复试），**暖会话重试
   也已证伪**（构建 0.0.4 Manchester：暖会话后 LOS 仍 403，边缘层标记的
   是住宅出口 IP，不是会话）。未进内置映射的城市只有两条路：直接传
   `locationIdentifier`（在浏览器 Rightmove 搜索 URL 里找），或切
   `apifyProxyGroups` 到 `UNBLOCKER` 再跑。
6. **25 条里多那 1 条的性质**：去重逻辑已就绪，但“推广位”只是推测；
   试跑时看去重前后条数差，确认多出的是重复 id 还是真的第 25 条不同房源。
   London 复试已确认一件事：10 条 id 均为 8 位纯数字（如 `93283044`）。

## 测试

- `tests/test_logic.py`（unittest，纯函数）：
  `python -m unittest discover -s tests -v`
- `npx -y apify-cli validate-schema`（不带路径，按 actor.json 引用校验；
  直接拿路径验 output 文件会误跑 input 校验器，是已知假阳性）
- 浏览器实路只能在平台跑（免费账号未开 Proxy external access，
  外部机器连不上 proxy.apify.com）。

## Console（已上 Console，验收通过；发布与定价本轮不管）

1. GitHub 私有库 `juntuoin/rightmove-property-monitor` 已建，代码从
   AWS 推；Console（heralded_variety，Actor `oziyc6hE8fHyFJFxA`）
   已从 Git 导入，自动构建已改 Manual builds。
2. 手动构建一次；跑的时候 Run options 选内存 4096 MB、超时 300 秒
   （验收试跑实测配置；`.actor/actor.json` 默认值仍是 2048 MB，
   见“技术选型”）。
3. 试跑输入用 `test-input.json`（London、2 卧、£300k–£600k、sortBy 6、
   maxItems 5），只跑一次最小规模。验收试跑 Run `UkufOtUfgHnOeB5tx`
   （构建 0.0.14）已通过：5 行、53 秒、$0.036。
4. 验收：数据集 5 行、id 首列无重复、价格逐条与原页面对照、
   `priceHistory` 全空、`originalPrice` 全 null（预期内，第十二轮已
   定）、上面 6 项未核实逐项确认。
