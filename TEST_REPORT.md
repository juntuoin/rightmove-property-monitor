# Rightmove Property Monitor — Test Report (2026-11-28)

Full-Actor development, workflow stages 0–6 only. Local code:
`~/workspace/apify/rightmove-property-monitor/` (also on AWS at
`/home/muse/rightmove-property-monitor/`, md5-verified copy).
**GitHub repo does NOT exist yet** (user creates it later); no push,
no Console import, no build, no publish, no Monetization, no pricing,
no paid platform trial run.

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
  setting is what the probe runbook used).
- No `Actor.charge` call and no `pay_per_event.json`: pricing is NOT
  decided (workflow stage 11, out of scope for stages 0–6).

## Next steps (for the parent / coordinator, stages 7+)

1. User creates the private GitHub repo; push from AWS.
2. Console (heralded_variety — lupine is capped until Dec 2): import
   from Git, auto-build OFF (Manual builds) immediately, manual build
   once, memory 2048 MB, run timeout 900 s.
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
