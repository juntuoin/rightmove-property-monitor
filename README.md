# Rightmove Property Monitor — New Listings & Price Drop Alerts

> **当前阶段：完整版开发完成（工作流 stages 0–6）。** 本地 + AWS 单测全过，
> schema 有效。尚未上 Console：无构建、无发布、无定价、无平台试跑。
> GitHub 库尚未建（用户以后建），代码只在本地
> `~/workspace/apify/rightmove-property-monitor/` 与 AWS
> `/home/muse/rightmove-property-monitor/`。

## 这是什么（阶段 0：需求）

给英国买房人 / 房产投资者盯目标区域房源的**挂牌价变化**，不是“能抓
Rightmove”：

- 输入一个区域（如 London）+ 筛选，返回当前在售房源：价格、房型、
  卧室/浴室、面积、tenure、链接；
- `fetchDetails` 开时（默认开），每条房源补详情页的价格变动历史
  （`priceHistory`）、首次挂牌价（`originalPrice`，降价时才有值）、
  完整描述、Land Registry 成交价（`soldPrice`，页面有才有）；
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
- 内存：跑的时候选 **2048 MB**（Camoufox 需要）；Run options 超时设
  **900 秒**。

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
- 详情诊断（Round 4，Round 5 补齐失败分支）：每次详情加载都会在日志里记一行 outcome
  （`detail <id>: detail_history_ok / detail_no_history_on_page /
  detail_history_parse_missed / detail_no_next_data /
  detail_load_failed`，附 `history_keys / history_lists / raw_entries /
  parsed`），跑完再记一行 `details: …` 汇总。London 复试 10 条
  priceHistory 全空的原因，下一轮试跑看这两行日志就能定性，不用再猜。
  Round 5 之前加载失败的那行只有 outcome、没有诊断字段（构建 0.0.5 的
  10 条全是 `detail_load_failed` + goto 报错原文），现在失败分支也记
  同样字段（`next_data=False`、空 history 字段、`parsed=0`）。**诊断只在
  运行日志里，不在数据集行里**（Round 6 代码核实：`diagnose_detail_page` /
  `_failed_detail_diagnosis` 的字典只传给 `log(_format_detail_log(...))`，
  `normalize_property` / `enrich_from_detail` 从不把诊断键写进输出行，
  所以数据集 18 字段里没有 `detailOutcome` / `failureClass` 这类字段；
  每轮汇总计数 `detailsAttempted / detailsLoaded / detailsFailed …`
  在运行返回的 summary 对象里，不在行里）。Round 6 失败行再多记浏览器
  存活探针（`browser_alive=…`, `page_closed=…`），下一轮日志能分清浏览
  器死了还是只有页面死了。Round 8 每行非真实详情再附证据后缀（HTTP
  状态、标题、html_len、saw_challenge）；Round 9 补上 0.0.8 复试暴露的
  漏接：证据后缀只接了挑战分支和 else 分支，10 条全走 loaded 分支
  （页面带价 + Rightmove 标题、但无 `__NEXT_DATA__`）的那行反而没有
  后缀——现在每条详情行都有后缀，另加 `next_data_substring`（字面
  `__NEXT_DATA__` 是否在 HTML 里出现过）以区分“标签在但解析不到”
  与“页面根本没有数据标签”；`_NEXT_DATA_RE` 改为属性顺序容忍
  （`type` 在 `id` 前的 script 标签也能解析）。每推一行记一条
  `pushed <id>`，日志里的 pushed 行数须等于行数（流式推送的直接证据；
  0.0.9 复试已确认：后缀每次都出现，`next_data_substring=false`、
  html 40–89 万字节——详情页是真实大页面、但确实没有
  `__NEXT_DATA__` 标签）。Round 10 无 `__NEXT_DATA__` 的详情再多记
  一行 `page-structure`（script 总数、JSON-LD 类型、最大内联脚本的
  长度与 JSON 种类及顶层键、已知标记有无），用来定位数据到底在哪个
  载体里；Round 11 把这行压到 300 字符以内（第十轮平台截断了超长行，
  `contains` 证据被截掉），并给详情页加响应嗅探（默认开，
  `sniffDetailResponses`）：详情加载期间的 JSON 响应只记一行
  `api-response <host+path> keys=[…]`，判断数据是否走后期 API 回来；
  解析本身仍只读 `__NEXT_DATA__`，不猜新载体。
  预算耗尽后补推的标 `(unenriched: stage budget exhausted)`）。
  详情解析另加递归回退：价格历史不在候选键路径下时，全文搜
  `__NEXT_DATA__` 里任何能归一化出带价条目的 history 列表。

