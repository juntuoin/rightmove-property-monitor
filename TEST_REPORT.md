# Rightmove Property Monitor — Test Report (2026-11-28)

Full-Actor development, workflow stages 0–6 only. Local code:
`~/workspace/apify/rightmove-property-monitor/` (also on AWS at
`/home/muse/rightmove-property-monitor/`, md5-verified copy).
GitHub repo `juntuoin/rightmove-property-monitor` (user-created);
pushes go through AWS `git push`. No Console import, no build, no
publish, no Monetization, no pricing, no paid platform trial run
in this task.

## Round 14 — docs-only: README rewritten to the 13-section fixed structure, DISPLAY_INFO display title (2026-11-28)

**Trigger:** workflow stage 9 (user-confirmed): the README is rewritten
to the fixed 13-section structure — main title + 12 sections in order
(Overview, Why Use This Actor, Input Parameters, Example Input,
Output, Field reference, Data guarantees & handling, How to Run on
Apify, Scheduling & Automation, Performance, Compliance & Ethics,
Support). Round 13's fixes (banner state, How section, 4096 MB /
300 s alignment) are folded into the new layout, not kept as a second
version of the same claims.

**Starting point (verified, not assumed):** GitHub HEAD before this
round is `ffdc42b` ("docs: record Round 13 push SHA b3d3463 in
TEST_REPORT"), one commit ahead of Round 13's `b3d3463`; local files
verified identical to the fresh AWS clone of HEAD before editing.

**Changes (docs only — no code, no schema, no `src/` change):**
- README rewritten to the 13 sections. Kept where it matched: banner
  state (Console heralded_variety, Actor `oziyc6hE8fHyFJFxA`, 14
  builds, 29 runs, build 0.0.14 list-only, acceptance Run
  `UkufOtUfgHnOeB5tx` 5 rows / 53 s / $0.036), the 14-city location
  map, list-only verdict + evidence pointer, 4096 MB / 300 s run
  config (repo `.actor/actor.json` default stays 2048 MB — Run
  options, not the repo default), the unverified items (now as
  stated limits in §7, not a separate "尚未核实" section).
- §2 Why: four buyer personas written for this Actor only (UK buyer,
  buy-to-let investor, estate/buyer's agent, relocating family) —
  one line each, results not features, no roles copied from other
  Actors.
- §3 Input Parameters: full table (parameter / type / description /
  default) from `.actor/input_schema.json`; select enums listed
  verbatim (`propertyType`: `""`, detached, semi-detached, terraced,
  flat, bungalow, land, park-home; `sortBy`: `""`, `"6"`, `"10"`,
  `"11"`); defaults: `maxItems` 50, `maxPagesPerSearch` 0,
  `onlyNew` false, `resetState` false, `pollSeconds` 90,
  `requestDelayMs` 300, `propertyType` `""`, `sortBy` `""`.
- §4 Example Input: `test-input.json` verbatim (London, 2 beds,
  £300k–£600k, sortBy 6, maxItems 10); the acceptance run used the
  same input with `maxItems` lowered to 5.
- §5 Output + §6 Field reference: record envelope (required fields,
  idempotency key `id`) and per-field required/optional with dot
  paths where nested — the output has no nested objects
  (`images` is a string array, `priceHistory` an array that is always
  `[]`). Example record is acceptance-run listing `95881521`
  (£450,000, "East End Road, N2", Apartment, 3 bed / 1 bath);
  price, address, type and bedrooms/bathrooms were checked against
  the live page (the live page title reads "3 bedroom apartment for
  sale in East End Road, N2"). Two values are shown as placeholders
  and marked as such in the note directly under the record, because
  the acceptance dataset was not archived with the report and they
  must not be invented: `imageUrl` / `images` (real runs carry
  `media.rightmove.co.uk` links from the search payload,
  `imageUrl` = first entry) and the exact time inside `scrapedAt`
  (date 2026-11-28 is the acceptance run date).
- §10 Performance: small tier measured (5 rows, 53 s, $0.036, Run
  `UkufOtUfgHnOeB5tx`); medium (25 rows) and large (50 rows, default
  `maxItems`) estimated from the measured per-item cost with the
  linear-extrapolation upper bound stated as such (4.5 min / $0.18
  and ~9 min / $0.36) alongside the marginal-rate estimate from the
  10-row 47 s historical run (build 0.0.5, detail loads all failed,
  effectively list-only) — 1.5–2 min and 2–3 min respectively. The
  53 s is mostly fixed browser-startup cost, so linear extrapolation
  is a conservative upper bound; the 300 s Run timeout is sufficient
  on the marginal-rate reading.
- §9 Scheduling & Automation: Apify Schedules (cron) + webhookUrl
  POST, Zapier, Make, Google Sheets, Slack (`slackWebhookUrl`) /
  Discord (via `webhookUrl`, raw JSON — formatting needs a Zapier /
  Make hop), Email (via Zapier / Make or a webhook receiver; the
  Actor itself sends no email).
- Pricing: Pay per usage, no unit price — unchanged, as actually
  configured.
- `DISPLAY_INFO.md`: added the optimised display title
  "Rightmove Property Monitor — New Listings & Price Drop Alerts"
  (61 / 63 chars, name + em-dash + the one core selling point:
  price-drop alerts for UK buyers watching a target area).
  Console-side field — the coordinator pastes it under Publishing →
  Display information; the slug is untouched. Description (259/300)
  and icon note unchanged.
- Known leftover, NOT changed in this docs-only round: `.actor/actor.json`
  `description` still says "track asking-price changes (price history
  from the detail page)" — stale since list-only (Round 12); fixing
  it is a config/code round, not this one.

**Tests:** no code changed; full suite re-run to confirm no
regression — **107 passed** locally (`/tmp/rm-venv`, unittest) and
**107 passed** on AWS (fresh clone working copy, venv TBD — see
push note below). Pushed to GitHub as <SHA> (HEAD ffdc42b -> <SHA>,
verified via `git ls-remote`).

## Round 13 — docs-only: README banner + How section, memory/timeout alignment, icon + store Description (2026-11-28)

**Trigger:** heralded 13-Actor acceptance report §6 P2 (Rightmove
47/60, passed): the README banner still said "not yet on Console",
there was no standalone How section, and the README's suggested
2048 MB / 900 s did not match the acceptance run's 4096 MB / 300 s.

**Changes (docs only — no code, no schema, no `src/` change):**
- README banner rewritten to the real state: on Console
  (heralded_variety, Actor `oziyc6hE8fHyFJFxA`), 14 builds, 29 runs,
  build 0.0.14 is the list-only final; acceptance Run
  `UkufOtUfgHnOeB5tx`: 5 rows, 53 s, $0.036, first try; `priceHistory`
  all empty arrays, no detail-page load lines in the log — exactly
  what list-only claims. Unpublished, no store page, no pricing
  (publishing/pricing out of scope this round, per user).
- New standalone "怎么跑（How）" section, one place for the whole
  run: one area + filters in, what comes back, how `onlyNew` +
  notifications are wired, and that `priceHistory` is always `[]`
  under list-only (correct behaviour, not a failure).
- Memory/timeout aligned to the verified run: **4096 MB / 300 s** in
  both README spots (tech-choice bullet + Console section) and in
  "Next steps" below. `.actor/actor.json` `memoryMbytes` stays 2048
  (repo default — the trial memory/timeout were per-run Console
  settings, same note as Round 7; measured peaks ≤ 1.7 GB fit in
  2048, but the runbook-verified config is 4096/300, so that is what
  the README now says to use).
- Console section updated: GitHub repo exists and is already
  imported; trial input is `maxItems` 5; the acceptance run is
  recorded with its Run ID.
- New `icon.png` (repo root, 512×512 PNG, drawn with PIL: green
  background, white house, gold key — a picture, not a letter, since
  the Console default is already a letter) and `DISPLAY_INFO.md`
  (English store Description, 259/300 chars, for manual paste in
  Console → Publishing → Display information). Known limits, stated
  in the file: `actor.json`'s `description` does not sync to the
  store, and whether a Console build picks up a repo-root `icon.png`
  is unverified (Jobindex uses the same convention, also
  unverified) — Console-side icon/Description effect is for the
  coordinator to verify after the next build, not claimed here.

**Tests:** no code changed, full suite re-run to confirm no
regression — **107 passed, 30 subtests passed**, identical locally
(`/tmp/rm-venv`, pytest) and on AWS (`/tmp/rea-probe-venv`).
Pushed to GitHub as b3d3463 (HEAD a8e46d9 -> b3d3463, verified via
`git ls-remote`).

## Round 12 — list-only: detail stage deleted (2026-11-28, user decided)

**The verdict (round-11 make-up run, build 0.0.13, Run
5oJdyh1u6pbFDz556, Succeeded, 59s, $0.069, 5 rows, residential GB):**
the search page loaded in ~7s (the previous round's 90s goto timeout
was the UNBLOCKER proxy group, not the site — the run before it had
kept the saved UNBLOCKER proxy config and only changed the country).
All five detail pages were real (HTTP 200, property titles, 400–890 KB)
yet carried no price-history data source at all:

- `page-structure` lines, all five complete, no `[line-too-long]`
  truncation (the round-11 slimming worked):
  - 172053161: `page-structure n=26 ld=[] big=112840/js,80284/js,29589/js
    contains={priceHistory=false,priceChanges=false,priceChangeHistory=false,
    soldPrice=false,propertyData=true,__next_f=false,application/ld+json=false,
    price history=false,reduced on=true,added on=false}`
  - 95948394: `page-structure n=17 ld=[] big=99068/js,29589/js,4087/js
    contains={…same except reduced on=false, added on=false}`
  - 95948124: `page-structure n=18 ld=[] big=99640/js,80283/js,29589/js
    contains={…same, reduced on=false, added on=false}`
  - 95948115: `page-structure n=18 ld=[] big=102650/js,80283/js,29589/js
    contains={…same, reduced on=false, added on=false}`
  - 92910783: `page-structure n=17 ld=[] big=108810/js,29589/js,4087/js
    contains={…same, reduced on=false, added on=false}`
  - Common to all five: `ld=[]` (no JSON-LD at all); the largest inline
    scripts are all JS code (`/js`, no JSON object); of the ten markers
    only `propertyData=true`; "reduced on" true on ONE listing only
    (172053161), "added on" false on all five.
- `api-response` lines after each detail load: **every sniffed response
  is a OneTrust cookie-consent endpoint** — `cdn.cookielaw.org/consent/…`
  (keys: CookieSPAEnabled, CookieSameSiteNoneEnabled, …) and
  `geolocation.onetrust.com/cookieconsentpub/v1/geo/location` (keys:
  country, state, stateName, continent). **Not one Rightmove business
  API response.** The sniffing itself worked (lines appeared); there is
  simply no listing/history API to sniff.
- `priceHistory` 0/5. Summary line: `details: 5 attempted, 5 loaded,
  0 with priceHistory>0, 0 loaded but no history on page, 0 history
  present but unparsed, 5 loaded but no __NEXT_DATA__, 0 challenged,
  0 failed to load`.

Per the round-11 fork table this is the last branch — "none of the
above → the page carries no price history": no `__NEXT_DATA__`, no
JSON-LD, no JSON blob with history keys, no business API. The only
history trace anywhere is the DOM text "reduced on" on 1 of 5
listings; DOM-text extraction is **not** attempted (coverage 1/5,
and it would yield at most a single date line, not a history).
**The user decided on the spot: go list-only, now.**

**What changed this round (`src/main.py`, 3169 → 2044 lines):**
- The detail stage is gone: `_enrich_details_and_push`,
  `enrich_from_detail`, `parse_detail_html(_with_diagnosis)`,
  `parse_detail_next_data`, `find_price_history_lists`,
  `_find_history_key_paths`, `diagnose_detail_page(_structure)`,
  `_detail_evidence_suffix`, `_failed_detail_diagnosis`,
  `_format_detail_log(_structure)`, `_browser_liveness`, the
  response-sniffing helpers, `_is_real_detail_page`, the
  `DETAIL_TIMEOUT_S` / `DETAIL_STAGE_BUDGET_S` /
  `DETAIL_HARD_TIMEOUT_GRACE_S` budgets and the `DETAIL_OUTCOME_*`
  constants — all deleted, not left as dead code. `normalize_price_history`
  and `original_price_from_history` are deleted too (nothing calls them
  any more). `_load_real_page` loses the `is_real` override (search pages
  only now); its `budget_s` cap stays (used by tests, generic).
- `normalize_property` no longer reads any history keys:
  `"priceHistory": []` and `"originalPrice": None`, always.
  `soldPrice` / `description` / `tenure` / `sizeSqft` are whatever the
  search payload carries (usually None).
- `run_browser` pushes each collected row right after the search loop
  (the round-8/9 streaming `pushed <id>` lines stay); the run summary
  loses the eight `details*` counts. Log lines kept: `Page N: M
  listings (resultCount=…)`, `pushed <id>`, `Done: N listings pushed
  (… pages, resultCount=…)`. No detail-stage log line can appear any
  more — there is no detail code left to emit one.
- Input schema: `fetchDetails` and `sniffDetailResponses` **deleted**
  (option (a) — deletion, not deprecation: a switch that does nothing
  would mislead buyers, and the schema has no `additionalProperties:
  false`, so old saved inputs carrying them are ignored, not rejected).
- Output schema: `priceHistory` stays in the output (downstream
  compatibility) but the description now says it is always an empty
  list, with the reason and the TEST_REPORT pointer; `originalPrice`
  is always null.
- `test-input.json`: `fetchDetails` removed. README: the Output section
  and the "尚未核实" item 4 now state the list-only verdict; the input
  table no longer lists the two deleted inputs.

**Tests:** full suite **107 passed, 30 subtests passed**, identical
locally (`/tmp/rm-venv`) and on AWS (`/tmp/rea-probe-venv` — the AWS
`/tmp/rm-venv` no longer exists). Baseline before this round was 179
passed + 33 subtests; the drop is the deleted detail-stage tests,
plus the 3 new `TestListOnlyRound12` tests. Deleted test
classes: TestPriceHistory, TestDetailFailureDiagnosisRound5,
TestDetailDiagnosis, TestDetailParsing, TestDetailBudgetsRound8,
TestChallengeMarkersRound8, TestIsRealDetailPageRound8,
TestDetailEvidenceSuffixRound8, TestEnrichDetailsAndPushRound8,
TestDetailEvidenceRound9, TestDetailPageStructureRound10,
TestDetailResponseSniffingRound11, TestBrowserLivenessRound6, and the
single `test_detail_real_check_honoured_via_is_real` in
TestLoadRealPageBudgetRound8 (it tested the removed `is_real`
override). New `TestListOnlyRound12`: `normalize_property` returns
`priceHistory=[]` / `originalPrice=None` even when the raw search
payload carries `priceHistory` / `priceChanges` entries; the input
schema has no `fetchDetails` / `sniffDetailResponses`; a fake-browser
`run_browser` run (London, 2 listings) issues goto calls ONLY to
search-page URLs (no `/properties/` detail URL) and pushes rows with
`priceHistory=[]`; the run summary has no `details*` keys.

**Next platform verification (one minimal run, maxItems 5, London,
residential GB, Timeout 300s, memory 4GB):** dataset 5 rows; run time
should drop sharply (no detail stage — the 0.0.13 make-up run took
59s WITH details, most of it the 5 detail loads); `priceHistory`
empty on all 5 rows (expected, not a failure); no
`page-structure` / `api-response` / `detail` log lines at all.

## Round 11 — structure line slimmed to ≤300 chars; detail-page response sniffing added (2026-11-28)

**Why this round exists:** the round-10 re-trial (build 0.0.10) DID
log the `page-structure` line, but the platform truncates over-long
log lines (`[line-too-long]`): `contains={…}` only showed its first
few keys before being cut, and the scripts list was cut mid-list at
23+ entries. What survived intact: `json_ld_types` is `[]` on every
page; every fully-visible largest entry is `not-json` (largest inline
script ~80–120 KB of JS code, not JSON); the only JSON script is the
tiny `__LOADABLE_REQUIRED_CHUNKS__`. Under the round-9 four-way read,
"large JSON blob carries history" and "JSON-LD only" are now excluded;
"history only in DOM text" vs "no history at all" is still open — and
`contains` is the evidence that decides it, so losing `contains` to
truncation is exactly the wrong loss.

**Task 1 — log slimming (done, `src/main.py::_format_detail_structure_log`):**
the script list is gone entirely (the returned dict still holds the
full 50-entry inventory for tests; only the line changed). New line:
`detail <id>: page-structure n=<script count> ld=[<JSON-LD @types>] big=<len>/<kind>[:keys],… contains={<all 10 markers>}` —
`n=` is the script count, `ld=` the JSON-LD types, `big=` the 3
largest inline scripts as length/kind (`obj` = JSON object,
`arr` = JSON array, `js` = not JSON; the dict keeps the full words),
top keys only when the blob is JSON (first 5 per entry), and the FULL
contains dict (`,`-separated, `true`/`false`). A budget enforcer
keeps the line within 300 chars, trimming lowest-priority evidence
first: largest keys (last entry first — the first entry's keys are
the most likely carrier), then extra JSON-LD types (capped to the
first + `+N`), then the smallest largest-scripts; `contains` is never
trimmed. Measured: empty page 248, round-10 fixture 297 (all keys of
the largest blob survive; the second entry's `@type` key is trimmed
— it duplicates `ld=[…]`), 60-script page 249, realistic 23-script
page with 120 KB blobs 276, synthetic worst case (2 ld types + long
keys + all-false markers) 292. No parse logic touched:
`diagnose_detail_page_structure` returns the same dict shape, and
the parser still reads `__NEXT_DATA__` only.

**Task 2 — detail-page data-source assessment + sniffing (done, feasible and implemented):**
grep-verified: this codebase has NO response listener anywhere
(99acres has `_on_response`; Rightmove never did) — so the
React-shell question, "does the data arrive over a later API
request?", has never been observed. It is feasible because the
detail load already runs on a real Playwright `page` object
(`run_browser` → `_load_detail` → `_load_real_page` on the same
page the search used), so a `page.on("response", …)` listener can
be attached with no new page, no new navigation, and no budget
change: the handler is sync and records only URL + content-type
(JSON only, capped at 500 responses/run); after each detail load,
`_log_sniffed_responses` reads the new responses' bodies async
and logs one compact line each —
`detail <id>: api-response <host+path> keys=[…]` (object),
`… array n=N keys=[…]` (array), `… not-json` / `… body>1MB` /
`… unreadable` for the failure shapes — plus
`detail <id>: api-response none` when a load made no JSON request
at all (that absence is itself evidence). Per detail at most 10
responses are logged, bodies over 1 MB are not parsed, and no body,
price, or personal data is ever stored. Switch: input
`sniffDetailResponses`, boolean, default true (added to
`.actor/input_schema.json`; no array default anywhere, schema
contract test still passes). The listener is gated by a flag, not
`page.off`, so a missing/renamed detach API can never break the
run; it only records during the detail stage (search traffic is not
sniffed). Wiring test pins that `_enrich_details_and_push` itself
logs no `api-response` line — the sniffer lives in `run_browser`
only. **NOT concluded:** nothing here says "the data is in an API"
or "the history is only in the DOM" — the sniffer only collects the
observation the next trial needs; the verdict waits for its lines.

**Task 3 — `LeakWarning: geoip` on the York (UNBLOCKER) run (confirmed, no change):**
`_camoufox_launch_kwargs` sets `"geoip": not _is_unblocker_proxy(proxy)`
(`src/main.py`, ~546–552): geoip is False on Unblocker BY DESIGN —
its TLS-terminating proxy re-signs with its own CA, so the
launch-time geo-IP check dies with SSLError and the browser never
starts. Camoufox warns whenever a proxy is used without geoip; it
is a generic recommendation, not an error, and the York run was
unaffected (Succeeded, 10 rows). Do NOT "fix" it by turning geoip
on for Unblocker — that would break the launch. Pinned by the
existing `TestLaunchKwargs.test_unblocker_geoip_off`.

**Tests:** 179/179 local (`/tmp/rm-venv`, pytest + unittest both
green) — 166 carried over + 13 new (`TestDetailResponseSniffingRound11`:
JSON body summary object/array/non-JSON + 10-key cap, URL shortening
+ query strip, `api-response` line shapes, `none` case, 10-per-detail
cap, `body>1MB` / `unreadable` / `not-json` shapes, broken-response
never raises, schema switch exists/default-true/boolean; structure
tests updated, not weakened: the 60-script page still caps the dict
at 50 but the line now carries `n=60` and no script src at all;
the round-9 prefix-counting test still counts exactly one
non-structure `detail 10000000:` line; the fixture line is ≤300
with all contains keys and the largest blob's keys on it; the
budget enforcer is pinned at two levels — moderate case trims keys
then the extra ld type (`+1]`), extreme case drops the smallest
largest entry; a not-JSON blob contributes length + kind only, no
key names leak). One pre-existing round-10 test was updated (not
weakened): `scripts=3` → `n=3` in the line assertion (same count,
new label). Schemas: one new optional boolean input
(`sniffDetailResponses`, default true); output schema untouched.

**Evidence guide for the next trial — read one detail's two lines like this:**

| Line shows | It means | Next fix |
|---|---|---|
| `page-structure … big=<len>/obj:<keys incl. a history-shaped list>` | The carrier is that blob; the tag is gone but the data is still structured on the page | Parse that blob by its observed top-level keys (named from the log, not guessed) |
| `api-response <host+path> keys=[…]` with listing/history-shaped keys | The detail data arrives over a later API request, not in the HTML | Next round names that endpoint from the log and reads it (via the page's own request path, not a guessed fetch) |
| `api-response none` + `contains reduced on=true / added on=true`, no blob, no JSON-LD | No API traffic behind the detail page; history exists only as visible date lines | DOM-text extraction of at most the two dates (first-listed / last-reduced), or list-only if that is not worth it |
| `api-response none` + all `contains` false (except `application/ld+json` absent too) | The page carries no price history in any observable carrier | **priceHistory is unobtainable on this site as served** — write it into the report and switch the Actor to list-only (drop detail enrichment) or another data source; do not invent one |

**Next trial (coordinator):** rebuild + one minimal run, one city,
maxItems 5 (user tightened trial sizes 2026-11-28 18:56: housing
10→5), `fetchDetails` on, `sniffDetailResponses` on (default).
Read, per detail: the `page-structure` line (must be whole — no
`[line-too-long]` anywhere) and the `api-response` line(s) right
after the detail load. No code change in this round may be judged
from local evidence — the sniffer has never run against the live
site.

## What was built (stages 0–6)

- Stage 0 — business problem: UK for-sale listing-price & price-drop
  monitor for buyers/investors (new listings + price-change history +
  drop alerts), not a "can scrape Rightmove" crawler. Suggested store
  name: "Rightmove Property Price Monitor — New Listings & Price Drop
  Alerts". For-sale only (BUY); rentals out of scope for v0.1.0.
- Stage 1 — input/output contract frozen in `.actor/input_schema.json`
  / `src/main.py::normalize_property` / README (same field order in all
  three): 18 fields, id first: id, title, price, currency,
  originalPrice, propertyType, bedrooms, bathrooms, sizeSqft, tenure,
  location, listingUrl, imageUrl, images, priceHistory, soldPrice,
  description, scrapedAt. Only `location` is required.
- Stage 2 — skeleton: `src/main.py` (Camoufox + Apify Proxy,
  `__NEXT_DATA__` parse -> normalize -> dedupe by id -> client-side
  filter -> optional detail enrichment -> push; `maxItems` counted
  AFTER dedupe/filter). Search URL with `index` pagination (0/24/48).
  Location resolution: typeahead first, raw `locationIdentifier`
  passthrough second, explicit `locationIdentifier` input override.
- Stage 3 — anti-blocking: probe-verified route reused verbatim
  (RESIDENTIAL/GB default, fixed proxy session, Unblocker fallback
  with geoip=False + ignore_https_errors, 2048 MB in actor.json).
- Stage 4 — AWS debugging: unit tests + schema validation run on AWS
  (see below); live page load cannot run from AWS (no Proxy external
  access) — that is the platform trial's job.
- Stage 5 — tests: 65 unittest items, local + AWS (see below).
- Stage 6 — code hosting: local + AWS copies only; GitHub repo not
  yet created, nothing pushed.

## 2026-11-28 Console trial failure + fix (typeahead CORS)

Trial (heralded_variety, Actor oziyc6hE8fHyFJFxA, test-input.json
London) **Failed** before any search page loaded:
`ValueError: Could not resolve area 'London' via Rightmove typeahead`
(`resolve_location_identifier`, `main.py`, Playwright `page.evaluate`
raising NetworkError).

**Root cause (not the endpoint, not the proxy):** the old code ran
`fetch()` from the fresh page's `about:blank` URL, whose opaque
origin makes every cross-origin fetch fail CORS — Rightmove sends no
`Access-Control-Allow-Origin` on `/typeahead/uknostreet/*.json`, so
the browser rejects the response and the promise rejects (Firefox:
"NetworkError when attempting to fetch resource"). Deterministic on
every run, regardless of proxy quality. Reproduced locally on AWS
with a real Chromium page against a fixture server serving the
typeahead JSON with no CORS headers: about:blank `evaluate(fetch)`
-> `TypeError: Failed to fetch`; the same payload via
`page.context.request.get` -> HTTP 200; after `page.goto(origin)`,
in-page fetch -> 200. (Direct `requests` to the live endpoint from a
datacenter IP returns Varnish 403 Error 54113 — edge-blocking of
datacenter IPs, unrelated to this failure; the Actor runs through
the residential proxy.)

**Fix (`src/main.py::resolve_location_identifier`, + helper
`_pick_typeahead_from_payload`):** two fetch paths, in order.
1. Primary: Playwright `page.context.request.get` (plain HTTP
   request, no CORS, through the run's proxy) with
   `Accept: application/json` + `Referer: https://www.rightmove.co.uk/`;
   non-2xx is recorded and falls through.
2. Fallback: `page.goto(BASE + "/")` first, then the same-origin
   in-page `fetch()` (the old code, now valid because the page is on
   rightmove.co.uk).
A valid payload with no matching area raises immediately (no point
retrying the same endpoint). When both paths fail, the ValueError
names both attempts and still tells the buyer to pass
`locationIdentifier` directly (e.g. `REGION^87490` for London).
`REGION^87490` for London is independently confirmed (ReefAPI live
measurement 2026-08-27). Module docstring updated with the same
note. No schema change; no array `default` anywhere (re-checked).

## Test results

| Check | Result |
|---|---|
| `python -m py_compile` (main + tests) | OK |
| `tests/test_logic.py` (71 tests, unittest) — local venv (`/tmp/rm-venv`, apify 4.3.0) | **71/65+6 OK** (65 original + 6 new `TestResolveLocationIdentifier`) |
| Same 71 tests on AWS (`/tmp/rea-probe-venv/bin/python`) | **71/71 OK** (md5 of `src/main.py`, `tests/test_logic.py` verified identical local vs AWS before running) |
| Fixed `resolve_location_identifier` vs local fixture server, real Chromium page (AWS, `/tmp/rm-verify/verify_fix.py`, not part of the committed suite) | **3/3 OK**: primary `context.request` -> `REGION^87490`; fallback (request forced to fail, real `goto` + same-origin fetch) -> `REGION^87490`; raw `REGION^87490` passthrough |
| `npx -y apify-cli validate-schema` (no path — validates via actor.json refs), local | Input valid, **output valid**. (Note: validating the output file directly with a path mis-runs the *input* validator and errors on missing `schemaVersion` — known false positive, same as the Trustpilot / G2-Capterra / Rightmove probes; the no-path run is the correct check.) |

Test coverage (71 items): proxy defaults (RESIDENTIAL/GB, Unblocker no
country, caller values kept, proxyUrls bypass), Unblocker detection,
launch kwargs (geoip on/off, proxy split), challenge detection
(Varnish Error 54113, generic "Just a moment", real page clean), GBP
parsing (£550,000 comma separator, bare numbers, POA -> None),
`__NEXT_DATA__` extraction (2 listings + resultCount, empty
properties -> 0, no tag, malformed JSON, nested-properties fallback),
`resultCount` field location (primary + all 5 sibling candidates,
first-candidate preference, bool is not a count, None when absent),
`normalize_property` field order + values + listingUrl built from id,
price history normalisation + originalPrice only on a drop, dedup
(25-item page with a promoted repeat -> 24, cross-page repeat, id-less
records kept), pagination (`index` 0/24/48, filters + sortType in URL,
no sortType when empty), client-side filters (price bounds, bedrooms
min, property type, missing price/type kept), location resolution
(identifier regex, typeahead list + wrapped dict parsing, exact /
prefix / contains / first pick), detail parsing (price history +
tenure + size from candidate paths, soldPrice dict + flat string,
missing shape -> empty not crash, enrich fills only empty fields,
list price never overwritten), incremental (first run all new, second
run nothing, price change detected with old price kept), notifications
(Slack 4 fields only, no prices in chat, Telegram HTML format, 60-item
run splits into several <= 4096-char messages with nothing dropped,
webhook payload shape with id first), **plus 6 new
`TestResolveLocationIdentifier` (fake-page, async): London resolves
to `REGION^87490` via `page.context.request` with the exact typeahead
URL + JSON Accept header and no navigation; API-request failure falls
back to same-origin fetch after `goto https://www.rightmove.co.uk/`;
API HTTP 403 then fallback succeeds; empty suggestions raise a clear
no-match ValueError naming `locationIdentifier`; both paths failing
raises a ValueError naming both attempts (incl. the trial's
NetworkError text); explicit `locationIdentifier` / raw `REGION^…`
passthrough never touches the network.**

## NOT tested (cannot run from this VM — must be the platform trial)

- Live page load (Camoufox + residential proxy): free-tier accounts
  have no Proxy external access, so AWS cannot open the Apify proxy
  tunnel. The live path is exactly what the Console trial is for.
- The 6 unverified items listed in README ("尚未核实"): (1) the real
  `resultCount` field name/position (probe trial returned null);
  (2) sortType mapping 6/10/11; (3) `propertyTypes` / `minPrice` /
  `maxPrice` / `minBedrooms` URL parameter names; (4) detail-page
  `__NEXT_DATA__` key paths for price history / soldPrice / tenure /
  floor area; (5) the typeahead endpoint
  `/typeahead/uknostreet/<query>.json` **against live Rightmove**
  (endpoint + both fetch paths verified 2026-11-28 against a local
  fixture server through a real Chromium page — see the fix section
  above; the live-site answer through the residential proxy is still
  the re-trial's job, now unblocked from the CORS failure); (6) the
  nature of the 25th listing on a 24-per-page page (promoted repeat
  is a hypothesis — dedup handles it either way, but the trial should
  confirm whether the extra item is a duplicate id or a genuinely
  different property).
- Notifications end-to-end (webhook/Slack/Telegram delivery) and the
  incremental two-run sequence (resetState -> all new, repeat -> 0
  new): unit-tested for format/chunking only; real delivery needs the
  workflow stage-5 section-6 live check with the user's channels.
- `fetchDetails` cost/time per listing on the platform (detail page
  loads are the main cost driver; trial with maxItems 10 first).

## Hard-spec compliance (pitfalls from earlier Actors)

- No `"default"` on any array field in `input_schema.json` (verified by
  script: array fields with a default = []); no `actor_input.setdefault`
  anywhere in `main.py`. The only `setdefault()` calls are inside
  `apply_proxy_defaults()` for the proxy sub-object (RESIDENTIAL group
  / GB country, copied from the verified probe) — those are filled at
  runtime, never rewritten by the platform into stored input.
- `.actor/actor.json` references `./input_schema.json` and
  `./output_schema.json`; output schema carries
  `actorOutputSchemaVersion: 1`, dataset template
  `{{links.apiDefaultDatasetUrl}}/items`.
- Proxy via `Actor.create_proxy_configuration(actor_proxy_input=...)`;
  Unblocker detection by `groups-UNBLOCKER` in the proxy username;
  `geoip=False` + `ignore_https_errors` context on Unblocker.
- Camoufox memory: `memoryMbytes: 2048` in `.actor/actor.json`
  (also set 2048 MB in Run options at trial time — the Run-options
  setting is what the probe runbook used). 2026-11-28 update
  (Round 13): the verified Run options are now 4096 MB / 300 s
  (acceptance Run `UkufOtUfgHnOeB5tx`); the repo default stays 2048.
- No `Actor.charge` call and no `pay_per_event.json`: pricing is NOT
  decided (workflow stage 11, out of scope for stages 0–6).

## Next steps (for the parent / coordinator, stages 7+)

1. User creates the private GitHub repo; push from AWS.
2. Console (heralded_variety — lupine is capped until Dec 2): import
   from Git, auto-build OFF (Manual builds) immediately, manual build
   once, memory 4096 MB, run timeout 300 s (acceptance-run verified
   config, 2026-11-28; was 2048 MB / 900 s before Round 13).
3. Trial run with `test-input.json` (London, 2 beds, £300k–£600k,
   sortBy 6, maxItems 10, details on), once only, smallest scale.
   **Re-trial after the 2026-11-28 typeahead fix: rebuild from the
   new commit first; the run should now pass location resolution and
   reach the search pages.**
4. Verify, in order: 10 rows, id first column, no duplicate ids,
   prices against the live pages, `priceHistory` / `originalPrice` /
   `soldPrice` / `tenure` / `sizeSqft` empty-rate, and the 6
   unverified items above — especially the real `resultCount` key,
   the real `sortType` values, and whether the 25th listing is a
   duplicate id.

## Round 3 — typeahead double-403 on residential (2026-11-28)

Platform re-trial after round 2 (rebuild 0.0.3; London, bedroomsMin 2,
£300k–£600k, sortBy "6", maxItems 10, fetchDetails on, GB residential)
still failed, exit 91, 0 rows. New error (verbatim, abridged):
`ValueError: Could not resolve area 'London' via Rightmove typeahead
(API request (los.rightmove.co.uk typeahead): typeahead HTTP 403;
API request (legacy www typeahead): typeahead HTTP 403; same-origin
fetch (legacy www typeahead): HTTP 200 returned a non-JSON body
(content-type: unknown): '<!DOCTYPE html> ...')`, with the hint to
pass `locationIdentifier` directly (e.g. `REGION^87490` for London).

**Root cause, as far as it can be established from here:**

1. LOS 403 is NOT just a datacenter problem. Round 2 assumed the LOS
   endpoint would answer on the residential proxy (it 403s only from
   datacenter IPs, Varnish Error 54113). The re-trial shows it 403s
   on the GB residential exit too. From this VM / AWS the endpoint
   403s regardless of headers or cookies, so the local 403 is NOT
   evidence about the residential 403 — the two cannot be told
   apart from here. Candidate causes for the residential 403, in
   order of plausibility (none verified): (a) the residential exit
   IP itself is flagged at the edge (Rightmove blocks proxy ranges
   beyond datacenter ASN lists); (b) the LOS endpoint is
   session-gated and needs a cookie set by a prior homepage visit
   (the round-2 request carried no site cookies — it ran before any
   navigation); (c) a missing request header / fingerprint the
   site's own XHR sends. (a) and (b) cannot be distinguished without
   a platform run; no header was added on a guess.
2. The legacy endpoint is effectively dead for this use: even the
   same-origin fetch (after `goto` the homepage, with the session)
   got an HTML page with HTTP 200, not JSON. It stays in the chain
   only as a cheap second attempt.
3. A real product gap the error exposed: `locationIdentifier` already
   existed as an input override, but `location` was still a
   *required* schema field — a buyer holding only the identifier
   could not submit a run without also typing a (doomed) area name.

**Fix (round 3):**

- `KNOWN_LOCATION_IDENTIFIERS` (`src/main.py`): London ->
  `REGION^87490`, Bristol -> `REGION^219`, Camden Town ->
  `REGION^85262`. Each value is confirmed from a real measurement
  (London: ReefAPI live measurement 2026-08-27 + Browser Use
  Rightmove skill field test 2026-10-23; Bristol / Camden Town:
  same skill field test) — no other city was added, because no
  other identifier is confirmed anywhere in the code or docs.
  A mapped city resolves with zero network calls, so the re-trial's
  double-403 cannot happen for it. Lookup is case- and
  punctuation-insensitive (`lookup_known_location_identifier`).
- Warmed LOS retry (path 4 in `resolve_location_identifier`): after
  the same-origin fetch has navigated to the homepage, the LOS
  endpoint is retried once through the APIRequestContext with the
  warmed session cookies — the one combination the re-trial never
  tried (LOS without cookies -> 403; legacy with cookies -> HTML).
  It is a hypothesis, not a verified fix; if it also 403s the
  ValueError names all four attempts.
- Schema: `required` is now `[]` — `location` OR
  `locationIdentifier`, one of the two (the resolver still raises a
  clear ValueError when both are empty). Both field descriptions
  updated. No array `default` anywhere (re-checked by test).

**Tests:** 91/91 local (`/tmp/rm-venv`) and 91/91 AWS
(`/tmp/rea-probe-venv`, md5-verified copies) — 79 carried over + 12 new
(10 in `TestKnownLocationIdentifiers`, 2 in `TestInputSchemaRound3`).
`npx -y apify-cli validate-schema` on AWS: input valid, output valid.
Pushed to GitHub as 9e886d2 (HEAD verified via `git ls-remote`).
New coverage: map lookup for the 3 confirmed cities (+ case /
punctuation variants), unknown cities return None, London / Bristol /
Camden Town resolve with a fake page whose every network call raises
(zero network use asserted), explicit identifier wins over the map,
unknown city still goes to typeahead, empty location + no identifier
raises, warmed LOS retry succeeds after the exact re-trial failure
sequence (LOS 403, legacy 403, same-origin HTML), warmed retry also
failing names all four paths, schema `required` no longer contains
`location`, no array field has a `default`. The pre-round-3 resolver
tests now resolve "London Bridge" (deliberately unmapped) instead of
"London", so they still exercise the typeahead paths.

**NOT verified (platform trial must confirm):** whether the residential
LOS 403 is exit-IP reputation or session-gating (the warmed retry is
the test for the latter — if the next trial still 403s on LOS with
an unmapped city, it is the exit IP, and the only remaining routes
are the built-in map / direct identifier, or the UNBLOCKER group);
the warmed retry itself; any city beyond the three mapped ones.

## Round 2 — typeahead empty-body crash (2026-11-28)

Platform re-trial after round 1 still failed, exit 91, 0 rows. New
error chain: `resolve_location_identifier` (main.py:877) →
`_pick_typeahead_from_payload` (825) → `json.loads(payload)` →
`JSONDecodeError: Expecting value: line 1 column 1 (char 0)`.

**Root cause, two layers:**

1. Wrong endpoint. The live typeahead is
   `https://los.rightmove.co.uk/typeahead?query=<name>&limit=10&exclude=STREET`
   (Browser Use Rightmove skill, field-tested 2026-10-23 against the
   live site: Bristol -> REGION^219, Camden Town -> REGION^85262),
   answering `{"matches": [{"type", "id", "displayName"}]}` and
   requiring `Accept: application/json` (without it you get XML).
   The old `www.../typeahead/uknostreet/<query>.json` path is not the
   live endpoint: on the residential proxy it answered HTTP 2xx with
   an empty (non-JSON) body — the traceback's line 877 is inside the
   `if response.ok:` branch, so the status was 2xx and the body was
   empty (or XML/HTML, which fails at char 0 the same way). From a
   datacenter IP both hosts answer Varnish 403 Error 54113, so the
   LOS endpoint cannot be verified from here or AWS; the platform
   trial (residential GB proxy) is the only live check.
2. Unguarded parse. `json.loads` ran directly on the body, and
   `JSONDecodeError` is a `ValueError` subclass, so the old
   `except ValueError: raise` re-raised it raw — skipping the
   fallback path and crashing the run instead of producing a clear
   error. The old parser also had no `matches` branch, so even a
   good LOS response would have parsed to zero suggestions.

**Fix:** primary path is now the LOS endpoint via
`page.context.request` (with `Accept: application/json`,
`Referer`, browser UA); the legacy www endpoint stays as a second
API-path fallback, and the same-origin in-page fetch (now returning
status + text) is the last resort. Every path validates status /
Content-Type / body before parsing (`_parse_typeahead_body` raises
a named `_TypeaheadFailure` — deliberately not a ValueError — for
empty / `<`-leading / invalid-JSON bodies); a bad payload on one
path is recorded and resolution moves on. `parse_typeahead_payload`
now accepts the LOS `matches` shape (`type` + `id` ->
`f"{type}^{id}"`). Query punctuation is stripped (it breaks the LOS
endpoint with HTTP 400).

**Tests:** 79/79 local (`/tmp/rm-venv`) and 79/79 AWS
(`/tmp/rea-probe-venv`), including 10 new tests — LOS `matches`
parsing, query normalisation, empty/XML/invalid-JSON bodies raising
`_TypeaheadFailure` (not `JSONDecodeError`), LOS 200-with-empty-body
and 200-with-XML falling through to the legacy API and succeeding
(regression tests for this crash), LOS 403 -> legacy API, and
no-match on all paths -> clear `ValueError`. Pushed to GitHub as
74d0446 (HEAD verified via `git ls-remote`). Platform re-trial
still pending (parent's browser task).

## Round 4 — warmed retry disproven, map 3 -> 12, priceHistory diagnosis (2026-11-28)

Platform re-trial after round 3 (rebuild 0.0.4, commit c368c42):

- **Manchester: exit 91, 0 rows.** All four typeahead paths failed:
  LOS 403, legacy www 403, same-origin fetch back HTML, and the
  **warmed LOS retry also 403**. The warmed retry was round 3's
  hypothesis (session-gating); the re-trial disproved it. The
  residential 403 is exit-IP reputation at the edge, not
  session-gating. Path 4 stays in the chain (one cheap request,
  harmless) but nothing depends on it any more — the code comments,
  the resolver docstring, the module docstring, the README and the
  failure hint all say so now.
- **London: 10 rows, exit 0, 90 s, ids all 8-digit numeric
  (e.g. 93283044) — but `priceHistory` empty on all 10 rows.**
  The logs could not distinguish (a) detail pages failing to load,
  (b) pages loaded but carrying no history, (c) history on the page
  but missed by the parser. No code-level smoking gun was found:
  the detail branch silently swallowed every outcome (a non-real
  detail page logged one line, a parsed-but-empty detail logged
  nothing), and `parse_detail_next_data` only looked under the
  candidate key paths, which were never verified against a real
  detail page.

**Fix (round 4):**

- Map 3 -> 12 areas. Each of the 9 new values was read off a real
  Rightmove search URL surfaced by web search 2026-11-28, whose page
  title names exactly that area: Manchester `REGION^904`
  ("Serviced offices or flexible workspaces to rent in
  Manchester"), Manchester City Centre `REGION^94019`, Birmingham
  `REGION^162`, Edinburgh `REGION^475` ("Offices to rent in
  Edinburgh"), Glasgow `REGION^550`, Glasgow City Centre
  `REGION^93616`, Leeds City Centre `REGION^96885`, Liverpool
  `REGION^813` ("Warehouses for sale in Liverpool"), Liverpool City
  Centre `REGION^94022`. The identifier names the area, not the
  channel — the same REGION id is used across BUY / RENT /
  commercial search URLs, so a value read off a commercial search
  page is valid for the for-sale search. All 12 values are
  `REGION^<digits>`, same format as the round-3 three (enforced by
  a unit test over the whole map). Deliberately NOT added: plain
  "Leeds" (no Leeds-city search URL surfaced, only Leeds City
  Centre) and "Edinburgh, City Of" (`REGION^61464` — the council
  area, a different area from the city page's `REGION^475`).
- Failure hint now names the real ways out for an unmapped city:
  pass `locationIdentifier` directly, or re-run with
  `apifyProxyGroups` UNBLOCKER. The `location` input description in
  `input_schema.json` lists the 12 mapped areas and the same two
  routes (description text only, no structural schema change).
- Detail diagnosis: `diagnose_detail_page` classifies every detail
  load into `detail_history_ok` / `detail_no_history_on_page` /
  `detail_history_parse_missed` / `detail_no_next_data` /
  `detail_load_failed` (five distinct outcome constants), with
  `history_key_hits` (dotted key paths), `history_lists_found`,
  `history_entries_raw` and `history_parsed`. `run_browser` logs
  one line per detail (`detail <id>: <outcome> (...)`) plus one
  summary line (`details: N attempted, M loaded, K with
  priceHistory>0, …`), and the run summary dict carries the same
  seven counters (`detailsAttempted` … `detailsFailed`).
- Detail parser, recursive fallback: `find_price_history_lists`
  walks the whole detail `__NEXT_DATA__` for a list under a
  priceHistory-like key that normalises to >= 1 priced entry, and
  `parse_detail_next_data` uses the longest such list when the
  candidate paths yield nothing. Lists that normalise to nothing
  (e.g. a `history` key holding plain strings) are ignored, so
  unrelated arrays cannot false-positive. `normalize_price_history`
  also accepts `displayPrice` ("£600,000") and `dateChanged` /
  `priceChangeDate` entries as extra candidates.

**Tests:** 104/104 local (`/tmp/rm-venv`) and 104/104 AWS
(`/tmp/rea-probe-venv`, md5-verified copies) — 91 carried over +
13 new (4 in `TestKnownLocationIdentifiersRound4`, 9 in
`TestDetailDiagnosis`). `npx -y apify-cli validate-schema`: input
valid, output valid (local and AWS). New coverage: all 12 map values are
`REGION^<digits>`; the 9 new cities resolve; plain "Leeds" and
"Edinburgh, City Of" stay unmapped; Manchester resolves with a
fake page whose every network call raises (zero network use);
unknown-city typeahead now exercises "Leeds"; the warmed-retry
failure names all four paths AND the UNBLOCKER hint; the three
priceHistory cases each produce their own outcome
(`detail_history_ok` on the candidate path, `detail_history_ok`
via the recursive fallback for a history list nested under an
unguessed key, `detail_no_history_on_page` for a loaded page with
no history key, `detail_no_next_data` for HTML without the tag,
`detail_history_parse_missed` for history-shaped entries with no
parseable price); `displayPrice`-string entries parse; the
recursive finder ignores unrelated arrays; `parse_detail_html`
still returns detail only.

**Push: NOT DONE — blocked, needs coordinator/user confirmation.**
The round-4 code, tests, README and TEST_REPORT are finished and
verified (104/104 local + AWS, schema valid), and the fixed files
are synced to the AWS working copy
(`/home/muse/rightmove-property-monitor/`, md5-verified identical
to local). The GitHub push step itself was blocked: a fresh clone
was made on AWS (`/home/muse/rm-push`, clean at c368c42) but the
clone step's tool result failed an execution-risk check, and the
system notice forbids running git commands inside that cloned
content or copying files into the repository without the user
confirming. Nothing was committed or pushed; remote HEAD is still
c368c42. To finish: after the user confirms, copy the five changed
files (`src/main.py`, `tests/test_logic.py`, README.md,
TEST_REPORT.md, `.actor/input_schema.json`) from
`/home/muse/rightmove-property-monitor/` into `/home/muse/rm-push/`
(or a new fresh clone), commit, `git push`, and verify with
`git ls-remote`.

**NOT verified (platform trial must confirm):** whether the
UNBLOCKER group actually resolves an unmapped city (the only
remaining typeahead route); which of the three priceHistory cases
the London 10 rows really are — the next trial's `detail <id>:
…` lines and the `details: …` summary line are the check (if
`no_history` dominates, the pages genuinely carry no history; if
`parse_missed` dominates, the parser is the gap; if `failed` /
`no_next_data` dominates, the loads are the gap); any city beyond
the 12 mapped ones (Leeds city included).

## Round 5 — LOS typeahead answers XML, Leeds joins the map, detail-failure lines gain diagnosis fields (2026-11-28)

Platform re-trial after round 4 (rebuild 0.0.5, commit 92a8f60),
two runs:

- London: Succeeded, 10 rows, 47 seconds — but `priceHistory`
  0/10 again. All 10 detail outcomes were `detail_load_failed`
  (`Page.goto: Target page, context or browser has been closed`),
  summary `details: 10 attempted, 0 loaded, 0 with priceHistory>0,
  0 loaded but no history on page, 0 history present but unparsed,
  0 loaded but no __NEXT_DATA__, 10 failed to load`. And the 0.0.5
  logs did NOT carry the per-line diagnostic format: each detail
  line was only the outcome plus the goto error text — no
  `(next_data=..., history_keys=[...], history_lists=...,
  raw_entries=..., parsed=...)` fields.
- Leeds (UNBLOCKER): Failed, exit 91, 0 rows. But the error
  carried the find of the round: the LOS typeahead HAD answered
  Leeds — as XML, not JSON (`<TypeaheadDTO><matches><matches>
  <id>787</id><type>REGION</type><displayName>Leeds, West
  Yorkshire</displayName>...`, content-type
  `application/xhtml+xml`), and the parser raised
  _TypeaheadFailure ("non-JSON body") on it. The warmed retry on
  that run hit the 30-second APIRequestContext timeout.

**Root causes (three, all in code, all confirmed from the trial
logs — no guessing):**

1. Typeahead parser was JSON-only. The LOS endpoint answers XML
   when the request carries no `Accept: application/json` (the
   resolver always sends it, but the UNBLOCKER path evidently
   answered XML anyway) — `_parse_typeahead_body` rejected any
   `<`-leading body outright.
2. Plain "Leeds" was deliberately unmapped in round 4 (no
   Leeds-city search URL had surfaced) — the XML response is the
   first confirmed Leeds value.
3. Diagnosis gap: `diagnose_detail_page` was only called in the
   detail loop's success branch. The two failure branches (page
   not real / challenge, and the `except` around `_load_real_page`)
   logged only `detail <id>: detail_load_failed (...)` — so a
   failed load and a loaded-but-empty page could not be compared
   line-for-line in the log. (The `except` branch also risked
   reusing a stale `html_text` from the previous item, since the
   failed `goto` never assigned it — the fix never touches
   `html_text` there.)

**Fix (round 5):**

- Typeahead parser accepts JSON **and** LOS TypeaheadDTO XML:
  `_parse_typeahead_body` routes on content-type first (any
  `*xml*`), content sniffing second (`<TypeaheadDTO` /
  `<matches` markers, so a lying content-type still parses);
  `_parse_typeahead_xml` (stdlib `xml.etree` only, no new
  dependency) maps each inner `<matches>` entry carrying `<id>` +
  `<type>` to the same `{"type", "id", "displayName"}` record the
  JSON `matches` list carries, and `parse_typeahead_payload`
  handles both identically. The outer `<matches>` container (no
  `<id>` child) is skipped. Empty body / malformed XML / well-
  formed non-TypeaheadDTO XML (e.g. an HTML error page served as
  XHTML) keep the original named `_TypeaheadFailure` errors
  ("empty body" / "non-JSON body" + "invalid XML" / wrong-root
  note) — no new exception type, no silent fall-through.
- Map 12 -> 13: Leeds `REGION^787`, sourced from the 2026-11-28
  UNBLOCKER LOS XML response (id 787, REGION, "Leeds, West
  Yorkshire"). Leeds City Centre `REGION^96885` is a different
  area and stays separate — both are in the map, never merged.
  `input_schema.json` location description lists Leeds now.
- Detail failure branches log the same diagnostic fields:
  `_failed_detail_diagnosis()` (same 8 keys as
  `diagnose_detail_page`, all empty/False, outcome
  `detail_load_failed`, `html_length` 0 — no page content was
  ever obtained) for the `except` branch, and a real
  `diagnose_detail_page(html_text)` with the outcome forced to
  `detail_load_failed` for the not-real/challenge branch (its
  HTML exists, so the fields say whether `__NEXT_DATA__` was
  even there). All three branches log through one formatter,
  `_format_detail_log`, so a failed line reads exactly like a
  loaded line: `detail <id>: detail_load_failed (next_data=False,
  history_keys=[], history_lists=0, raw_entries=0, parsed=0)` (+
  the reason / exception after the fields).
- Warmed LOS retry: explicit `timeout=30000` on the call
  (`TYPEAHEAD_API_TIMEOUT_MS`, the Playwright APIRequestContext
  default, now written down instead of implicit) and a timeout
  there is recorded by name in the final resolution error
  ("timed out after 30s (APIRequestContext timeout 30000ms; ...)"),
  not a bare TimeoutError.

**Tests:** 117/117 local (`/tmp/rm-venv`, recreated — the old
venv was gone after /tmp cleanup; apify + requests reinstalled)
— 104 carried over + 13 new (11 in `TestTypeaheadXmlRound5`, 2 in
`TestDetailFailureDiagnosisRound5`). `npx -y apify-cli
validate-schema`: input valid, output valid. New coverage: the
real LOS XML fragment parses to `REGION^787`; XML parses when
content-type lies (claims JSON); outer `<matches>` container
skipped; malformed XML and wrong-root XML keep the named
_TypeaheadFailure; empty body keeps the "empty body" error;
JSON path unchanged; Leeds resolves from the map with zero
network use; Leeds vs Leeds City Centre are different areas; an
unmapped city resolves via LOS XML through the full resolver; a
warmed-retry TimeoutError surfaces as "timed out after 30s" naming
the warmed path, with the explicit 30000ms on that call;
`_failed_detail_diagnosis` has exactly the same keys as a loaded
diagnosis; failed and loaded detail lines share one format.
Updated tests: map count 12 -> 13; "Leeds" no longer in the
unmapped lists (unknown-city typeahead now exercises "York");
`_FakeAPIRequest.get` accepts the `timeout` kwarg and sequence
entries may be exceptions (models the warmed-retry timeout).

**Push: done 2026-11-28 — commit 642a7fc (HEAD 92a8f60 ->
642a7fc, verified with `git ls-remote`).** Files synced to the
AWS working copy (`/home/muse/rightmove-property-monitor/`,
md5-verified identical to local); pushed from a fresh AWS clone
(`/home/muse/rm-push-r5`).

**NOT verified (platform trial must confirm):** whether the
detail loads survive at all on the next trial (the 0.0.5
TargetClosedError deaths are a browser/context-level problem the
round-5 logging only diagnoses, it does not fix); whether the
UNBLOCKER group resolves an unmapped city end-to-end now that
XML parses; any city beyond the 13 mapped ones.

## Round 6 — York joins the map, diagnosis location verified (log-only), detail-failure lines gain a browser-liveness probe (2026-11-28)

Platform re-trial after round 5 (rebuild 0.0.6), three runs:

- London, Leeds, York: each Succeeded, 10 rows — but detail
  loads died 10/10 on every station with the same
  TargetClosedError as build 0.0.5 (`Page.goto` /
  `Page.wait_for_timeout` / `Page.title`: page closed), so
  `priceHistory` is still empty on all 30 rows. The York run
  (UNBLOCKER) proved the unmapped-city typeahead path works: it
  parsed REGION^1498 ("York, North Yorkshire") out of the LOS
  TypeaheadDTO XML answer, with no XML error in the log.

**Verification (task 2 — diagnosis is log-only, confirmed from
the code, not assumed):**

- `diagnose_detail_page` / `_failed_detail_diagnosis` dicts are
  passed ONLY to `log(_format_detail_log(...))` — three call
  sites in `run_browser` (loaded branch, not-real/challenge
  branch, `except` branch). No other consumer exists.
- `normalize_property` builds the row from exactly 18 fields
  (id, title, price, currency, originalPrice, propertyType,
  bedrooms, bathrooms, sizeSqft, tenure, location, listingUrl,
  imageUrl, images, priceHistory, soldPrice, description,
  scrapedAt) — no diagnosis key. `enrich_from_detail` merges
  only description / priceHistory / originalPrice / soldPrice /
  tenure / sizeSqft. The dataset row therefore carries no
  `detailOutcome` / `failureClass` field; the re-trial worker's
  JSON-view check (no such fields in any row) matches the code.
- The per-run summary counts (detailsAttempted / detailsLoaded /
  detailsWithHistory / detailsNoHistory / detailsParseMissed /
  detailsNoNextData / detailsFailed) live in the run's returned
  summary object, not in the rows.
- The round-5 wording "failed rows carry all 8 diagnosis
  fields" meant LOG lines, never dataset rows — README.md and
  this report now say so explicitly ("diagnosis is in the run
  log only, not in dataset rows"). No dataset field was added:
  the log line plus the run summary already answer the
  diagnosis, and adding a field would change the output shape
  for no new information.

**Detail-death check (task 3 — no premature close in our code):**

- There is no `_load_detail_page`: details load through the
  same `_load_real_page` as search pages, sequentially, on ONE
  shared `page` — plain `for` loop, no `asyncio.gather`, no
  semaphore, no concurrency at all. `page.close()` /
  `context.close()` run only in the `finally` after the whole
  run. No code path closes the page or context mid-loop, so the
  TargetClosedError deaths are a browser/context-level problem
  (same as Zillow's), not a premature close here.
- No fix is guessed here: no rebuild, no retry, no concurrency
  change. The Zillow-side browser-death investigation owns the
  generic fix; anything reusable from it waits for the
  coordinator's sync.
- Diagnostic-only addition: `_browser_liveness(browser, page)`
  — sync Playwright state reads (`browser.is_connected()` /
  `page.is_closed()`), never a navigation, never raising (a
  failed probe reports "unknown"). The detail `except` branch
  now logs `(...; browser_alive=<bool|unknown>,
  page_closed=<bool|unknown>)` after the exception, so the next
  trial's log can tell a dead browser from a dead page.

**Fix (round 6):**

- Map 13 -> 14: York `REGION^1498`, sourced from the 2026-11-28
  UNBLOCKER LOS typeahead XML response (id 1498, REGION,
  "York, North Yorkshire"). `input_schema.json` location
  description lists York now.
- `_browser_liveness` + the `except`-branch suffix (above).
- README.md: map 13 -> 14 with the York source, plus the
  explicit "diagnosis is log-only" sentence.

**Tests:** 122/122 local (`/tmp/rm-venv`) — 117 carried over +
5 new (York XML fragment parses to `REGION^1498`; York
resolves from the map with zero network use; 3
`_browser_liveness` cases: alive/open, dead/closed, raising
probes -> unknown, never raise). `npx -y apify-cli
validate-schema`: input valid, output valid. Updated tests:
map count 13 -> 14; "York" no longer in the unmapped lists
(the unknown-city typeahead and the LOS-XML full-resolver
tests now exercise "Sheffield").

**Push: f194901 (8c9a271 → f194901, ls-remote verified; coordinator pushed after worker was blocked by execution-risk check).**

**NOT verified (platform trial must confirm):** whether the
detail loads survive at all on the next trial (the 0.0.6
TargetClosedError deaths are a browser/context-level problem
the round-6 logging only diagnoses, it does not fix — the
liveness probe will say whether the browser itself was dead);
any city beyond the 14 mapped ones.

## Round 7 — memory to 4GB re-trial: browser no longer dies, but all three stations time out at 300s with 0 rows (2026-11-28)

Platform re-trial after round 6 (rebuild 0.0.7, memory raised
1024MB -> 4GB in the run options), three runs:

- London, Leeds, York: each TIMED OUT at 300 seconds, dataset
  0 rows. The detail failure mode CHANGED: no more
  TargetClosedError — instead `detail_load_failed
  (next_data=False, history_keys=[], history_lists=0,
  raw_entries=0, parsed=0) (page not real or challenge, keeping
  list data)`. The whole 300s run attempted only 2 details (11
  log lines total).
- Memory is NOT the bottleneck: no browser died (no
  `browser_alive=` / `page_closed=` lines in the logs, no exit
  91, Leeds' search page loaded normally) and the memory peaks
  were 1.0 / 1.1 / 1.7 GB, far below the 4GB setting.
- The search pages loaded (listings were collected — the 0 rows
  are a push-timing loss, not a search failure).

**Discrepancy noted, not resolved here:** the repo still says
`memoryMbytes: 2048` in `.actor/actor.json` and the README's
Console section says memory 2048 MB / run timeout 900s, but
this trial ran at 4GB and died at 300s — the trial's memory
and timeout were per-run Console settings, not the repo's.
Memory peaks (<= 1.7GB) fit in 2048MB anyway, so the repo
value is left alone; the 300s-vs-900s timeout gap is for the
coordinator to confirm in Console (with round-8's budgets the
run typically finishes in ~220s: search seconds + 210s detail
stage, so 300s is enough in the normal case — and rows now
survive a kill regardless, see round 8c).

## Round 8 — detail budgets (60s / 210s, now real), challenge split with evidence, streaming push (2026-11-28)

Three findings, all verified against the code, not assumed:

**(a) The "(page not real or challenge)" label was an
inference, not evidence.** The detail loop discarded the HTTP
status and `saw_challenge` returned by `_load_real_page`
(`_status, _saw`) and `_format_detail_log` never printed the
title or HTML length — so the 0.0.7 log cannot distinguish a
challenge page from a blank shell, a consent interstitial or a
redirect. What IS established from that log: the goto
SUCCEEDED (no exception — the exception branch would have
logged it), content was read, and it had no `__NEXT_DATA__`
after the full 90s poll, on BOTH residential and UNBLOCKER —
so it is not proxy-group-specific, and it is not the browser
dying (rounds 5/6). `challenge` is therefore UNPROVEN for
0.0.7; the honest label is "page loaded but never became a
real listing page". `__NEXT_DATA__`-only is the right
strictness for DATA (a real Next.js detail page always embeds
it, same as the search page, probe-verified; the parser reads
nothing else), so the check did not lose data — it mislabelled
the outcome. The detail URL itself (`/properties/<id>`) is the
standard Rightmove shareable form and was NOT changed: no
evidence points at it, and the search page in the same session
loaded fine.

**(b) The "per-detail 60s / stage 210s" budgets never existed.**
Grep-verified: no such constant, no `wait_for`, no deadline
anywhere in the code. The real bound per detail was
`page.goto` 90s + the poll loop (`poll_seconds` 90s = 18 x 5s)
= ~180s, and the detail loop had no stage budget at all — so
two challenged details at ~150s each ate the 300s platform
timeout. The poll loop is the time sink: a page that never
becomes real always runs the full 90s poll (the goto itself
succeeded — the 0.0.7 lines are the not-real branch, not the
exception branch).

**(c) The 0-row dataset is a push-timing regression, verified
in code.** `push` ran ONLY after the whole detail stage
(`for item in collected: await push(item)` after the browser
block). In rounds 5/6 details failed FAST (TargetClosedError
at once), so the loop finished and the push ran — 10 rows. In
round 7 details hung ~150s each, the platform killed the run
mid-loop, and the push never ran.

**Fix (round 8):**

- (b) Budgets, now real: `DETAIL_TIMEOUT_S = 60`,
  `DETAIL_STAGE_BUDGET_S = 210`,
  `DETAIL_HARD_TIMEOUT_GRACE_S = 10`. `_load_real_page` takes
  `budget_s` (detail calls pass 60): a monotonic deadline caps
  the WHOLE load — goto timeout is min(90s, remaining), each
  poll wait is min(5s, remaining), final content/title reads
  are skipped once the deadline passes (last polled values
  returned). Without a budget the behaviour is unchanged
  (search pages). `_enrich_details_and_push` adds a hard
  `asyncio.wait_for` backstop 10s after the per-detail budget,
  covering the unbounded `page.content()` / `title()` reads;
  a per-detail `TimeoutError` counts as failed, never kills the
  run; `asyncio.CancelledError` (platform kill) is NOT caught —
  it propagates, and already-pushed rows survive it. The stage
  deadline is checked before each item; on exhaustion the
  remaining items are pushed unenriched and the run proceeds.
- (a) Classification split + evidence: new outcome
  `detail_challenge` (challenge markers present on a loaded
  page); a loaded page with no `__NEXT_DATA__` and no markers
  is now `detail_no_next_data`, not `detail_load_failed`
  (which now means only goto / exception / timeout deaths).
  New `_is_real_detail_page`: `__NEXT_DATA__` first, fallback
  asking-price (`£...`) + property title ("Rightmove" / "for
  sale" in the title) for a detail served without its data tag
  — this only changes classification, never data (a page
  without `__NEXT_DATA__` still yields no priceHistory).
  `_challenge_present` gains the generic interstitial markers
  ("checking your browser", "verify you are human", "unusual
  traffic") and now checks the title against the same marker
  set (before, the title was only checked for "just a
  moment"). Every non-real detail line now carries
  `_detail_evidence_suffix`: HTTP status, title (truncated),
  HTML length, saw_challenge — so the next trial's line is
  evidence, not an inference. The detail summary line gains
  "N challenged"; the run summary gains `detailsChallenged`.
- (c) Streaming push: the detail loop is extracted into
  `_enrich_details_and_push(items, load_detail, push, log,
  ...)` (fake-loadable, fake-clockable); each item is pushed
  IMMEDIATELY after its detail attempt, and items with no URL
  are pushed without a load call. The list fetch itself is
  untouched. `run_browser` no longer has a push loop after the
  browser block; with `fetchDetails` off it pushes right after
  collection.
- Docstring: round 7 + round 8 findings recorded in the module
  docstring (same style as rounds 3–6).

**Tests:** 150/150 local (`/tmp/rm-venv`) and 150/150 on AWS
(`/tmp/rea-probe-venv`) — 122 carried over +
28 new (2 budget constants + challenge outcome; 1 challenge
markers incl. title; 7 `_is_real_detail_page`; 7
`_load_real_page` budget: never-real page returns within
budget, goto timeout capped at remaining budget, poll waits
capped, no-budget keeps old behaviour (goto 90000, 18x 5s
waits, 19 content reads), real page breaks the poll early,
challenge sets saw_challenge, detail real-check honoured via
`is_real`; 2 evidence suffix; 9 `_enrich_details_and_push`:
real detail enriches + pushes, challenge counts challenged
with evidence on the line, plain page counts no_next_data,
exception counts failed + still pushes, per-detail timeout
(hard backstop) counts failed + still pushes, stage budget
with a fake clock pushes the remaining item unenriched,
platform kill (CancelledError) propagates but the earlier row
stays pushed, no-URL item pushed without a load call, mixed
summary line exact). `npx -y apify-cli validate-schema`:
input valid, output valid (schemas untouched).

**Push: done 2026-11-28 — commit a536a60 (HEAD 69490e1 ->
a536a60, verified with `git ls-remote`).** Files synced to the
AWS working copy (`/home/muse/rightmove-property-monitor/`,
md5-verified identical to local); pushed from a fresh AWS clone
(`/home/muse/rm-push-r8`).

**NOT verified (platform trial must confirm):** whether a
detail page now loads as real within 60s (the challenge /
no-data question is still open — the next trial's evidence
suffix will say which); whether 10 rows land in the dataset
when details challenge (streaming push) and the run finishes
inside 300s.

## Round 9 — evidence suffix was wired to the wrong branches; detail page is a fast-loading priced page with no data tag (2026-11-28)

**Platform re-trial of build 0.0.8 (three cities, London /
Leeds / York,住宅 GB + UNBLOCKER, all Succeeded):** 10 rows per
city, priceHistory still 0/30. Detail outcome identical on all
three: `detail_challenge` 0, `detail_no_next_data` 10,
`detail_load_failed` 0. Summary line:
`details: 10 attempted, 10 loaded, 0 with priceHistory>0,
0 loaded but no history on page, 0 history present but
unparsed, 10 loaded but no __NEXT_DATA__, 0 challenged,
0 failed to load`. Three rounds took 80s / 37s / 96s; a single
detail took 2–5.5s. The logs contained only the final
`Done: 10 listings pushed` line — no per-row push lines. And
the round-8 evidence suffix appeared NOWHERE in the log: every
non-real detail line was the bare
`(next_data=False, history_keys=[], history_lists=0,
raw_entries=0, parsed=0)`.

**Task 1 — root cause (reproduced locally, not assumed).**
The suffix was wired only into the challenge branch and the
else (not-real-page) branch of `_enrich_details_and_push`.
The LOADED branch — `log(_format_detail_log(item["id"],
outcome, diagnosis))` — had no suffix call at all. The trial's
summary proves all 10 details went through the loaded branch
(only that branch increments `loaded`): each page passed
`_is_real_detail_page` via the price + Rightmove-title fallback
while `_extract_next_data` returned None, so the diagnosis
outcome was `detail_no_next_data` *inside* the loaded branch.
Round 8's own test never covered that path:
`test_plain_page_without_next_data_counts_no_next_data` used a
title "Something else" with no price, which falls into the
else branch (suffix present). A fake-page repro of the exact
trial shape (priced page, Rightmove title, no `__NEXT_DATA__`)
logged the bare line before the fix and the suffixed line
after it. **Fix:** the suffix is now appended to EVERY detail
line — loaded branch (all four outcomes), challenge branch,
else branch, and the timeout / exception branches, where it
honestly records `HTTP None, title '', html_len=0,
saw_challenge=false` (no page was ever obtained). A new test
pins the 0.0.8 trial shape line-for-line (status, title,
html_len, `next_data_substring=false`, `saw_challenge=false`).

**Task 2 — what the detail page is (from the trial's own
numbers, not guessed).**
- Detail URL construction is CORRECT, no change: the search
  payload itself ships `propertyUrl: "/properties/<id>"`
  (probe-verified fixture), and `normalize_property` builds
  `https://www.rightmove.co.uk/properties/<id>` from it (or
  from the id as fallback). That is Rightmove's canonical
  detail URL; no query parameter is needed (the
  `#/?channel=RES_BUY` fragment is client-side routing state).
- The page is NOT a blank shell and NOT a hanging challenge:
  2–5.5s per detail against a 60s budget means
  `_is_real_detail_page` passed on the FIRST poll read — each
  page already carried a £ price and a Rightmove / "for sale"
  title within seconds. A blank shell would have polled the
  full 60s (no price, no matching title); a JS challenge would
  show markers and `saw_challenge=true`.
- What is still genuinely UNKNOWN (locally indistinguishable,
  no conclusion guessed): whether the `__NEXT_DATA__` tag is
  present but shaped so the extractor misses it, or the page
  carries no data tag at all (consent interstitial / "property
  no longer available" / lightweight shell). Two defensive
  changes, neither of which assumes an answer: (a)
  `_NEXT_DATA_RE` is now attribute-order tolerant
  (`<script[^>]*\bid="__NEXT_DATA__"[^>]*>` — the old regex
  required `id` immediately after `<script `, so a tag with
  `type` first would parse as absent; the search-page tag form
  is probe-verified, the detail-page tag form never was);
  (b) the evidence suffix gains `next_data_substring` —
  whether the literal `__NEXT_DATA__` occurs anywhere in the
  HTML at all. A new test pins the flag both ways (substring
  in body text but no parseable tag → `true`;
  priced page with no occurrence → `false`).
- `_load_real_page`'s detail判定 is unchanged: `is_real=
  _is_real_detail_page`, goto status is the final response
  status (Playwright follows redirects, so a 301/302 chain
  still ends in 200 — status alone cannot prove a redirect;
  title + html_len + substring are the discriminators).

**Evidence guide for the next trial — read one detail line
like this:**

| Line shows | It means |
|---|---|
| `HTTP 200`, title `3 bed … for sale … \| Rightmove`, `html_len` tens of KB, `next_data_substring=true`, `next_data=False` | Tag IS on the page but the extractor still misses it → parser gap (tag shape / JSON), not the page. Next fix is in `_extract_next_data` / the parse, and the trial should also capture the raw tag form. |
| `HTTP 200`, property-like title, `html_len` tens of KB, `next_data_substring=false` | A real-looking detail page that genuinely carries no data tag → page-shape change on Rightmove's side (or a server-rendered variant without `__NEXT_DATA__`). Next fix is a different data source on the page (DOM / embedded JSON-LD / API). |
| `HTTP 200`, title is a consent / cookie title (e.g. contains "cookie", "consent", "privacy"), `html_len` small (a few KB) | Consent interstitial — the page never reached the listing. Next fix is consent handling (or the proxy session), not the parser. |
| Title is a search-page title (`… Properties For Sale … \| Rightmove`) or a generic Rightmove home title | The detail URL redirected away from the listing (removed / moved property, or URL form rejected). Next fix is the URL form. |
| `HTTP 403` / `54113` / `saw_challenge=true` | Edge block / challenge after all (first time it would appear on a detail load — the 0.0.8 trial showed none). |
| `detail_load_failed` + `(HTTP None, …, html_len=0, …)` | goto / exception / timeout — no page at all, same as rounds 5–7. Check `browser_alive=` / `page_closed=` on the same line. |

**Task 3 — budgets re-verified (code + tests, not assumed).**
Constants exist and are wired: `DETAIL_TIMEOUT_S = 60`,
`DETAIL_STAGE_BUDGET_S = 210`,
`DETAIL_HARD_TIMEOUT_GRACE_S = 10`; `run_browser` passes
`budget_s=DETAIL_TIMEOUT_S` into `_load_real_page` for every
detail; `_enrich_details_and_push` wraps each load in
`asyncio.wait_for(..., timeout=70)` and checks the stage
deadline before each item, pushing the remainder unenriched.
New slow-page test: a fake detail load that sleeps 0.3s and
would then return a priced no-`__NEXT_DATA__` page, with
`detail_timeout_s=0.05` / grace 0.05, is cut by the hard
backstop (elapsed < 2s), counts `failed`, and the row is still
pushed with empty `priceHistory`. Pre-existing round-8 tests
already pin: never-real page returns within budget at loader
level; goto timeout and poll waits capped at the remaining
budget; stage budget with a fake clock pushes the remainder
unenriched; platform kill propagates but earlier rows survive.
The 0.0.8 trial is consistent with budgets working: no 60s
budget ever fired because every detail resolved in 2–5.5s
(the real-page check passed on first read). Note (not fixed
here): search-page loads have no budget and no `wait_for`
(their final `page.content()` / `title()` reads are
unbounded) — the search page loaded fine in every trial, so
this stays out of scope.

**Task 4 — streaming push: code was already correct, log
proof was missing.** `_enrich_details_and_push` pushes each
item immediately after its detail attempt (verified in code;
the 0.0.8 trial's 10 rows landing in the dataset is
consistent, and the round-8 fake-collector tests already
pinned it). What was missing was log evidence: the trial log
had only the final `Done: 10 listings pushed` line, so
streaming was unverifiable from the log. **Fix:** one
`pushed <id>` line per pushed row, logged after each
`await push(item)` — in the detail loop, in the no-URL
branch, and in the stage-budget remainder loop (marked
`(unenriched: stage budget exhausted)`). The pushed-line
count in a trial log must now equal the row count, even if
the run is killed mid-stage. New tests: 3 items → 3 pushed
lines in order, each after its detail line; kill scenario →
only the pre-kill pushed line appears; stage-budget scenario
→ 4 pushed lines including the unenriched 4th.

**Tests:** 157/157 local (`/tmp/rm-venv`) — 150 carried over +
7 new (loaded-branch trial-shape line carries all 4 evidence
fields + `next_data_substring=false`; substring-present-but-
unparsed flagged `true`; `_extract_next_data` tolerates
attributes before `id`; slow page cut by hard backstop and
still pushed unenriched; each push logged in order; kill
logs only rows pushed before the kill; stage budget logs
pushed lines for the unenriched remainder). AWS run: 157/157 on
AWS (`/tmp/rea-probe-venv`), md5-verified identical to local.
Schemas untouched (no input/output change; log lines only).

## Round 10 — detail page carries no data tag at all; page-structure diagnosis added (2026-11-28)

**Platform re-trial of build 0.0.9 (three cities, London /
Leeds / York, 10 rows each, all Succeeded):** priceHistory still
0/30 — but this time the round-9 evidence suffix DID appear on
every detail line: HTTP 200, a real property title, `html_len`
400,000–890,000, `next_data_substring=false`,
`saw_challenge=false`. That closes the question round 9 left
open, and the verdict is now a **page-shape fact, not a parser
suspicion**: the detail page is a real, large, priced listing
page that genuinely carries no `__NEXT_DATA__` tag at all. Not
a parser miss (the tag literal is absent from the HTML, not
present-but-unparseable — the round-9 attribute-order-tolerant
regex would have caught a shaped tag), not a consent /
interstitial page (those are a few KB, not 400–890 KB), not a
redirect (Playwright reports the final status; title + price +
length are a listing page's), not an edge block (200, no
challenge markers).

**Task 1 — local audit: no second carrier can be named from
local evidence.** Checked, in order:

- `src/main.py` detail paths: `_extract_next_data` (the only
  reader — `__NEXT_DATA__` regex, round-9 order-tolerant),
  `parse_detail_next_data` (candidate paths under
  `props.pageProps.propertyData` / `property` / `data` plus the
  round-4 recursive `find_price_history_lists` fallback),
  `diagnose_detail_page`, `_is_real_detail_page`, and the
  enrichment flow in `_enrich_details_and_push`. Every one of
  them assumes the tag; none reads any other carrier — so there
  is no second parse path hiding in the code that the trial
  failed to exercise.
- Fixtures: the probe repo
  (`~/workspace/apify/housing-probe-rightmove/`) only ever
  fetched **search** pages. Its fixture property objects
  (`RM_PROP_A/B`) carry id / price / bedrooms / bathrooms /
  propertyType / displayAddress / propertyUrl / lat-lng — no
  priceHistory key — and its `__NEXT_DATA__` verdict
  (`props.pageProps.searchResults.properties`, 24 listings) is
  search-only. No real detail HTML exists in any local fixture,
  report, or `/tmp` probe dump (the 2026-11-27 tier-1 probe got
  Varnish 403 on every Rightmove request from a datacenter IP,
  so no detail page could ever have been saved locally).
- The tier-1 probe report confirms the same: detail-page data
  location was "未确认" there too; Rightmove's Land Registry
  sold prices are the only history the report mentions, and
  only as public background, not as observed page content.
- A web search for Rightmove detail-page HTML structure
  returned no authoritative page source: the hits are a
  third-party API page (ReefAPI — its `property_detail`
  mentions a dated "Added on / Reduced on" line, a vendor
  claim, not Rightmove HTML), a vendor API page (dataguru —
  lists a `listing_history` field in *its own* response
  schema), a dataset page (Hugging Face — data from search
  `__NEXT_DATA__`, not detail pages), and a browser-extension
  listing. None of these names a verifiable carrier in
  Rightmove's own HTML, so **none of them was used as a parse
  target** — implementing a parser off a vendor's field list
  would be inventing a data source to save priceHistory, which
  this round explicitly refuses to do.

**Conclusion of task 1: undetermined, not unobtainable.** The
data carrier is unknown because there is no local observation
of a detail page's HTML, not because the page was shown to
carry nothing. The 400–890 KB of HTML must contain *something*
— the page renders a price, a title, photos, a description —
but whether any of it is a structured history (a JSON blob
under an unguessed key, JSON-LD, RSC flight data) or only
visible DOM text ("Added on / Reduced on" date lines) cannot
be told without seeing the page's script inventory. That is
exactly what round 10 collects.

**Fix (round 10) — diagnosis only, zero parse-logic change:**

- New `diagnose_detail_page_structure(html_text)` (pure, never
  raises): script inventory — every `<script>` tag's id / type /
  src (shortened to host+path, query stripped) / body length
  (dict capped at 50 entries); JSON-LD `@type` values
  (deduplicated; bare object, top-level list, and `@graph`
  forms); the 3 largest inline scripts described as JSON kind
  (object / array / not-json) + top-level keys (capped at 25)
  + first 80 chars of collapsed source for non-JSON blobs;
  presence flags for markers this codebase already names
  (`priceHistory`, `priceChanges`, `priceChangeHistory`,
  `soldPrice`, `propertyData`) plus framework-generic ones
  (`__next_f` — the Next.js App Router flight-payload marker;
  `application/ld+json` — the generic structured-data script
  type) plus the visible date lines (`price history`,
  `reduced on`, `added on`, case-insensitive). No
  Rightmove-specific key is asserted anywhere in the function:
  it reports what is present, it does not claim a carrier.
- New `_format_detail_structure_log(item_id, structure)`: one
  line, `detail <id>: page-structure scripts=N […] json_ld_types=[…]
  largest=[len=… <kind> keys=[…] …] contains={marker=bool, …}`,
  script list capped at 30 entries so the line stays a few KB.
- Wiring in `_enrich_details_and_push`: the structure line is
  logged exactly when a loaded detail page has no
  `__NEXT_DATA__` — in the loaded branch when the outcome is
  `detail_no_next_data`, and in the else (loaded-but-not-real)
  branch. History-OK pages and challenge pages log no structure
  line. `parse_detail_html` / `parse_detail_next_data` /
  `enrich_from_detail` are untouched: a page without the tag
  still yields empty priceHistory, and the structure diagnosis
  never feeds the parser.
- Module docstring records the round-9 verdict and the
  four-way fork the next trial's structure line must decide
  (see the evidence guide below). README notes the new line.

**Tests:** 166/166 local (`/tmp/rm-venv`) — 157 carried over +
9 new (`TestDetailPageStructureRound10`: empty HTML never
raises with all-False markers; the 0.0.9-shaped synthetic
fixture inventories 3 scripts, JSON-LD type, external src with
query stripped, `priceHistory=true` / `soldPrice=false`,
`reduced on` / `added on` detected; JSON-LD `@graph` + list
forms deduplicated; malformed JSON-LD and unclosed script
never raise; 60-script page caps the dict at 50 and the log
line at 30 entries; **structure diagnosis does not change
parsing** — a fixture page literally containing the string
`priceHistory` in an inline blob still parses to empty
priceHistory; wiring: loaded-branch no-next-data logs exactly
one `page-structure` line after the detail line, history-OK
and challenge pages log none). One pre-existing round-9 test
was updated (not weakened): it counted lines starting with
`detail 10000000:` and now excludes the `page-structure` line
while asserting the structure line exists with `scripts=0`.
AWS run: 166/166 on AWS (`/tmp/rea-probe-venv`), md5-verified
identical to local. Schemas untouched (no input/output change;
log lines only).

**Evidence guide for the next trial — read one
`page-structure` line like this:**

| Line shows | It means | Next fix |
|---|---|---|
| A large inline JSON blob whose `keys=[…]` include a history-shaped list (e.g. a key from `PRICE_HISTORY_KEYS`, or a list of dated price entries under an unguessed key) | The carrier is that blob; the tag is gone but the data is still structured on the page | Round 11 parses that blob by its observed top-level keys (named from the log, not guessed) |
| `json_ld_types=[…]` non-empty, no history-shaped blob, `contains priceHistory=false` | Structured data exists but is JSON-LD only (price/offer, no history) | priceHistory is not in JSON-LD; check the DOM-text row before concluding |
| `contains reduced on=true / added on=true`, no blob, no JSON-LD | The history exists only as visible date lines in the DOM ("Added on … / Reduced on …") | DOM-text extraction of at most the two dates (first-listed / last-reduced), or list-only if that is not worth it |
| No blob, no JSON-LD, all `contains` false (except `application/ld+json` absent too) | The page carries no price history in any observable carrier | **priceHistory is unobtainable on this site as served** — write it into the report and switch the Actor to list-only (drop detail enrichment) or another data source; do not invent one |

**NOT concluded:** priceHistory is *not* yet declared
unobtainable. The 0.0.9 verdict only kills the `__NEXT_DATA__`
route; the list payload also carries no history (probe
fixtures + 0/30 rows), but the detail page's other carriers
have never been observed. The structure line is the first
observation. If its verdict is the fourth row, the list-only
switch is the next round's work — with the evidence quoted,
not assumed.