| 输入 | 说明 |
|---|---|
| `location` | 区域名；经站内 typeahead 解析为 locationIdentifier，解析不到时报错并提示直接传 identifier |
| `locationIdentifier` | 覆盖项：直接给 `REGION^87490` 这类值时忽略 `location` |
| `propertyType` | 下拉：detached / semi-detached / terraced / flat / bungalow / land / park-home（URL 值未实页核实，见下） |
| `bedroomsMin`、`priceMin`、`priceMax` | 筛选；服务端 URL 参数 + 抓回后客户端再筛一次（客户端为准） |
| `sortBy` | 下拉：`""` 站内默认、`6` 最新、`10` 价升、`11` 价降（映射未实页核实，见下） |
| `maxItems` | 默认 50，去重+筛选之后数 |
| `maxPagesPerSearch` | 默认 0 = 不限（到 maxItems 或末页为止）；1 = 只第一页 |
| `fetchDetails` | 默认 true；关了则 description / priceHistory / soldPrice / tenure / sizeSqft 为空 |
| `sniffDetailResponses` | 默认 true；详情页 JSON 响应嗅探（诊断用，只记 URL + 顶层键，不存 body、不影响解析），关了少记几行日志 |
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
- `originalPrice` 只有降价时才有值（价格历史最早一条 > 现价）；无历史
  或无降价时为 null，不是现价。
- `priceHistory` = `[{date, price, label}]` 数组，无则 `[]`。
- `soldPrice` = 详情页 Land Registry 成交价（页面有才有），无则 null。
- `description` / `tenure` / `sizeSqft` 只有 `fetchDetails` 开且详情页
  有该数据时才有值。
- 翻页：`index` 参数，0 / 24 / 48 …；一页 < 24 条即末页；
  `resultCount` 若能读到也用于停页判断。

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
4. **详情页 `__NEXT_DATA__` 形状**：价格历史、soldPrice、tenure、面积的
   键路径全是候选路径（代码里列清了），从未在真实详情页上验证过。
   2026-11-28 London 复试：10 条 `priceHistory` 全空。Round 4 已加
   诊断（每条详情一行 outcome + 跑完一行 `details: …` 汇总，见上）与
   递归回退（history 列表嵌在意外位置也能找到），Round 5 补齐了失败
   分支的诊断字段（构建 0.0.5 的 10 条全是 `detail_load_failed` 且
   没有诊断字段，原因是 goto 时浏览器/上下文已关闭）。下一轮试跑先看这两
   行日志定性：`no_history` 占多数 = 页上真没历史；`parse_missed` 占
   多数 = 解析器是缺口；`failed` / `no_next_data` 占多数 = 加载是缺口。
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

## Console（留待协调员，stages 7+，本任务不做）

1. 用户建 GitHub 私有库后从 AWS 推本目录内容。
2. Console（heralded_variety）从 Git 导入，自动构建第一时间改 Manual
   builds，手动构建一次，内存 2048 MB，超时 900 秒。
3. 试跑输入用 `test-input.json`（London、2 卧、£300k–£600k、sortBy 6、
   maxItems 10、详情开），只跑一次最小规模。
4. 验收：数据集 10 行、id 首列无重复、价格逐条与原页面对照、
   `priceHistory` / `originalPrice` 空值率、上面 6 项未核实逐项确认。
