"""Rightmove Property Monitor — Apify Actor (Python + Camoufox).

Business problem (workflow stage 0)
------------------------------------
UK home buyers / property investors watching a target area have to
re-open Rightmove search pages by hand, copy prices into a sheet and
notice — days late, if at all — when a listing's asking price drops.
This Actor is a *listing-price & price-drop monitor* for Rightmove,
not a "can scrape Rightmove" crawler:

* give it an area (e.g. London) and filters, it returns the current
  for-sale listings with price, type, rooms, size, tenure and links;
* with ``fetchDetails`` on, each listing also carries its price-change
  history and full description from the detail page;
* with ``onlyNew`` on, it remembers id -> last price in a named
  Key-Value Store and pushes only new listings and price changes to
  webhook / Slack / Telegram — a price drop is the alert, not the
  whole list again.

Suggested store name: "Rightmove Property Price Monitor — New
Listings & Price Drop Alerts".

Tech selection (workflow stage 1 / tech-selection chapter)
----------------------------------------------------------
Probed live 2026-11-27/28 (probe repo
``~/workspace/apify/housing-probe-rightmove/``):

* Pure HTTP from a datacenter egress: search page AND the frontend
  search API ``/api/_search`` both return 403 / 425 B, three times,
  with and without full browser headers. The block page is a generic
  Varnish 403 (``Error 54113``), no vendor fingerprint, no JS
  challenge — the edge refuses outright. Pure HTTP is out.
* Camoufox + Apify Proxy RESIDENTIAL, GB exit, one fixed proxy
  session: platform trial ``yzivbgQvpuXWTF9kf`` (build 0.0.2)
  ``passed_waf=true``, HTTP 200, no challenge, 1.4 MB page,
  ``__NEXT_DATA__`` present. Residential route VERIFIED.
* Data location (verified by the 2026-11-28 diagnosis, not by
  guessing): the whole result list is embedded in the search page's
  ``__NEXT_DATA__`` JSON at
  ``props.pageProps.searchResults.properties`` — 24 listings per
  page. Do NOT call ``/api/_search`` directly (edge-blocked) and do
  NOT judge the page by literal substring counts: ``"propertyData"``
  is not a string Rightmove emits on a search page and ``"soldPrice"``
  belongs to the Land Registry sold-prices feature on detail pages —
  both read 0 on a perfectly real page.
* One page counted 25 listings instead of the expected 24 — most
  likely one promoted / featured listing. The full Actor therefore
  de-duplicates every page by property id, and ``maxItems`` counts
  AFTER de-duplication and filtering.
* Unblocker fallback needs no rebuild: change ``apifyProxyGroups``
  to ``["UNBLOCKER"]`` in the run input; the code switches to
  ``geoip=False`` + an ``ignore_https_errors`` context automatically
  (same pattern as Keller Williams / #6 / #11, verified 2026-11-27).

What is NOT verified yet (platform trial must confirm)
------------------------------------------------------
* The ``resultCount`` field name/position: the probe trial returned
  ``next_data_result_count = null`` — ``searchResults.resultCount``
  was not found. This Actor tries a candidate list
  (``resultCount``, ``totalResults``, ``resultsCount``, ``count``,
  ``numberOfProperties``, ``totalCount``) and reports whichever is
  present; if none is present the count is ``None`` and pagination
  falls back to "stop when a page returns < 24 listings". The real
  field name is still UNVERIFIED — see ``find_result_count``.
* ``sortType`` values: the task brief's commonly cited mapping is
  6 = newest, 10 = price ascending, 11 = price descending. NOT
  verified against a real page — the trial must check the URL the
  site actually emits when sorting in the browser.
* ``propertyTypes`` URL values (detached / semi-detached / terraced /
  flat / bungalow / land / park-home) and the ``minPrice`` /
  ``maxPrice`` / ``minBedrooms`` parameter names: same status —
  plausible from Rightmove's public search URLs, NOT verified.
  Server-side filters are therefore treated as a hint only; the
  Actor ALWAYS re-applies price / bedroom / type filtering
  client-side after fetching, so a wrong server parameter can cost
  coverage but cannot corrupt the output.
* Detail-page ``__NEXT_DATA__`` shape (price history, sold price,
  tenure, floor area): no real detail page has ever been fetched.
  ``parse_detail_next_data`` tries several candidate key paths and
  returns empty/None when absent — detail fields are best-effort and
  the README says so. The trial must confirm the real keys.
* The location typeahead endpoint is
  ``https://los.rightmove.co.uk/typeahead?query=<name>&limit=10&exclude=STREET``
  (field-tested by the Browser Use Rightmove skill, 2026-10-23, real
  output: Bristol -> REGION^219, Camden Town -> REGION^85262).
  It answers ``{"matches": [{"type", "id", "displayName"}]}`` and
  needs ``Accept: application/json`` — without it you get XML.
  The old ``www.../typeahead/uknostreet/<query>.json`` path is NOT
  the live endpoint: on the 2026-11-28 Console trial it answered
  HTTP 2xx with an empty (non-JSON) body, and the old code called
  ``json.loads`` on it unguarded. ``JSONDecodeError`` is a
  ``ValueError`` subclass, so the old ``except ValueError: raise``
  re-raised it raw and the run died with a bare JSONDecodeError
  (exit 91, 0 rows) instead of falling through to the next path.
  Round 2 (2026-11-28) switches the primary path to the LOS
  endpoint, keeps the legacy path only as a fallback, and validates
  status / Content-Type / body before parsing — a bad payload is
  now a named, diagnosable failure on that path, never a crash.
  Live Rightmove confirmation is still the platform trial's job:
  from a datacenter IP both hosts answer 403 (Varnish Error
  54113), so the LOS endpoint cannot be verified from here or AWS.
  Round 3 (2026-11-28): the re-trial (build 0.0.3, residential GB)
  got 403 on BOTH typeahead hosts — LOS is not just a datacenter
  problem — and the same-origin fetch of the legacy endpoint
  returned an HTML page (HTTP 200, non-JSON). So the Actor now
  (a) resolves London / Bristol / Camden Town from a built-in map
  of identifiers confirmed by real measurements (no network call,
  no typeahead), (b) accepts a run with only ``locationIdentifier``
  set (``location`` is no longer a required schema field), and
  (c) retries the LOS endpoint once through the APIRequestContext
  after the homepage visit has warmed the session cookies — the
  one combination the re-trial never tried. Whether the residential
  LOS 403 is cookie-gating or exit-IP reputation is UNVERIFIED
  from here and stays the platform trial's job; nothing about it
  is guessed into the code beyond the warmed retry.
  Round 4 (2026-11-28): the build 0.0.4 Manchester re-trial
  DISPROVED the warmed retry — the LOS endpoint 403s even after
  the homepage visit, so the residential 403 is exit-IP reputation
  at the edge, not session-gating. Path 4 stays in the chain (one
  cheap request, harmless) but nothing depends on it any more:
  unmapped cities must pass ``locationIdentifier`` directly or
  re-run with the UNBLOCKER proxy group. The built-in map grew
  from 3 to 12 areas in round 4 — every new value read off a real
  Rightmove search URL (see ``KNOWN_LOCATION_IDENTIFIERS``).
  The same re-trial's London run (10 rows, all 8-digit numeric
  ids) came back with ``priceHistory`` empty on all 10 rows, so
  round 4 also adds detail-page diagnosis: every detail load is
  now classified as loaded-with-history / loaded-but-no-history-
  on-page / history-present-but-unparsed / failed-to-load, and
  the run logs a per-item outcome plus a summary — the next
  trial's logs, not a guess, will say which of the three it is.
  The detail parser also gained a recursive fallback: if the
  history list is not under the candidate key paths, any
  priceHistory-like list anywhere in the detail ``__NEXT_DATA__``
  is used (only lists that normalise to at least one priced entry
  count, so unrelated arrays cannot false-positive).
  Round 5 (2026-11-28): the build 0.0.5 London re-trial came back
  with priceHistory empty on all 10 rows again — every detail load
  failed with ``Page.goto: Target page, context or browser has
  been closed`` — and the logs STILL could not be compared
  line-for-line, because the load-failed branches never called
  ``diagnose_detail_page``: they logged only the outcome plus the
  goto error, without the ``(next_data=..., history_keys=[...],
  ...)`` fields the loaded branch logs. Round 5 logs the same
  diagnostic fields on the failure branches too (a failed load
  now records next_data=False, empty history fields, parsed=0).
  The same re-trial's Leeds run (UNBLOCKER) proved the LOS
  typeahead answers XML, not JSON, when the request carries no
  ``Accept: application/json`` — its response was
  ``application/xhtml+xml`` with a ``<TypeaheadDTO>`` body — so
  the typeahead parser now accepts both JSON and XML (content-type
  first, content sniffing as fallback). That response also
  confirmed plain Leeds as REGION^787, which joins the built-in
  map (13 areas); Leeds City Centre REGION^96885 is a different
  area and stays separate. The warmed LOS retry on that run hit
  the 30-second APIRequestContext timeout; the timeout is now an
  explicit 30000ms on that call and is named as such in the final
  resolution error instead of surfacing as a bare TimeoutError.
  Round 6 (2026-11-28): the build 0.0.6 re-trial ran all three
  mapped cities — London, Leeds, York — 10 rows each, but the
  detail loads died 10/10 on every station with the same
  TargetClosedError as build 0.0.5, so priceHistory is still
  empty everywhere. The same re-trial's York run (UNBLOCKER)
  proved the LOS typeahead path works for an unmapped city: it
  parsed REGION^1498 ("York, North Yorkshire") out of the XML
  answer, so York joins the built-in map (14 areas). Diagnosis
  location, verified against the code this round (not assumed):
  the per-item diagnosis (``diagnose_detail_page`` /
  ``_failed_detail_diagnosis``) is written ONLY to the run log
  via ``_format_detail_log`` — ``normalize_property`` /
  ``enrich_from_detail`` never copy any diagnosis key into the
  dataset row, so the dataset carries no detailOutcome /
  failureClass field; the per-run counts
  (detailsAttempted/Loaded/Failed, ...) live in the run's
  returned summary, not in the rows. No dataset field is added
  for this — the log line plus the summary already answer it.
  The detail loop itself loads sequentially on one shared page
  (no concurrency, no ``asyncio.gather``); ``page.close()`` /
  ``context.close()`` run only in the ``finally`` after the
  whole run, so no code path in this Actor closes the page early
  — the TargetClosedError deaths are a browser/context-level
  problem, not a premature close here. Round 6 adds only a
  non-behavioural diagnostic: a failed detail load now also
  logs whether the browser is still alive
  (``_browser_liveness``: browser_alive / page_closed), so the
  next trial's log can tell a dead browser from a dead page.
  Any browser-rebuild / probe / concurrency fix stays with the
  Zillow-side investigation — not guessed here.
  Round 7 (2026-11-28): the build 0.0.7 re-trial ran all three
  stations at 4GB memory. Memory is NOT the bottleneck — no
  browser died (no ``browser_alive=`` / ``page_closed=`` lines,
  no exit 91, Leeds' search page loaded normally) and the memory
  peaks were 1.0 / 1.1 / 1.7 GB, far below 4GB. But all three
  stations TIMED OUT at 300s with 0 rows in the dataset, and the
  detail failure mode changed: no more TargetClosedError —
  instead ``detail_load_failed (next_data=False, history_keys=[],
  history_lists=0, raw_entries=0, parsed=0) (page not real or
  challenge, keeping list data)`` — and the whole 300s run only
  attempted 2 details (11 log lines total).
  Round 8 (2026-11-28): three code findings, all verified
  against this file, not assumed. (a) The "(page not real or
  challenge)" label is an INFERENCE, not evidence: the detail
  loop discarded the HTTP status and ``saw_challenge`` from
  ``_load_real_page`` and the log line never printed the title
  or HTML length, so the trial log cannot distinguish a
  challenge page from a blank shell or a redirect. What IS
  established: the goto SUCCEEDED (no exception — the exception
  branch would have logged it), content was read, and it had no
  ``__NEXT_DATA__`` after the full 90s poll, on BOTH residential
  and UNBLOCKER — so it is not proxy-group-specific, and it is
  not the browser dying. ``_is_real_page`` for a detail is
  effectively ``__NEXT_DATA__``-only ("propertyCard" never
  occurs on a detail page), which is the right strictness for
  DATA (a real Next.js detail page always embeds
  ``__NEXT_DATA__`` and the parser reads nothing else), so the
  check did not lose data — it mislabelled the outcome. Round 8
  splits the classification (challenge markers -> new
  ``detail_challenge``; loaded-but-no-tag ->
  ``detail_no_next_data``; only goto/exception/timeout stays
  ``detail_load_failed``), adds a detail-specific real-page
  fallback (asking price + property title), and logs the
  evidence (HTTP status, title, HTML length, saw_challenge)
  on every non-real detail line. (b) The "per-detail 60s /
  stage 210s" budgets NEVER EXISTED in this codebase (no such
  constant, no wait_for, no deadline — grep-verified): the real
  bound per detail was ``page.goto`` 90s + the poll loop
  ``poll_seconds`` 90s = ~180s, and the detail loop had no
  stage budget at all, so 2 challenged details at ~150s each
  ate the 300s platform timeout. Round 8 adds both budgets for
  real: ``DETAIL_TIMEOUT_S = 60`` enforced inside
  ``_load_real_page`` by a monotonic deadline (goto timeout and
  each poll wait capped at the remaining budget) plus a hard
  ``asyncio.wait_for`` backstop 10s later for the unbounded
  ``page.content()`` / ``title()`` reads, and
  ``DETAIL_STAGE_BUDGET_S = 210`` for the whole detail stage.
  (c) The 0-row dataset is a push-timing regression, also
  verified in code: ``push`` ran ONLY after the entire detail
  stage (``for item in collected: await push(item)`` after the
  browser block). In rounds 5/6 details failed FAST
  (TargetClosedError at once), so the loop finished and the
  push ran — 10 rows. In round 7 details hung ~150s each, the
  platform killed the run mid-loop, and the push never ran.
  Round 8 streams the push: each item is pushed immediately
  after its detail attempt (or unenriched when the stage
  budget is exhausted), so a kill mid-stage keeps every row
  pushed so far. The list fetch itself is untouched.
  Round 9 (2026-11-28): the build 0.0.8 re-trial (three cities,
  10 rows each, all Succeeded) came back with priceHistory still
  0/30 — and the round-8 evidence suffix NEVER appeared in the
  log. Root cause, verified against this file: the suffix was
  wired only into the challenge branch and the else
  (not-real-page) branch of ``_enrich_details_and_push``, but
  all 10 details per city went through the LOADED branch (the
  summary says "10 loaded"): the pages passed
  ``_is_real_detail_page`` via the price + Rightmove-title
  fallback while ``_extract_next_data`` returned None, so the
  diagnosis outcome was ``detail_no_next_data`` inside the
  loaded branch — the one branch whose log call had no suffix.
  Round 9 appends the suffix to EVERY detail line (loaded,
  challenge, no-next-data, and the timeout/exception branches,
  where it honestly records HTTP None / html_len=0 — no page
  was ever obtained). The suffix also gains
  ``next_data_substring``: whether the literal ``__NEXT_DATA__``
  occurs in the HTML at all — the 0.0.8 log could not say
  whether the tag was present but unparseable or absent
  entirely. Two findings about the page itself, both from the
  trial's own numbers (not guessed): the detail URL form
  ``/properties/<id>`` is correct (it is the ``propertyUrl`` the
  search payload itself ships, probe-verified), and the pages
  were NOT blank shells or hanging challenges — 2–5.5s per
  detail against a 60s budget means ``_is_real_detail_page``
  passed on the first poll read, i.e. each page already carried
  a £ price and a Rightmove/for-sale title within seconds. What
  is still genuinely unknown (the next trial's evidence must
  decide): whether the ``__NEXT_DATA__`` tag is present but
  shaped so the extractor misses it — the regex is now
  attribute-order tolerant (``<script[^>]*id="__NEXT_DATA__"...``)
  as a defensive fix — or the page carries no data tag at all
  (consent / interstitial / "no longer available" shell). The
  TEST_REPORT's round-9 section is the evidence guide: which
  title / html_len / status / substring value means which.
  Round 9 also makes streaming push log-verifiable: one
  ``pushed <id>`` line per pushed row (the 0.0.8 log had only
  the final "Done: 10 listings pushed" line, so streaming was
  unverifiable from the log even though the code already
  streamed). Budgets re-verified this round (constants +
  enforcement + a slow-page test): DETAIL_TIMEOUT_S=60 inside
  ``_load_real_page``, hard backstop +10s in
  ``_enrich_details_and_push``, stage budget 210s with the
  remaining rows pushed unenriched.
  Round 10 (2026-11-28): the build 0.0.9 re-trial (three cities,
  10 rows each, all Succeeded) closed the question round 9 left
  open — the evidence suffix DID appear this time, on every
  detail line: HTTP 200, a real property title, html_len
  400,000–890,000, next_data_substring=false,
  saw_challenge=false. The detail page is a real, large, priced
  listing page that genuinely carries no __NEXT_DATA__ tag at
  all: not a parser miss (the tag literal is absent, not
  unparseable), not a consent page, not a redirect, not an edge
  block. What carries the data instead is still UNKNOWN — no
  real detail HTML exists in any local fixture or report (the
  probe only ever fetched search pages; a datacenter IP gets
  Varnish 403), so no second carrier can be named from local
  evidence and none is guessed into the parser: parsing still
  reads __NEXT_DATA__ only. Round 10 therefore adds diagnosis
  only: when a loaded detail page has no __NEXT_DATA__,
  ``diagnose_detail_page_structure`` logs one
  ``page-structure`` line — script count, JSON-LD @type values,
  the 3 largest inline scripts' length + JSON kind + top-level
  keys, and presence of the markers this codebase already names
  (priceHistory / priceChanges / soldPrice / propertyData) plus
  framework-generic ones (__next_f, application/ld+json) and the
  visible "Added on / Reduced on / Price history" date lines.
  Round 11 compacts that line to at most 300 chars (round 10's
  full script inventory ran to a few KB and the platform
  truncated it mid-line, cutting off the contains evidence) and
  adds detail-page response sniffing (default on, input
  ``sniffDetailResponses``): one ``api-response`` line per JSON
  response the detail load makes (URL host+path + top-level
  keys only) — no body is stored and nothing sniffed feeds the
  parser, so the page-shape verdict stays evidence-only. The
  next trial's structure + api-response lines decide the fork:
  a JSON blob whose top keys include a history-shaped list ->
  parse that carrier; JSON-LD only -> price but no history;
  visible date lines only -> DOM text, no structured history;
  an api-response whose keys carry the listing -> the data
  arrives over API (parse that response next round, named from
  the log, not guessed); none of the above -> the page carries
  no price history and the Actor should go list-only.
Rentals are a different search (different URL, weekly prices) and are
deliberately out of scope for v0.1.0.
"""

from __future__ import annotations

import asyncio
import html
import json
import logging
import os
import re
import time
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import quote, urlencode, urlparse

import requests
from apify import Actor

LOGGER = logging.getLogger("rightmove-property-monitor")

BASE = "https://www.rightmove.co.uk"
SEARCH_PATH = "/property-for-sale/find.html"
# Location typeahead endpoints. The LOS host is the real one: the
# site's own typeahead lives at ``los.rightmove.co.uk/typeahead``
# (``?query=<name>&limit=10&exclude=STREET``), answering JSON shaped
# ``{"matches": [{"type": "REGION", "id": 87490, "displayName": ...}]}``
# — ``locationIdentifier`` is ``f"{type}^{id}"``. It needs
# ``Accept: application/json``; without it the endpoint answers XML
# (``<TypeaheadDTO><matches><matches><id>787</id><type>REGION</type>
# <displayName>Leeds, West Yorkshire</displayName>...``, content-type
# ``application/xhtml+xml`` — observed on the 2026-11-28 UNBLOCKER
# trial). Round 5 parses both: ``_parse_typeahead_body`` routes on
# content-type first, content sniffing second, and the XML entries
# map to the same ``{"type", "id", "displayName"}`` records as the
# JSON ``matches`` list.
# The old ``www.../typeahead/uknostreet/<query>.json`` path is kept
# only as a fallback: on the 2026-11-28 platform trial it answered
# HTTP 2xx with a non-JSON (empty) body, which crashed the run — see
# ``_parse_typeahead_body``.
TYPEAHEAD_LOS_URL = (
    "https://los.rightmove.co.uk/typeahead"
    "?query={query}&limit=10&exclude=STREET"
)
TYPEAHEAD_LEGACY_URL = BASE + "/typeahead/uknostreet/{query}.json"
PAGE_SIZE = 24  # Rightmove search pages carry 24 listings

POLL_SECONDS_DEFAULT = 90
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

NOTIFICATION_TIMEOUT_S = 30
# Playwright APIRequestContext default timeout (ms). Made explicit
# on the warmed LOS retry (round 5): the 2026-11-28 Leeds UNBLOCKER
# trial's warmed retry hit exactly this 30s limit, and the old code
# surfaced it only as a bare TimeoutError — the failure message now
# names it as a 30s timeout.
TYPEAHEAD_API_TIMEOUT_MS = 30000
TELEGRAM_MAX_CHARS = 4096
SLACK_MAX_CHARS = 40000
NOTIFICATION_CHUNK_DELAY_S = 1.0
STATE_STORE_NAME = "rightmove-property-state"

# Detail-page budgets (round 8, 2026-11-28). NEITHER existed before
# this round: the build 0.0.7 trial's "per-detail 60s / stage 210s"
# were assumed, not implemented — the real bound per detail was
# ``page.goto`` 90s + the poll loop (``poll_seconds`` 90s) = ~180s,
# and the detail loop had no stage budget at all, so two challenged
# detail pages at ~150s each ate the whole 300s platform timeout.
# Now each detail load is capped at DETAIL_TIMEOUT_S, enforced
# inside ``_load_real_page`` by a monotonic deadline (the goto
# timeout and every poll wait are capped at the remaining budget),
# with a hard ``asyncio.wait_for`` backstop
# DETAIL_HARD_TIMEOUT_GRACE_S later in ``_enrich_details_and_push``
# covering the unbounded ``page.content()`` / ``title()`` reads;
# and the whole detail stage stops after DETAIL_STAGE_BUDGET_S,
# pushing the remaining items unenriched instead of the run dying
# with 0 rows. Search-page loads keep the old behaviour (goto 90s
# + full poll, no budget) — the search page loaded fine in round 7.
DETAIL_TIMEOUT_S = 60
DETAIL_STAGE_BUDGET_S = 210
DETAIL_HARD_TIMEOUT_GRACE_S = 10

# sortType values as cited in the task brief (6 = newest,
# 10 = price ascending, 11 = price descending). UNVERIFIED against a
# real page — see the module docstring. The values are passed through
# verbatim; sorting is also re-applied client-side where possible.
SORT_TYPES = {"": "", "6": "6", "10": "10", "11": "11"}

# propertyTypes URL values, same verification status as sortType.
PROPERTY_TYPES = {
    "": "",
    "detached": "detached",
    "semi-detached": "semi-detached",
    "terraced": "terraced",
    "flat": "flat",
    "bungalow": "bungalow",
    "land": "land",
    "park-home": "park-home",
}

# Candidate keys for the total-result count inside searchResults.
# resultCount was NOT found on the probe trial page, so every
# plausible sibling name is tried in order. First int wins.
RESULT_COUNT_KEYS = (
    "resultCount",
    "totalResults",
    "resultsCount",
    "count",
    "numberOfProperties",
    "totalCount",
)

# A raw locationIdentifier looks like REGION^87490, POSTCODE^1234567,
# STATION^1234, OUTCODE^... — an uppercase token, a caret, an id.
LOCATION_IDENTIFIER_RE = re.compile(r"^[A-Z]+\^[A-Za-z0-9\-]+$")

# Built-in area name -> locationIdentifier map (round 3, 2026-11-28;
# expanded to 12 areas in round 4, to 13 in round 5, same rule).
# These resolve with NO network call, so they work even when the
# typeahead endpoints 403 (both LOS and legacy did so on the GB
# residential proxy in the 2026-11-28 re-trials). ONLY identifiers
# confirmed from a real measurement go here — do NOT add a city by
# guessing its REGION number:
# * London REGION^87490 — ReefAPI live measurement 2026-08-27, and
#   the Browser Use Rightmove skill field test 2026-10-23.
# * Bristol REGION^219, Camden Town REGION^85262 — same skill field
#   test 2026-10-23 (Bristol -> REGION^219, Camden Town ->
#   REGION^85262).
# * Round 4 (2026-11-28): each value below was read off a real
#   Rightmove search URL surfaced by web search that day, whose
#   page title names exactly that area — e.g.
#   "Commercial properties for sale in Manchester City Centre |
#   Rightmove" -> ...?locationIdentifier=REGION%5E94019... The
#   identifier names the AREA, not the channel: the same REGION id
#   is used across BUY / RENT / commercial search URLs, so a value
#   read off a commercial search page is valid for the for-sale
#   search too. Every value is REGION^<digits>, same format as the
#   three round-3 entries (enforced by a unit test over the map).
#   - Manchester REGION^904 ("Serviced offices or flexible
#     workspaces to rent in Manchester"), Manchester City Centre
#     REGION^94019 ("Commercial properties for sale in Manchester
#     City Centre"), Birmingham REGION^162 ("Commercial properties
#     for sale in Birmingham"), Edinburgh REGION^475 ("Offices to
#     rent in Edinburgh"), Glasgow REGION^550 ("Commercial
#     properties for sale in Glasgow"), Glasgow City Centre
#     REGION^93616 ("Commercial properties to rent in Glasgow City
#     Centre"), Leeds City Centre REGION^96885 ("Commercial
#     properties to rent in Leeds City Centre"), Liverpool
#     REGION^813 ("Warehouses for sale in Liverpool"), Liverpool
#     City Centre REGION^94022 ("Commercial properties for sale in
#     Liverpool City Centre").
#   - Round 5 (2026-11-28): plain "Leeds" REGION^787 — the Leeds
#     UNBLOCKER trial's LOS typeahead response came back as XML
#     (content-type application/xhtml+xml):
#     <TypeaheadDTO><matches><matches><id>787</id><type>REGION</type>
#     <displayName>Leeds, West Yorkshire</displayName>... so the
#     city value is confirmed from a real LOS response, not a search
#     URL. Leeds (REGION^787) and Leeds City Centre (REGION^96885)
#     are DIFFERENT areas — both stay in the map, never merged.
#   - Round 6 (2026-11-28): plain "York" REGION^1498 — the York
#     UNBLOCKER trial's LOS typeahead response (same XML shape)
#     parsed to <id>1498</id><type>REGION</type><displayName>York,
#     North Yorkshire</displayName>, so the city value is confirmed
#     from a real LOS response, not a search URL. York is the
#     14th map entry.
#   Deliberately NOT added: "Edinburgh, City Of"
#   (REGION^61464 — that is the council-area region, a different
#   area from the city page's REGION^475). Keys are the normalised
#   query (see _normalize_typeahead_query, lower-cased).
KNOWN_LOCATION_IDENTIFIERS = {
    "london": "REGION^87490",
    "bristol": "REGION^219",
    "camden town": "REGION^85262",
    "manchester": "REGION^904",
    "manchester city centre": "REGION^94019",
    "birmingham": "REGION^162",
    "edinburgh": "REGION^475",
    "glasgow": "REGION^550",
    "glasgow city centre": "REGION^93616",
    "leeds": "REGION^787",
    "leeds city centre": "REGION^96885",
    "liverpool": "REGION^813",
    "liverpool city centre": "REGION^94022",
    "york": "REGION^1498",
}

GBP_RE = re.compile(r"[\d,]+")


# ---------------------------------------------------------------------------
# Proxy / browser launch (copied from the verified probe, unchanged)
# ---------------------------------------------------------------------------

def apply_proxy_defaults(proxy_cfg: dict) -> dict:
    """Fill in the proxy defaults the Console schema provides.

    Default is Apify Proxy, RESIDENTIAL group, GB exit (Rightmove is
    a UK site; GB residential exit is the natural match). Unblocker
    group is never pinned to a country (it manages the exit identity
    itself). A caller-supplied value is never replaced.
    """
    if "useApifyProxy" not in proxy_cfg:
        proxy_cfg["useApifyProxy"] = True
    if proxy_cfg.get("useApifyProxy", True) and not proxy_cfg.get("proxyUrls"):
        proxy_cfg.setdefault("apifyProxyGroups", ["RESIDENTIAL"])
        groups = [str(g).upper() for g in (proxy_cfg.get("apifyProxyGroups") or [])]
        if "UNBLOCKER" not in groups:
            proxy_cfg.setdefault("apifyProxyCountry", "GB")
    return proxy_cfg


def _is_unblocker_proxy(proxy: str | None) -> bool:
    """True when a proxy URL's username names the UNBLOCKER group."""
    if not proxy:
        return False
    parsed = urlparse(proxy)
    username = (parsed.username or "").upper()
    return "UNBLOCKER" in username


def _camoufox_launch_kwargs(proxy: str | None) -> dict:
    """Boat24 launch kwargs: virtual headless, geoip, humanize, no
    canvas noise. geoip is False on Unblocker (its TLS-terminating
    proxy re-signs with its own CA, so the launch-time geo-IP check
    dies with SSLError and the browser never starts)."""
    launch_kwargs: dict = {
        "headless": "virtual",
        "geoip": not _is_unblocker_proxy(proxy),
        "humanize": True,
        "canvas_noise": False,
    }
    if proxy:
        parsed = urlparse(proxy)
        server = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
        launch_kwargs["proxy"] = {"server": server}
        if parsed.username:
            launch_kwargs["proxy"]["username"] = parsed.username
        if parsed.password:
            launch_kwargs["proxy"]["password"] = parsed.password
    return launch_kwargs


def _challenge_present(html_text: str, title: str | None) -> bool:
    """Challenge/captcha markers in the final page (case-insensitive).

    Rightmove's edge refusal carries no vendor fingerprint, so the
    marker set is the generic one plus its own error code:
    "error 54113" (Varnish 403 page seen in the 2026-11-27 probe).
    """
    low = html_text.lower()
    keys = ["just a moment", "attention required", "access denied",
            "captcha", "please verify", "error 54113",
            # Round 8: generic bot-check-interstitial markers
            # (Cloudflare / DataDome style). These only affect the
            # challenge LABEL, never the data: a real listing page
            # never carries them in its own copy.
            "checking your browser", "verify you are human",
            "unusual traffic"]
    if any(k in low for k in keys):
        return True
    # Round 8: the title carries the same markers (a challenge
    # page's title is often the only signal — e.g. "Verify you
    # are a human" with a JS-rendered body).
    return any(k in (title or "").lower() for k in keys)


async def _open_page(browser, proxy: str | None):
    """Open a page on the browser (or a fresh context for Unblocker).

    Returns (page, context_or_None); the caller closes the context.
    On the Unblocker tier pages load on a context that ignores HTTPS
    errors (Firefox rejects the Unblocker's re-signed certificate
    with SEC_ERROR_UNKNOWN_ISSUER otherwise).
    """
    if _is_unblocker_proxy(proxy):
        try:
            context = await browser.new_context(ignore_https_errors=True)
            return await context.new_page(), context
        except Exception:
            pass
    return await browser.new_page(), None


async def resolve_proxy_configuration(proxy_cfg: dict):
    """Return the Apify ProxyConfiguration for the run, or None.

    Only Apify Proxy mode returns a configuration: custom
    ``proxyUrls`` bypass the SDK and ``useApifyProxy`` false means
    no proxy. Locally there is no Apify Proxy — the SDK call then
    raises and we simply continue without a proxy instead of failing.
    """
    if proxy_cfg.get("proxyUrls"):
        return None
    if not proxy_cfg.get("useApifyProxy", True):
        return None
    try:
        return await Actor.create_proxy_configuration(
            actor_proxy_input=proxy_cfg
        )
    except Exception as exc:  # noqa: BLE001 - no proxy locally is fine
        Actor.log.info("Apify Proxy unavailable, continuing without proxy: %s", exc)
        return None


async def resolve_attempt_proxy_url(proxy_configuration, session_id: str | None = None):
    """Apify Proxy URL for one attempt, pinned to a session."""
    try:
        return await proxy_configuration.new_url(
            session_id=session_id or uuid.uuid4().hex
        )
    except Exception as exc:  # noqa: BLE001 - a failed resolve must not kill the run
        Actor.log.info("Apify Proxy URL unavailable for this attempt: %s", exc)
        try:
            return await proxy_configuration.new_url()
        except Exception as exc2:  # noqa: BLE001 - no proxy at all then
            Actor.log.info("Apify Proxy URL unavailable without session too: %s", exc2)
            return None


# ---------------------------------------------------------------------------
# __NEXT_DATA__ parsing (probe code, extended from counts to records)
# ---------------------------------------------------------------------------

_NEXT_DATA_RE = re.compile(
    r'<script[^>]*\bid="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S
)


def _extract_next_data(html_text: str):
    """Parsed __NEXT_DATA__ JSON dict, or None."""
    match = _NEXT_DATA_RE.search(html_text)
    if not match:
        return None
    try:
        data = json.loads(match.group(1))
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _search_results_in_next_data(data):
    """The searchResults dict inside parsed __NEXT_DATA__, or None."""
    if not isinstance(data, dict):
        return None
    node = data.get("props", {})
    if isinstance(node, dict):
        node = node.get("pageProps", {})
    if isinstance(node, dict):
        node = node.get("searchResults", {})
    return node if isinstance(node, dict) else None


def _find_properties_lists(data) -> list:
    """Every ``"properties"`` list in the parsed __NEXT_DATA__.

    Primary path is ``props.pageProps.searchResults.properties``;
    the recursive walk guards against Rightmove renaming the wrapper
    while keeping the array.
    """
    found: list = []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "properties" and isinstance(value, list):
                    found.append(value)
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    return found


def find_result_count(search_results) -> int | None:
    """Total-result count from searchResults, or None.

    ``resultCount`` was NOT found on the probe trial page
    (``next_data_result_count`` came back null), so every plausible
    sibling key is tried in order; the first real int wins. A bool is
    never a count. None means "unknown — paginate until a short
    page", not "zero results".
    """
    if not isinstance(search_results, dict):
        return None
    for key in RESULT_COUNT_KEYS:
        value = search_results.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def extract_search_listings(html_text: str) -> tuple[list[dict], int | None, bool]:
    """(raw property dicts, result_count_or_None, next_data_parse_ok).

    Returns ([], None, False) when __NEXT_DATA__ is missing or does
    not parse. An empty properties list with a parsed tag is a real
    zero-result search, not an error (parse_ok True, [] returned).
    """
    data = _extract_next_data(html_text)
    if data is None:
        return [], None, False
    search_results = _search_results_in_next_data(data)
    result_count = find_result_count(search_results)
    properties = None
    if search_results is not None:
        properties = search_results.get("properties")
    if isinstance(properties, list):
        return [p for p in properties if isinstance(p, dict)], result_count, True
    for candidate in _find_properties_lists(data):
        if candidate and all(isinstance(x, dict) for x in candidate):
            return list(candidate), result_count, True
    return [], result_count, True


def _is_real_page(html_text: str, title: str | None) -> bool:
    """Real-data signal: __NEXT_DATA__ present, or propertyCard markup."""
    return "__NEXT_DATA__" in html_text or "propertyCard" in html_text


_DETAIL_PRICE_RE = re.compile(r"£\s?[\d,]{4,}")


def _is_real_detail_page(html_text: str, title: str | None) -> bool:
    """Real-detail-page signal (round 8).

    Primary: ``__NEXT_DATA__`` — a real Rightmove detail page is
    a Next.js page and always embeds it (same as the search page,
    probe-verified). Fallback: an asking price (``£...``) plus a
    property title — covers a detail page served without its data
    tag (shape change), which the strict check would mislabel a
    challenge. A challenge / blank / interstitial page shows
    neither a price nor a property title. This only changes the
    CLASSIFICATION (loaded vs challenge): a page without
    ``__NEXT_DATA__`` still yields no priceHistory, because the
    parser reads ``__NEXT_DATA__`` only — it is diagnosed as
    ``detail_no_next_data``, not silently dropped.
    """
    if "__NEXT_DATA__" in (html_text or ""):
        return True
    if not _DETAIL_PRICE_RE.search(html_text or ""):
        return False
    low_title = (title or "").lower()
    return "rightmove" in low_title or "for sale" in low_title


# ---------------------------------------------------------------------------
# Price parsing
# ---------------------------------------------------------------------------

def parse_gbp_amount(raw) -> int | None:
    """'£550,000' / '550000' / 550000 -> 550000. 'POA' / None -> None.

    Rightmove shows sale prices with a comma thousands separator
    (``£550,000``); the separator is stripped, never read as a
    decimal point. 'Price on application' / 'POA' / 'Guide price'
    text with no digits returns None.
    """
    if raw is None:
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return int(raw)
    text = str(raw)
    match = GBP_RE.search(text)
    if not match:
        return None
    try:
        return int(match.group(0).replace(",", ""))
    except ValueError:
        return None


def price_of_listing(raw: dict) -> tuple[int | None, str | None]:
    """(amount, display_text) from a search-result property dict.

    Rightmove ships ``price: {"amount": 550000, "displayPrices":
    [{"displayPrice": "£550,000", ...}]}``; older/flatter shapes may
    carry ``price`` as a bare number or a ``"£..."`` string, or a
    top-level ``displayPrice``. Amount wins; display text is the
    site's own string when present, else a rebuilt ``£550,000``.
    """
    price = raw.get("price")
    amount = None
    display = None
    if isinstance(price, dict):
        amount = parse_gbp_amount(price.get("amount"))
        display_prices = price.get("displayPrices") or []
        if display_prices and isinstance(display_prices[0], dict):
            display = display_prices[0].get("displayPrice")
        if display is None:
            display = price.get("displayPrice")
    elif price is not None:
        amount = parse_gbp_amount(price)
        display = str(price) if isinstance(price, str) else None
    if amount is None:
        amount = parse_gbp_amount(raw.get("displayPrice"))
    if display is None:
        display = raw.get("displayPrice")
    if amount is not None and display is None:
        display = f"£{amount:,}"
    return amount, display


def _first_int(*values) -> int | None:
    for value in values:
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return int(value)
        if isinstance(value, str) and value.strip().isdigit():
            return int(value.strip())
    return None


def _first_str(*values) -> str | None:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _nested_get(node, *path):
    """node[a][b][c] with dict/list tolerance; None when absent."""
    cur = node
    for key in path:
        if isinstance(cur, dict):
            cur = cur.get(key)
        elif isinstance(cur, list) and isinstance(key, int) and 0 <= key < len(cur):
            cur = cur[key]
        else:
            return None
        if cur is None:
            return None
    return cur


# ---------------------------------------------------------------------------
# Listing normalisation (field order is the output contract)
# ---------------------------------------------------------------------------

def normalize_property(raw: dict, search_url: str | None = None) -> dict:
    """Map one __NEXT_DATA__ property object to the output record.

    Field order (workflow stage 1: identifiers -> price -> house ->
    links -> transaction background; paired fields stay together):
    id, title, price, currency, originalPrice, propertyType,
    bedrooms, bathrooms, sizeSqft, tenure, location, listingUrl,
    imageUrl, images, priceHistory, soldPrice, description, scrapedAt.

    ``title`` is the display address — that is what Rightmove shows
    as the card heading; there is no separate title field on the site.
    ``originalPrice`` / ``priceHistory`` / ``soldPrice`` /
    ``description`` / ``tenure`` / ``sizeSqft`` are list-level None /
    [] unless the search payload already carries them; ``fetchDetails``
    fills them from the detail page (see ``enrich_from_detail``).
    ``currency`` is always GBP: this Actor covers UK for-sale only.
    """
    prop_id = raw.get("id")
    listing_id = str(prop_id) if prop_id is not None else ""
    price, _display = price_of_listing(raw)
    address = _first_str(
        raw.get("displayAddress"), raw.get("address"), raw.get("display_address")
    )
    property_url = _first_str(raw.get("propertyUrl"), raw.get("property_url"))
    listing_url = None
    if property_url:
        listing_url = property_url if property_url.startswith("http") else BASE + property_url
    elif listing_id:
        listing_url = f"{BASE}/properties/{listing_id}"
    images = _image_urls(raw)
    history = normalize_price_history(
        raw.get("priceHistory") or raw.get("priceChanges") or []
    )
    original = original_price_from_history(history, price)
    return {
        "id": listing_id,
        "title": address,
        "price": price,
        "currency": "GBP",
        "originalPrice": original,
        "propertyType": _first_str(
            raw.get("propertyType"), raw.get("propertySubType")
        ),
        "bedrooms": _first_int(raw.get("bedrooms"), raw.get("bedroomCount")),
        "bathrooms": _first_int(raw.get("bathrooms"), raw.get("bathroomCount")),
        "sizeSqft": _size_sqft(raw),
        "tenure": _first_str(
            raw.get("tenure"),
            _nested_get(raw, "tenure", "tenureType"),
        ),
        "location": address,
        "listingUrl": listing_url,
        "imageUrl": images[0] if images else None,
        "images": images,
        "priceHistory": history,
        "soldPrice": parse_gbp_amount(
            raw.get("soldPrice")
            or _nested_get(raw, "soldPrice", "amount")
        ),
        "description": _first_str(raw.get("summary"), raw.get("description")),
        "scrapedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


def _image_urls(raw: dict) -> list[str]:
    """Image URLs from the listing object, in site order, de-duplicated.

    Rightmove ships ``images: [{"srcUrl": ...}]``; a flat
    ``imageUrl`` / ``mainImageSrc`` string is the fallback.
    """
    urls: list[str] = []
    images = raw.get("images")
    if isinstance(images, list):
        for img in images:
            if isinstance(img, dict):
                url = _first_str(img.get("srcUrl"), img.get("url"), img.get("src"))
            elif isinstance(img, str):
                url = img.strip() or None
            else:
                url = None
            if url and url not in urls:
                urls.append(url)
    for key in ("imageUrl", "mainImageSrc", "thumbnailUrl"):
        url = _first_str(raw.get(key))
        if url and url not in urls:
            urls.append(url)
    return urls


def _size_sqft(raw: dict) -> int | None:
    """Floor area in sq ft, or None.

    Candidate keys (detail-page shape unverified — see module
    docstring): ``size`` dict with minimumSize/maximumSize,
    ``floorArea`` / ``sizeSqft`` / ``areaSqFt``. Prefers the largest
    stated size when a range is given.
    """
    size = raw.get("size")
    if isinstance(size, dict):
        value = _first_int(
            size.get("maximumSize"), size.get("maxSize"),
            size.get("minimumSize"), size.get("minSize"),
            size.get("size"), size.get("area"),
        )
        if value is not None:
            return value
    return _first_int(
        raw.get("sizeSqft"), raw.get("floorArea"), raw.get("areaSqFt"),
        raw.get("size"),
    )


def normalize_price_history(raw) -> list[dict]:
    """Price-change history -> [{"date", "price", "label"}].

    Accepts a list of dicts (each with some date + some price key) or
    a dict wrapping such a list under ``history`` / ``changes`` /
    ``entries``. Entries without a parseable price are dropped;
    entries without a date keep date None. Unknown keys are ignored —
    history entries are non-fixed per listing.
    """
    entries: list = []
    if isinstance(raw, list):
        entries = raw
    elif isinstance(raw, dict):
        for key in ("history", "changes", "entries", "priceHistory"):
            if isinstance(raw.get(key), list):
                entries = raw[key]
                break
    out: list[dict] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        price = parse_gbp_amount(
            entry.get("price") or entry.get("amount")
            or entry.get("newPrice") or entry.get("value")
            or entry.get("displayPrice")
        )
        if price is None:
            continue
        date = _first_str(
            entry.get("date"), entry.get("changedDate"),
            entry.get("dateChanged"), entry.get("priceChangeDate"),
            entry.get("effectiveDate"), entry.get("timestamp"),
        )
        label = _first_str(
            entry.get("label"), entry.get("changeType"),
            entry.get("description"), entry.get("type"),
        )
        out.append({"date": date, "price": price, "label": label})
    return out


def original_price_from_history(history: list[dict], current_price: int | None) -> int | None:
    """First listed price when the price has dropped, else None.

    The earliest history entry is the first asking price; if it is
    above the current price the listing has been reduced and the
    earliest price is the originalPrice. Without history (or without
    a drop) there is nothing to report — None, not the current price.
    """
    if not history:
        return None
    first = history[0].get("price")
    if first is None:
        return None
    if current_price is not None and first > current_price:
        return first
    return None


def dedupe_items(items: list[dict]) -> list[dict]:
    """De-duplicate by id, keeping the first occurrence.

    The probe trial counted 25 listings on a 24-per-page search page
    — most likely one promoted / featured listing. De-dup by id means
    a promoted repeat is never reported as a new property; an id-less
    record (should not happen) is kept, since dropping it would hide
    a real listing.
    """
    seen: set[str] = set()
    out: list[dict] = []
    for item in items:
        item_id = item.get("id")
        if item_id in (None, ""):
            out.append(item)
            continue
        if item_id in seen:
            continue
        seen.add(item_id)
        out.append(item)
    return out


def passes_filters(item: dict, actor_input: dict) -> bool:
    """Client-side filters, applied AFTER fetching (workflow stage 2).

    Server-side URL parameters are a hint only (their exact names are
    unverified — see module docstring), so the Actor re-checks price,
    bedrooms and property type on the parsed record. ``maxItems``
    counts AFTER this filtering. Listings with no price are kept when
    a price bound is set (a missing price is not proof it is out of
    range); listings with no bedroom count are kept when a bedroom
    minimum is set, for the same reason.
    """
    price = item.get("price")
    if price is not None:
        if actor_input.get("priceMin") is not None and price < actor_input["priceMin"]:
            return False
        if actor_input.get("priceMax") is not None and price > actor_input["priceMax"]:
            return False
    bedrooms = item.get("bedrooms")
    if bedrooms is not None and actor_input.get("bedroomsMin") is not None:
        if bedrooms < actor_input["bedroomsMin"]:
            return False
    wanted_type = (actor_input.get("propertyType") or "").strip().lower()
    if wanted_type:
        got_type = (item.get("propertyType") or "").strip().lower()
        if got_type and got_type != wanted_type:
            return False
    return True


# ---------------------------------------------------------------------------
# Search URL + location resolution
# ---------------------------------------------------------------------------

def is_location_identifier(value: str | None) -> bool:
    """True when the value already is a Rightmove locationIdentifier
    (``REGION^87490``, ``POSTCODE^1234567``, ...)."""
    if not value:
        return False
    return bool(LOCATION_IDENTIFIER_RE.match(value.strip()))


def lookup_known_location_identifier(location: str | None) -> str | None:
    """Built-in map hit for a typed area name, or None.

    The lookup key is the typeahead-normalised query, lower-cased
    ("London" / "  LONDON " / "London!" all hit "london"). Only the
    identifiers in KNOWN_LOCATION_IDENTIFIERS — each confirmed from
    a real measurement, see the map's comment — are ever returned.
    """
    if not location:
        return None
    key = _normalize_typeahead_query(location).lower()
    return KNOWN_LOCATION_IDENTIFIERS.get(key)


def build_search_url(location_identifier: str, actor_input: dict, index: int = 0) -> str:
    """Search-page URL for one page of results.

    ``index`` is the zero-based offset in listings (0, 24, 48, ...);
    Rightmove pages carry 24 listings. ``propertyTypes``,
    ``minBedrooms``, ``minPrice`` / ``maxPrice`` and ``sortType``
    parameter names are plausible from Rightmove's public search URLs
    but UNVERIFIED — the trial must check the URL the site emits.
    Client-side filtering (``passes_filters``) is authoritative, so a
    wrong server parameter cannot corrupt the output.
    """
    params: dict = {
        "locationIdentifier": location_identifier,
        "propertyTypes": PROPERTY_TYPES.get(
            (actor_input.get("propertyType") or "").strip().lower(), ""
        ),
        "includeSSTC": "false",
    }
    if actor_input.get("bedroomsMin") is not None:
        params["minBedrooms"] = str(actor_input["bedroomsMin"])
    if actor_input.get("priceMin") is not None:
        params["minPrice"] = str(actor_input["priceMin"])
    if actor_input.get("priceMax") is not None:
        params["maxPrice"] = str(actor_input["priceMax"])
    sort_by = str(actor_input.get("sortBy") or "")
    if sort_by in SORT_TYPES and SORT_TYPES[sort_by]:
        params["sortType"] = SORT_TYPES[sort_by]
    params["index"] = str(index)
    return BASE + SEARCH_PATH + "?" + urlencode(params)


def parse_typeahead_payload(data) -> list[dict]:
    """Typeahead JSON -> [{"locationIdentifier", "displayName"}].

    Shapes accepted, in order:

    * the LOS endpoint's ``{"matches": [{"type", "id", ...}]}`` —
      the identifier is composed as ``f"{type}^{id}"``;
    * a bare list of suggestions, or a dict wrapping the list under
      ``suggestions`` / ``results`` / ``data`` — entries carrying a
      ``locationIdentifier`` directly (the legacy www endpoint's
      shape, and the shape the round-1 tests used).

    Entries without an identifier (no ``locationIdentifier`` and no
    usable ``type`` + ``id`` pair) are dropped.
    """
    items: list = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        for key in ("matches", "suggestions", "results", "data"):
            if isinstance(data.get(key), list):
                items = data[key]
                break
    out: list[dict] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        identifier = entry.get("locationIdentifier")
        if not identifier:
            entry_type = entry.get("type")
            entry_id = entry.get("id")
            if entry_type and entry_id is not None:
                identifier = f"{entry_type}^{entry_id}"
        if not identifier:
            continue
        out.append({
            "locationIdentifier": str(identifier),
            "displayName": _first_str(
                entry.get("displayName"), entry.get("name"),
                entry.get("text"),
            ),
        })
    return out


def _normalize_typeahead_query(location: str) -> str:
    """Query string for the LOS typeahead endpoint.

    Punctuation breaks the endpoint (HTTP 400), so punctuation is
    replaced with spaces and whitespace is collapsed — the same
    normalisation the Browser Use Rightmove skill applies.
    """
    return " ".join(re.sub(r"[^\w\s]", " ", location or "").split())


class _TypeaheadFailure(Exception):
    """One typeahead path failed (transport or unparseable payload).

    Deliberately NOT a ValueError: the old code let
    ``json.JSONDecodeError`` (a ValueError subclass) escape through
    ``except ValueError: raise``, which skipped the fallback paths
    and crashed the run. A _TypeaheadFailure is recorded against its
    path and resolution moves on to the next path.
    """


def _local_tag(tag: str) -> str:
    """Element tag without any XML namespace prefix."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _parse_typeahead_xml(body: str, *, source: str, status, content_type) -> list[dict]:
    """LOS TypeaheadDTO XML -> suggestion list (same shape as JSON).

    The LOS endpoint answers XML when the request carries no
    ``Accept: application/json`` — observed 2026-11-28 on the Leeds
    UNBLOCKER trial (content-type ``application/xhtml+xml``)::

        <TypeaheadDTO><matches><matches><id>787</id><type>REGION</type>
        <displayName>Leeds, West Yorkshire</displayName>...

    Each inner ``<matches>`` (or ``<match>``) entry carrying
    ``<id>`` + ``<type>`` maps to the same ``{"type", "id",
    "displayName"}`` record the JSON ``matches`` list carries, so
    ``parse_typeahead_payload`` handles both shapes identically.
    The outer ``<matches>`` container has no ``<id>`` child and is
    skipped. Raises _TypeaheadFailure (never a raw ParseError) on
    malformed XML, or on well-formed XML whose root is not a
    TypeaheadDTO — an HTML error page, for example, stays the old
    "non-JSON body" failure.
    """
    snippet = body.strip()[:120].replace("\n", " ")
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise _TypeaheadFailure(
            f"{source}: HTTP {status} returned a non-JSON body "
            f"(content-type: {content_type or 'unknown'}): invalid XML "
            f"({exc}); body starts: {snippet!r}"
        ) from exc
    if _local_tag(root.tag) != "TypeaheadDTO":
        raise _TypeaheadFailure(
            f"{source}: HTTP {status} returned a non-JSON body "
            f"(content-type: {content_type or 'unknown'}): XML parsed "
            f"but root is <{_local_tag(root.tag)}>, not <TypeaheadDTO>; "
            f"body starts: {snippet!r}"
        )
    records: list[dict] = []
    for element in root.iter():
        if _local_tag(element.tag) not in ("matches", "match"):
            continue
        children = {
            _local_tag(child.tag): (child.text or "").strip()
            for child in element
        }
        if not children.get("id") or not children.get("type"):
            continue  # the outer <matches> container, not an entry
        records.append({
            "type": children["type"],
            "id": children["id"],
            "displayName": children.get("displayName") or "",
        })
    return parse_typeahead_payload({"matches": records})


def _looks_like_typeahead_xml(body: str, content_type) -> bool:
    """True when a typeahead body should be parsed as TypeaheadDTO XML.

    Content-type first (``application/xhtml+xml`` or any ``*xml*``),
    content sniffing second — the LOS endpoint's XML carries the
    ``<TypeaheadDTO`` / ``<matches`` markers even when the
    content-type lies and claims JSON. A plain HTML error page has
    neither marker and stays on the JSON path (where it fails as
    before with the "non-JSON body" error).
    """
    if content_type and "xml" in str(content_type).lower():
        return True
    return "<TypeaheadDTO" in body or "<matches" in body


def _parse_typeahead_body(body, *, source: str, status, content_type) -> list[dict]:
    """Validate a typeahead response body, then parse it.

    Raises _TypeaheadFailure (never a raw JSONDecodeError) naming
    the path, HTTP status, Content-Type and the start of the body,
    so a 2xx-with-empty-body / XML / HTML answer is diagnosable
    instead of ``JSONDecodeError: Expecting value: line 1 column 1``.
    Returns the suggestion list (possibly empty — a valid but empty
    result is the caller's "no match" case, not a failure).
    JSON and LOS TypeaheadDTO XML are both accepted (round 5).
    """
    snippet = ""
    if isinstance(body, str):
        snippet = body.strip()[:120].replace("\n", " ")
    if not isinstance(body, str) or not body.strip():
        raise _TypeaheadFailure(
            f"{source}: HTTP {status} returned an empty body "
            f"(content-type: {content_type or 'unknown'}) — no JSON to parse"
        )
    if _looks_like_typeahead_xml(body, content_type):
        return _parse_typeahead_xml(
            body, source=source, status=status, content_type=content_type)
    if body.lstrip().startswith("<"):
        raise _TypeaheadFailure(
            f"{source}: HTTP {status} returned a non-JSON body "
            f"(content-type: {content_type or 'unknown'}): {snippet!r}"
        )
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        raise _TypeaheadFailure(
            f"{source}: HTTP {status} returned invalid JSON ({exc}); "
            f"body starts: {snippet!r}"
        ) from exc
    return parse_typeahead_payload(data)


def pick_typeahead_suggestion(suggestions: list[dict], query: str) -> dict | None:
    """Best suggestion for a typed area name, or None.

    1. exact displayName match (case-insensitive);
    2. displayName that starts with the query (e.g. "London" ->
       "London, Greater London");
    3. first suggestion whose displayName contains the query;
    4. first suggestion at all (the endpoint already ranks by
       relevance — a wrong first hit is still better than failing,
       and the caller logs the displayName it picked).
    """
    if not suggestions:
        return None
    q = (query or "").strip().lower()
    for sug in suggestions:
        if (sug.get("displayName") or "").strip().lower() == q:
            return sug
    for sug in suggestions:
        if (sug.get("displayName") or "").strip().lower().startswith(q):
            return sug
    for sug in suggestions:
        if q and q in (sug.get("displayName") or "").lower():
            return sug
    return suggestions[0]


def _pick_typeahead_suggestion(suggestions: list[dict], location: str) -> dict | None:
    """Best suggestion for a typed area name, or None when the list
    is empty. (Thin wrapper so the resolver reads as pick-after-parse.)
    """
    return pick_typeahead_suggestion(suggestions, location)


async def resolve_location_identifier(page, location: str, location_identifier: str | None) -> str:
    """Area name -> Rightmove locationIdentifier.

    ``locationIdentifier`` input wins when given (the escape hatch
    when typeahead fails). A ``location`` that already looks like an
    identifier (``REGION^87490``) is used as-is. A ``location`` in
    the built-in map (13 areas — London, Bristol, Camden Town,
    Manchester, Manchester City Centre, Birmingham, Edinburgh,
    Glasgow, Glasgow City Centre, Leeds, Leeds City Centre,
    Liverpool, Liverpool City Centre; each confirmed from a real
    measurement or a real Rightmove search URL, see
    ``KNOWN_LOCATION_IDENTIFIERS``) resolves with no network
    call at all. Otherwise the Rightmove typeahead endpoint is
    queried in up to four ways, in order — a failure on one path
    is recorded and resolution moves on to the next, it never
    crashes the run:

    1. Playwright's APIRequestContext (``page.context.request``)
       against the LOS endpoint
       (``los.rightmove.co.uk/typeahead?query=...&limit=10&exclude=STREET``)
       — a plain HTTP request, not an in-page fetch, so it is not
       subject to CORS and it runs through the run's proxy. This is
       the primary path.
    2. Same APIRequestContext against the legacy www endpoint
       (``/typeahead/uknostreet/<query>.json``) — kept as a
       fallback only; on the 2026-11-28 trial it answered 2xx with
       an empty body, so its payload is validated before parsing
       like every other path's.
    3. Same-origin in-page fetch of the legacy endpoint: navigate
       to rightmove.co.uk first, then ``fetch()`` from the page.
       (Fetching from the fresh page's about:blank URL fails CORS
       on every run — that is what killed the pre-round-1 trial.)
    4. Warmed LOS retry (round 3, DISPROVEN in round 4): path 3
       already navigated to the homepage, so the browser context
       now holds whatever session cookies Rightmove sets — retry
       the LOS endpoint through the APIRequestContext once with
       those cookies in place. This was the one combination the
       2026-11-28 build 0.0.3 re-trial never tried, so round 3
       shipped it as a hypothesis. The build 0.0.4 Manchester
       re-trial then tried it and it 403s too: the residential LOS
       403 is exit-IP reputation at the edge, NOT session-gating.
       The path stays in the chain — one cheap request, harmless
       if the edge ever changes — but nothing depends on it: an
       unmapped city that reaches this path will almost certainly
       fail here too, and the error tells the buyer to pass
       ``locationIdentifier`` directly or re-run with the UNBLOCKER
       proxy group instead of hoping for a retry.

    Every path sends ``Accept: application/json`` — the LOS
    endpoint answers XML without it — and the response is checked
    (HTTP status, Content-Type, empty / ``<``-leading body) before
    ``json.loads`` is ever called.

    Raises ValueError with a usable hint when nothing resolves — the
    run must fail loudly here, not silently search the wrong area.
    """
    if location_identifier and location_identifier.strip():
        return location_identifier.strip()
    location = (location or "").strip()
    if not location:
        raise ValueError(
            "Give location (area name, e.g. 'London') or locationIdentifier "
            "(e.g. 'REGION^87490')."
        )
    if is_location_identifier(location):
        return location
    known = lookup_known_location_identifier(location)
    if known is not None:
        Actor.log.info(
            "Area '%s' resolved to %s via built-in map (no typeahead call)",
            location, known,
        )
        return known
    query = _normalize_typeahead_query(location)
    los_url = TYPEAHEAD_LOS_URL.format(query=quote(query))
    legacy_url = TYPEAHEAD_LEGACY_URL.format(query=quote(location))
    errors: list[str] = []
    no_match_sources: list[str] = []

    def _try_pick(suggestions: list[dict], source: str) -> str | None:
        picked = _pick_typeahead_suggestion(suggestions, location)
        if picked is None:
            no_match_sources.append(source)
            return None
        Actor.log.info(
            "Area '%s' resolved to %s (%s) via %s",
            location, picked["locationIdentifier"],
            picked.get("displayName"), source,
        )
        return picked["locationIdentifier"]

    api_headers = {
        "Accept": "application/json",
        "Accept-Language": "en-GB,en;q=0.9",
        "Referer": BASE + "/",
        "User-Agent": BROWSER_UA,
    }
    api_request = getattr(getattr(page, "context", None), "request", None)
    if api_request is not None:
        for url, source in (
            (los_url, "API request (los.rightmove.co.uk typeahead)"),
            (legacy_url, "API request (legacy www typeahead)"),
        ):
            try:
                response = await api_request.get(url, headers=api_headers)
                if not response.ok:
                    errors.append(f"{source}: typeahead HTTP {response.status}")
                    continue
                headers = getattr(response, "headers", None) or {}
                content_type = headers.get("content-type") or headers.get("Content-Type")
                suggestions = _parse_typeahead_body(
                    await response.text(),
                    source=source, status=response.status,
                    content_type=content_type,
                )
                resolved = _try_pick(suggestions, source)
                if resolved is not None:
                    return resolved
            except _TypeaheadFailure as exc:
                errors.append(str(exc))
            except Exception as exc:  # noqa: BLE001 - fall through to next path
                errors.append(f"{source}: {type(exc).__name__}: {exc}")

    # Path 3: same-origin fetch after navigating to the site. Only
    # reached when the API paths are unavailable or failed; the page
    # is re-navigated to the search URL right after resolution anyway.
    # The in-page script returns status + text so a bad payload can
    # be diagnosed here exactly like on the API paths.
    try:
        await page.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
        result = await page.evaluate(
            """async (url) => {
                const r = await fetch(url, {headers: {'Accept': 'application/json'}});
                return {status: r.status, text: await r.text()};
            }""",
            legacy_url,
        )
        if isinstance(result, dict):
            status, payload = result.get("status"), result.get("text")
        else:  # tolerate a bare-text return (older fakes / callers)
            status, payload = None, result
        source = "same-origin fetch (legacy www typeahead)"
        if status is not None and not 200 <= status < 300:
            errors.append(f"{source}: typeahead HTTP {status}")
        else:
            suggestions = _parse_typeahead_body(
                payload, source=source, status=status, content_type=None,
            )
            resolved = _try_pick(suggestions, source)
            if resolved is not None:
                return resolved
    except _TypeaheadFailure as exc:
        errors.append(str(exc))
    except Exception as exc:  # noqa: BLE001 - reported in the final error
        errors.append(f"same-origin fetch: {type(exc).__name__}: {exc}")

    # Path 4: warmed LOS retry (round 3 — see the docstring).
    # DISPROVEN on the platform in round 4 (2026-11-28, build
    # 0.0.4 Manchester re-trial: warmed retry also 403s — the 403
    # is exit-IP reputation, not session-gating). Kept as a cheap
    # fourth attempt only; the error hint below, not this path, is
    # the real way out for an unmapped city (direct identifier or
    # the UNBLOCKER proxy group). Path 3 already navigated to the
    # homepage, so this re-uses the warmed session; no second
    # navigation. Only runs when an APIRequestContext exists —
    # without one there is nothing to retry through.
    # Round 5: the call carries an explicit 30s timeout (the
    # Playwright APIRequestContext default, now written down
    # instead of implicit) — the 2026-11-28 Leeds UNBLOCKER trial's
    # warmed retry hit exactly this limit, and a timeout here is
    # recorded by name ("timed out after 30s") instead of
    # surfacing as a bare TimeoutError in the final error.
    if api_request is not None:
        source = (
            "warmed API request (los.rightmove.co.uk typeahead, "
            "after homepage visit)"
        )
        try:
            response = await api_request.get(
                los_url, headers=api_headers,
                timeout=TYPEAHEAD_API_TIMEOUT_MS,
            )
            if not response.ok:
                errors.append(f"{source}: typeahead HTTP {response.status}")
            else:
                headers = getattr(response, "headers", None) or {}
                content_type = headers.get("content-type") or headers.get("Content-Type")
                suggestions = _parse_typeahead_body(
                    await response.text(),
                    source=source, status=response.status,
                    content_type=content_type,
                )
                resolved = _try_pick(suggestions, source)
                if resolved is not None:
                    return resolved
        except _TypeaheadFailure as exc:
            errors.append(str(exc))
        except Exception as exc:  # noqa: BLE001 - reported in the final error
            if ("timeout" in type(exc).__name__.lower()
                    or "timeout" in str(exc).lower()):
                errors.append(
                    f"{source}: timed out after "
                    f"{TYPEAHEAD_API_TIMEOUT_MS // 1000}s "
                    f"(APIRequestContext timeout "
                    f"{TYPEAHEAD_API_TIMEOUT_MS}ms; "
                    f"{type(exc).__name__}: {exc})"
                )
            else:
                errors.append(f"{source}: {type(exc).__name__}: {exc}")

    hint = (
        "Built-in identifiers cover London (REGION^87490), Bristol "
        "(REGION^219), Camden Town (REGION^85262), Manchester "
        "(REGION^904), Manchester City Centre (REGION^94019), "
        "Birmingham (REGION^162), Edinburgh (REGION^475), Glasgow "
        "(REGION^550), Glasgow City Centre (REGION^93616), Leeds "
        "(REGION^787), Leeds City Centre (REGION^96885), Liverpool "
        "(REGION^813) and Liverpool City Centre (REGION^94022) — "
        "those never need typeahead. Otherwise pass "
        "locationIdentifier directly, e.g. "
        "'REGION^87490' for London "
        "(find it in a Rightmove search URL in your browser), or "
        "re-run with apifyProxyGroups UNBLOCKER (the residential "
        "exit IP is flagged at the edge — the warmed-session retry "
        "was disproven on the platform 2026-11-28, build 0.0.4)."
    )
    if no_match_sources and not errors:
        raise ValueError(
            f"Rightmove typeahead returned no area matching '{location}' "
            f"(checked: {', '.join(no_match_sources)}). {hint}"
        )
    raise ValueError(
        f"Could not resolve area '{location}' via Rightmove typeahead "
        f"({'; '.join(errors) if errors else 'no fetch path available'}"
        f"{'; typeahead returned no area matching ' + repr(location) + ' on: ' + ', '.join(no_match_sources) if no_match_sources else ''}). "
        f"{hint}"
    )


# ---------------------------------------------------------------------------
# Detail page (price history / description / tenure / sold price)
# ---------------------------------------------------------------------------

def parse_detail_next_data(data) -> dict:
    """Detail-page fields from parsed __NEXT_DATA__, best-effort.

    The detail-page JSON shape is UNVERIFIED (no real detail page has
    ever been fetched). Every field tries several candidate paths;
    anything absent comes back empty/None — never a crash, never a
    guessed value. Keys tried, in order:

    * description: propertyData.description / .text.description /
      pageProps.description / .summary
    * priceHistory: propertyData.priceHistory / .priceChanges /
      .history (normalised by ``normalize_price_history``)
    * soldPrice: propertyData.soldPrice(.amount) / .soldPrices[0]
    * tenure: propertyData.tenure(.tenureType) / .tenureType
    * sizeSqft: propertyData.size / .floorArea (see ``_size_sqft``)

    Round 4 (2026-11-28): when none of the candidate paths yields
    a history, ``find_price_history_lists`` is tried as a fallback
    — a priceHistory-like list nested anywhere else in the detail
    ``__NEXT_DATA__`` (the candidate paths above were never
    verified against a real detail page; the London re-trial came
    back with priceHistory empty on all 10 rows and the logs could
    not say why). Only lists that normalise to at least one priced
    entry count, so unrelated arrays cannot false-positive.
    """
    out = {
        "description": None,
        "priceHistory": [],
        "soldPrice": None,
        "tenure": None,
        "sizeSqft": None,
    }
    if not isinstance(data, dict):
        return out
    page_props = data.get("props", {}).get("pageProps", {}) if isinstance(data.get("props"), dict) else {}
    candidates: list[dict] = []
    for node in (page_props.get("propertyData"), page_props):
        if isinstance(node, dict):
            candidates.append(node)
    # Some detail pages nest under pageProps.property / .data.
    for key in ("property", "data"):
        node = page_props.get(key)
        if isinstance(node, dict):
            candidates.append(node)

    def first(*getters):
        for get in getters:
            try:
                value = get()
            except Exception:  # noqa: BLE001 - candidate path tolerance
                continue
            if value is not None:
                return value
        return None

    for node in candidates:
        if out["description"] is None:
            out["description"] = _first_str(
                node.get("description"),
                _nested_get(node, "text", "description"),
                node.get("summary"),
            )
        if not out["priceHistory"]:
            out["priceHistory"] = normalize_price_history(
                node.get("priceHistory") or node.get("priceChanges")
                or node.get("history") or []
            )
        if out["soldPrice"] is None:
            sold = node.get("soldPrice")
            if isinstance(sold, dict):
                out["soldPrice"] = parse_gbp_amount(
                    sold.get("amount") or sold.get("price")
                )
            elif sold is not None:
                out["soldPrice"] = parse_gbp_amount(sold)
            if out["soldPrice"] is None and isinstance(node.get("soldPrices"), list):
                first_sold = node["soldPrices"][0] if node["soldPrices"] else None
                if isinstance(first_sold, dict):
                    out["soldPrice"] = parse_gbp_amount(
                        first_sold.get("amount") or first_sold.get("price")
                    )
        if out["tenure"] is None:
            out["tenure"] = _first_str(
                node.get("tenure") if isinstance(node.get("tenure"), str) else None,
                _nested_get(node, "tenure", "tenureType"),
                node.get("tenureType"),
            )
        if out["sizeSqft"] is None:
            out["sizeSqft"] = _size_sqft(node)
    if not out["priceHistory"]:
        # Recursive fallback (round 4): the history list may live
        # under a nesting the candidate paths above never guessed.
        # Takes the longest normalised list found anywhere in the
        # detail JSON; lists that normalise to nothing are ignored.
        found = find_price_history_lists(data)
        if found:
            out["priceHistory"] = max(found, key=len)
    return out


# Keys that can hold a price-history list. "history" on its own is
# generic, so the recursive finder below only accepts a list under
# one of these keys when it normalises to at least one priced entry.
PRICE_HISTORY_KEYS = ("priceHistory", "priceChanges", "priceChangeHistory", "history")


def find_price_history_lists(data) -> list[list[dict]]:
    """Every priceHistory-like list anywhere in parsed JSON.

    Walks the whole ``__NEXT_DATA__`` tree; a list under a
    ``PRICE_HISTORY_KEYS`` key counts only when
    ``normalize_price_history`` turns it into >= 1 priced entry.
    Returns the normalised lists (longest first). Empty when the
    page carries no history-shaped data at all — that is itself a
    diagnosis (see ``diagnose_detail_page``), not an error.
    """
    found: list[list[dict]] = []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in PRICE_HISTORY_KEYS and isinstance(value, list):
                    normalised = normalize_price_history(value)
                    if normalised:
                        found.append(normalised)
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    found.sort(key=len, reverse=True)
    return found


def _find_history_key_paths(data) -> list[str]:
    """Dotted paths of every PRICE_HISTORY_KEYS key in the JSON.

    Presence-only (any value type): used by the diagnosis to tell
    "the page has no history keys at all" from "history-shaped data
    is present but nothing parsed out of it".
    """
    paths: list[str] = []

    def walk(node, prefix: str):
        if isinstance(node, dict):
            for key, value in node.items():
                path = f"{prefix}.{key}" if prefix else str(key)
                if key in PRICE_HISTORY_KEYS:
                    paths.append(path)
                walk(value, path)
        elif isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, f"{prefix}[{i}]")

    walk(data, "")
    return paths


# Detail-page outcomes (round 4, 2026-11-28). The London re-trial
# (build 0.0.4, 10 rows) came back with priceHistory empty on all
# 10 rows and the logs could not distinguish these three cases —
# now every detail load is classified so the next trial's logs can:
#   detail_load_failed ......... page never became a real page
#                                (challenge / timeout / exception)
#   detail_no_next_data ........ page loaded but __NEXT_DATA__ is
#                                missing or unparsable
#   detail_no_history_on_page .. page + __NEXT_DATA__ loaded, but
#                                no history key exists anywhere in
#                                the JSON (the page genuinely has
#                                no price history to show)
#   detail_history_parse_missed  history-shaped data IS present
#                                but nothing normalised out of it
#                                (wrong entry shape — the parser,
#                                not the page, is the gap)
#   detail_history_ok .......... >= 1 history entry parsed
DETAIL_OUTCOME_OK = "detail_history_ok"
DETAIL_OUTCOME_NO_HISTORY = "detail_no_history_on_page"
DETAIL_OUTCOME_PARSE_MISSED = "detail_history_parse_missed"
DETAIL_OUTCOME_NO_NEXT_DATA = "detail_no_next_data"
DETAIL_OUTCOME_LOAD_FAILED = "detail_load_failed"
# Round 8: challenge markers present on a page that DID load
# (goto succeeded, content read). Split out of
# detail_load_failed — which now means only goto / exception /
# timeout deaths — so the next trial's counts say challenge vs
# no-data vs failed instead of lumping all three as "failed".
DETAIL_OUTCOME_CHALLENGE = "detail_challenge"


def _detail_evidence_suffix(http_status, title, html_text, saw_challenge) -> str:
    """Evidence for a non-real detail page, for the log line.

    Round 8: the build 0.0.7 trial's log could not say whether a
    detail page was a challenge, a blank shell or a redirect —
    the loop discarded the HTTP status and saw_challenge, and
    the formatter never printed the title or HTML length. This
    suffix carries all four, so the next trial's line is
    evidence, not an inference. The title is page-controlled
    text, so it is whitespace-collapsed and truncated.
    Round 9: ``next_data_substring`` — whether the literal
    ``__NEXT_DATA__`` occurs anywhere in the HTML at all. The
    build 0.0.8 trial's pages passed ``_is_real_detail_page``
    (price + Rightmove title) yet ``_extract_next_data`` returned
    None, and the log could not say whether the tag was present
    but unparseable (tag shape / attribute order — the regex is
    now order-tolerant, see ``_NEXT_DATA_RE``) or absent entirely
    (shell / consent / interstitial page). True + next_data=False
    means the tag is there and the extractor still misses it;
    False means the page genuinely carries no data tag.
    """
    clean_title = " ".join(str(title or "").split())[:80]
    substring = "__NEXT_DATA__" in (html_text or "")
    return (
        f"(HTTP {http_status}, title {clean_title!r}, "
        f"html_len={len(html_text or '')}, "
        f"next_data_substring={str(substring).lower()}, "
        f"saw_challenge={str(bool(saw_challenge)).lower()})"
    )


def diagnose_detail_page(html_text: str) -> dict:
    """Classify one detail page for the priceHistory diagnosis.

    Returns {"next_data_present", "html_length",
    "property_node_found", "history_key_hits" (dotted key paths),
    "history_lists_found", "history_entries_raw",
    "history_parsed", "outcome"}. Never raises: unparseable input
    is outcome ``detail_no_next_data``, never a crash.
    """
    diagnosis = {
        "next_data_present": False,
        "html_length": len(html_text or ""),
        "property_node_found": False,
        "history_key_hits": [],
        "history_lists_found": 0,
        "history_entries_raw": 0,
        "history_parsed": 0,
        "outcome": DETAIL_OUTCOME_NO_NEXT_DATA,
    }
    data = _extract_next_data(html_text or "")
    if data is None:
        return diagnosis
    diagnosis["next_data_present"] = True
    page_props = data.get("props", {}).get("pageProps", {}) if isinstance(data.get("props"), dict) else {}
    diagnosis["property_node_found"] = any(
        isinstance(page_props.get(key), dict)
        for key in ("propertyData", "property", "data")
    ) or bool(page_props)
    key_paths = _find_history_key_paths(data)
    diagnosis["history_key_hits"] = key_paths
    found = find_price_history_lists(data)
    diagnosis["history_lists_found"] = len(found)
    # What the output actually carries: the longest normalised list
    # (parse_detail_next_data takes max(found, key=len)).
    diagnosis["history_parsed"] = len(found[0]) if found else 0

    def _count_raw(node):
        if isinstance(node, dict):
            total = 0
            for key, value in node.items():
                if key in PRICE_HISTORY_KEYS and isinstance(value, list):
                    total += len(value)
                else:
                    total += _count_raw(value)
            return total
        if isinstance(node, list):
            return sum(_count_raw(item) for item in node)
        return 0

    diagnosis["history_entries_raw"] = _count_raw(data)
    if diagnosis["history_parsed"] > 0:
        diagnosis["outcome"] = DETAIL_OUTCOME_OK
    elif key_paths:
        diagnosis["outcome"] = DETAIL_OUTCOME_PARSE_MISSED
    else:
        diagnosis["outcome"] = DETAIL_OUTCOME_NO_HISTORY
    return diagnosis


# ---------------------------------------------------------------------------
# Detail-page structure diagnosis (round 10, 2026-11-28)
# ---------------------------------------------------------------------------

_SCRIPT_TAG_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S | re.I)
_SCRIPT_ATTR_RE = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
# Caps: the dict keeps at most 50 script entries (a real page has
# far fewer); only the 3 largest inline scripts are described.
# The log line never lists scripts at all (round 11): the round-10
# line printed the first 30 entries, ran to a few KB, and the
# platform truncated it mid-line ([line-too-long]) — cutting off
# exactly the ``contains`` evidence the trial needed. The line
# now carries only the script COUNT plus the compact summary, and
# a budget enforcer in ``_format_detail_structure_log`` keeps it
# within _STRUCTURE_LOG_LINE_MAX chars so the whole line (contains
# included) survives the platform log.
_STRUCTURE_SCRIPT_CAP = 50
_STRUCTURE_LOG_LINE_MAX = 300
_STRUCTURE_TOP_KEYS_CAP = 25
_STRUCTURE_LARGEST_COUNT = 3
# Substring markers reported present/absent in the raw HTML. Only
# markers already named in this codebase (PRICE_HISTORY_KEYS /
# soldPrice / propertyData) plus framework-generic ones: __next_f
# is the Next.js App Router flight-payload marker and
# application/ld+json is the generic structured-data script type.
# No Rightmove-specific key is asserted here — the check only
# reports presence, so the next trial's log can say which carrier,
# if any, is actually on the page.
_STRUCTURE_SUBSTRINGS = (
    "priceHistory", "priceChanges", "priceChangeHistory",
    "soldPrice", "propertyData",
    "__next_f", "application/ld+json",
)
# Visible date lines, checked case-insensitively: a detail page
# that renders its listing history as text shows "Added on" /
# "Reduced on" dates (the site's own UI wording for first-listed /
# reduced dates) and possibly a "Price history" heading.
_STRUCTURE_TEXT_MARKERS = ("price history", "reduced on", "added on")


def _json_ld_types(body: str) -> list[str]:
    """@type values out of one application/ld+json block, or [].

    Handles a bare object, a top-level list, and @graph. Never
    raises: an unparsable block contributes nothing.
    """
    try:
        parsed = json.loads((body or "").strip())
    except (ValueError, TypeError):
        return []
    types: list[str] = []

    def collect(node):
        if isinstance(node, dict):
            value = node.get("@type")
            if isinstance(value, str) and value:
                types.append(value)
            elif isinstance(value, list):
                types.extend(v for v in value if isinstance(v, str) and v)
            graph = node.get("@graph")
            if isinstance(graph, list):
                for item in graph:
                    collect(item)
        elif isinstance(node, list):
            for item in node:
                collect(item)

    collect(parsed)
    return types


def _describe_inline_script(body: str, length: int) -> dict:
    """One inline script, described without dumping its content.

    ``json_kind`` is object / array / not-json; an object (or the
    first item of an array) contributes its top-level keys — the
    keys are what the next trial needs to name the carrier, not
    the blob itself. ``starts_with`` is the first 80 chars of
    collapsed source (e.g. an assignment target) for blobs that
    are not JSON at all. Never raises.
    """
    stripped = (body or "").strip()
    desc: dict = {
        "length": length,
        "json_kind": "not-json",
        "json_top_keys": [],
        "starts_with": " ".join(stripped.split())[:80],
    }
    if not stripped[:1] in ("{", "["):
        return desc
    try:
        parsed = json.loads(stripped)
    except (ValueError, TypeError):
        return desc
    if isinstance(parsed, dict):
        desc["json_kind"] = "object"
        desc["json_top_keys"] = list(parsed.keys())[:_STRUCTURE_TOP_KEYS_CAP]
    elif isinstance(parsed, list):
        desc["json_kind"] = "array"
        desc["json_len"] = len(parsed)
        if parsed and isinstance(parsed[0], dict):
            desc["json_top_keys"] = list(
                parsed[0].keys())[:_STRUCTURE_TOP_KEYS_CAP]
    return desc


def diagnose_detail_page_structure(html_text: str) -> dict:
    """What IS on a detail page that carries no __NEXT_DATA__.

    Returns {"script_count", "scripts" ([{"id", "type", "src",
    "length"}] — src shortened to host+path, max 120 chars),
    "json_ld_types" (deduplicated @type values),
    "largest_inline_scripts" ([_describe_inline_script] for the 3
    largest inline scripts), "contains" ({marker: bool} for
    _STRUCTURE_SUBSTRINGS + _STRUCTURE_TEXT_MARKERS)}. Pure and
    never raising: an empty / malformed page yields empty lists
    and all-False markers. Diagnosis only — it never feeds the
    parser, so it cannot invent a data source: the parser still
    reads __NEXT_DATA__ and nothing else.
    """
    structure: dict = {
        "script_count": 0,
        "scripts": [],
        "json_ld_types": [],
        "largest_inline_scripts": [],
        "contains": {},
    }
    text = html_text or ""
    low = text.lower()
    for marker in _STRUCTURE_SUBSTRINGS:
        structure["contains"][marker] = marker in text
    for marker in _STRUCTURE_TEXT_MARKERS:
        structure["contains"][marker] = marker in low
    try:
        tags = list(_SCRIPT_TAG_RE.finditer(text))
    except Exception:  # noqa: BLE001 - a hostile page must not break diagnosis
        tags = []
    structure["script_count"] = len(tags)
    inline: list[tuple[int, str]] = []
    for match in tags[:_STRUCTURE_SCRIPT_CAP]:
        attrs_raw, body = match.group(1) or "", match.group(2) or ""
        attrs: dict[str, str] = {}
        for attr in _SCRIPT_ATTR_RE.finditer(attrs_raw):
            attrs[attr.group(1).lower()] = (
                attr.group(2) if attr.group(2) is not None else attr.group(3)
            )
        src = attrs.get("src") or ""
        src_short = ""
        if src:
            parsed_src = urlparse(src)
            src_short = (parsed_src.netloc + parsed_src.path)[:120] or src[:120]
        structure["scripts"].append({
            "id": attrs.get("id") or "",
            "type": attrs.get("type") or "",
            "src": src_short,
            "length": len(body),
        })
        if not src:
            inline.append((len(body), body))
        if (attrs.get("type") or "").lower() == "application/ld+json":
            structure["json_ld_types"].extend(_json_ld_types(body))
    seen: set[str] = set()
    deduped: list[str] = []
    for value in structure["json_ld_types"]:
        if value not in seen:
            seen.add(value)
            deduped.append(value)
    structure["json_ld_types"] = deduped
    inline.sort(key=lambda item: item[0], reverse=True)
    for length, body in inline[:_STRUCTURE_LARGEST_COUNT]:
        structure["largest_inline_scripts"].append(
            _describe_inline_script(body, length))
    return structure


def _format_detail_structure_log(item_id, structure: dict) -> str:
    """One compact page-structure line for the trial log (round 11).

    ``detail <id>: page-structure n=N ld=[…]
    big=len/kind[:keys],… contains={marker=bool, …}`` — compact on
    purpose: the round-10 line printed the whole script inventory
    (a few KB) and the platform truncated it mid-line
    ([line-too-long]), cutting off exactly the ``contains``
    evidence the trial needed. The script list is gone entirely
    (the returned dict, not the line, holds the full inventory
    for tests); the line keeps only the script COUNT (``n=``),
    the JSON-LD types, the 3 largest inline scripts (length +
    kind; top keys only when the blob is JSON), and the FULL
    contains dict. Kinds are abbreviated in the line only: obj =
    JSON object, arr = JSON array, js = not JSON at all (the dict
    keeps the full ``object`` / ``array`` / ``not-json`` words).
    A budget enforcer trims the lowest-priority evidence first —
    largest keys (last entry first), then extra JSON-LD types,
    then the smallest largest-scripts — so the line stays within
    ``_STRUCTURE_LOG_LINE_MAX`` chars. The contains dict is
    never trimmed: it is the evidence the round-10 trial lost.
    """
    largest = structure["largest_inline_scripts"]

    def render(key_counts, ld_cap, largest_n):
        ld_types = structure["json_ld_types"]
        if ld_cap is not None:
            shown = ld_types[:ld_cap]
            extra = len(ld_types) - len(shown)
            ld_repr = repr(shown)
            if extra:
                ld_repr = ld_repr[:-1] + f", +{extra}]"
        else:
            ld_repr = repr(ld_types)
        bits: list[str] = []
        for idx, desc in enumerate(largest[:largest_n]):
            kind = {"object": "obj", "array": "arr"}.get(
                desc["json_kind"], "js")
            bit = f"{desc['length']}/{kind}"
            keys = (desc.get("json_top_keys") or [])[:key_counts[idx]]
            if keys and desc["json_kind"] in ("object", "array"):
                bit += ":" + ",".join(keys)
            bits.append(bit)
        contains = ",".join(
            f"{key}={str(value).lower()}"
            for key, value in structure["contains"].items()
        )
        return (
            f"detail {item_id}: page-structure "
            f"n={structure['script_count']} "
            f"ld={ld_repr} "
            f"big={','.join(bits)} "
            f"contains={{{contains}}}"
        )

    key_counts = [
        min(5, len(desc.get("json_top_keys") or []))
        for desc in largest
    ]
    largest_n = len(largest)
    ld_cap: int | None = None
    line = render(key_counts, ld_cap, largest_n)
    # 1. Largest keys, last entry first (the first entry's keys
    # are the most likely carrier — they go last).
    while len(line) > _STRUCTURE_LOG_LINE_MAX and any(key_counts):
        for idx in range(len(key_counts) - 1, -1, -1):
            if key_counts[idx]:
                key_counts[idx] = 0
                break
        line = render(key_counts, ld_cap, largest_n)
    # 2. JSON-LD types beyond the first (rarely more than one).
    while (len(line) > _STRUCTURE_LOG_LINE_MAX
           and len(structure["json_ld_types"]) > 1
           and ld_cap != 1):
        ld_cap = 1
        line = render(key_counts, ld_cap, largest_n)
    # 3. Smallest largest-scripts, last first (keep at least one).
    while len(line) > _STRUCTURE_LOG_LINE_MAX and largest_n > 1:
        largest_n -= 1
        line = render(key_counts, ld_cap, largest_n)
    return line


# Round 11 — detail-page response sniffing (diagnosis only).
# The page is a React app shell with no data JSON in the HTML, so
# the data may arrive over a later network request. The listener
# records NOTHING but the response URL and content-type (sync
# reads, in the handler itself); bodies are read later, async,
# and only their top-level JSON keys are ever logged — no body,
# price, or personal data is stored or pushed. Per detail at most
# _DETAIL_SNIFF_MAX_PER_DETAIL JSON responses are logged, bodies
# over _DETAIL_SNIFF_MAX_BODY_BYTES are not parsed, and the whole
# listener is capped at _DETAIL_SNIFF_MAX_TOTAL responses per
# run. The parser still reads __NEXT_DATA__ only: a sniffed
# response never feeds parsing, so this cannot invent a carrier.
_DETAIL_SNIFF_MAX_PER_DETAIL = 10
_DETAIL_SNIFF_MAX_TOTAL = 500
_DETAIL_SNIFF_MAX_BODY_BYTES = 1_000_000
_DETAIL_SNIFF_MAX_KEYS = 10
_DETAIL_SNIFF_MAX_URL_LEN = 120


def _sniffed_response_url(url: str) -> str:
    """Host+path of a sniffed response URL, capped, query stripped."""
    parsed = urlparse(url or "")
    return (parsed.netloc + parsed.path)[:_DETAIL_SNIFF_MAX_URL_LEN]


def _summarize_json_body(body: bytes) -> dict | None:
    """Top-level shape of a response body: {"kind", "keys", "len"}.

    kind is "object" (keys = first _DETAIL_SNIFF_MAX_KEYS top
    keys) or "array" (keys = first item's top keys when the first
    item is an object, len = item count). None when the body is
    not JSON at all. Never raises.
    """
    try:
        parsed = json.loads((body or b"").decode("utf-8", "replace"))
    except (ValueError, TypeError):
        return None
    if isinstance(parsed, dict):
        return {"kind": "object",
                "keys": list(parsed.keys())[:_DETAIL_SNIFF_MAX_KEYS],
                "len": None}
    if isinstance(parsed, list):
        keys: list[str] = []
        if parsed and isinstance(parsed[0], dict):
            keys = list(parsed[0].keys())[:_DETAIL_SNIFF_MAX_KEYS]
        return {"kind": "array", "keys": keys, "len": len(parsed)}
    return None


def _format_sniffed_response_log(item_id, url: str, summary) -> str:
    """One compact line per sniffed JSON response.

    ``detail <id>: api-response <host+path> keys=[…]`` for an
    object, ``… array n=N keys=[…]`` for an array, ``… not-json``
    when a JSON content-type carried an unparsable body,
    ``… body>1MB`` when the body was too large to parse, and
    ``… unreadable`` when the body could not be read at all.
    """
    short_url = _sniffed_response_url(url)
    if summary is None:
        return f"detail {item_id}: api-response {short_url} not-json"
    if summary["kind"] == "array":
        line = (f"detail {item_id}: api-response {short_url} "
                f"array n={summary['len']}")
    else:
        line = f"detail {item_id}: api-response {short_url}"
    if summary["keys"]:
        line += f" keys={summary['keys']}"
    return line


async def _log_sniffed_responses(item_id, responses, log) -> None:
    """Log one compact line per JSON response seen during one
    detail load (``responses`` are the Playwright response
    objects the listener recorded since the load started, in
    arrival order). Logs ``detail <id>: api-response none`` when
    the load made no JSON request at all — that absence is itself
    evidence (no API traffic behind the detail page). Never
    raises: a logging failure must not break the detail load.
    """
    try:
        if not responses:
            log(f"detail {item_id}: api-response none")
            return
        for response in list(responses)[:_DETAIL_SNIFF_MAX_PER_DETAIL]:
            try:
                url = response.url
            except Exception:  # noqa: BLE001 - no URL, nothing to log
                continue
            try:
                body = await response.body()
            except Exception:  # noqa: BLE001 - body unreadable
                log(f"detail {item_id}: api-response "
                    f"{_sniffed_response_url(url)} unreadable")
                continue
            if len(body or b"") > _DETAIL_SNIFF_MAX_BODY_BYTES:
                log(f"detail {item_id}: api-response "
                    f"{_sniffed_response_url(url)} body>1MB")
                continue
            log(_format_sniffed_response_log(
                item_id, url, _summarize_json_body(body)))
    except Exception:  # noqa: BLE001 - sniff logging never breaks a load
        pass


def _failed_detail_diagnosis(html_length: int = 0) -> dict:
    """Diagnosis shape for a detail page that never loaded.

    Same keys as ``diagnose_detail_page`` returns, all empty/False,
    outcome ``detail_load_failed`` — so a failed load logs the same
    ``(next_data=..., history_keys=[...], ...)`` fields as a loaded
    page and the two cases compare line-for-line in the trial log.
    Round 5: the build 0.0.5 London re-trial (2026-11-28) had 10/10
    detail loads fail at ``page.goto`` (TargetClosedError) and the
    log lines carried no diagnostic fields at all, because the
    failure branches never called ``diagnose_detail_page`` — only
    the outcome plus the goto error. ``html_length`` is 0 here: no
    page content was ever obtained (the goto raised before any
    content existed), so a stale length from an earlier item must
    never leak in.
    """
    return {
        "next_data_present": False,
        "html_length": html_length,
        "property_node_found": False,
        "history_key_hits": [],
        "history_lists_found": 0,
        "history_entries_raw": 0,
        "history_parsed": 0,
        "outcome": DETAIL_OUTCOME_LOAD_FAILED,
    }


def _format_detail_log(item_id, outcome: str, diagnosis: dict) -> str:
    """One detail line, identical shape for every outcome.

    Loaded and failed loads log the same
    ``(next_data=..., history_keys=[...], history_lists=...,
    raw_entries=..., parsed=...)`` fields — the trial log can tell
    "failed to load" from "loaded but no history on page" at a
    glance, instead of comparing a full diagnostic line against a
    bare outcome line.
    """
    return (
        f"detail {item_id}: {outcome} "
        f"(next_data={diagnosis['next_data_present']}, "
        f"history_keys={diagnosis['history_key_hits']}, "
        f"history_lists={diagnosis['history_lists_found']}, "
        f"raw_entries={diagnosis['history_entries_raw']}, "
        f"parsed={diagnosis['history_parsed']})"
    )


def _browser_liveness(browser, page) -> str:
    """One-line liveness snapshot for a failed detail load.

    ``browser_alive=<bool|unknown>, page_closed=<bool|unknown>``.
    Never raises: any probe that errors reports "unknown" for that
    probe, so a dead browser can never turn a diagnosis line into a
    second failure. Round 6: the build 0.0.6 re-trial had 10/10
    detail loads die with TargetClosedError and the log could not
    say whether the browser itself was dead or only the page —
    this answers that on the next trial, without changing load
    behaviour (no rebuild, no retry, no concurrency change).
    ``browser.is_connected()`` / ``page.is_closed()`` are sync
    Playwright probes; they only read state, they never navigate.
    """
    try:
        alive = browser.is_connected()
    except Exception:  # noqa: BLE001 - a dead browser must not raise here
        alive = None
    try:
        closed = page.is_closed()
    except Exception:  # noqa: BLE001 - a dead page must not raise here
        closed = None

    def _fmt(value):
        return "unknown" if value is None else str(value).lower()

    return f"browser_alive={_fmt(alive)}, page_closed={_fmt(closed)}"


def parse_detail_html_with_diagnosis(html_text: str) -> tuple[dict, dict]:
    """(detail fields, diagnosis) for one detail page's HTML."""
    detail = parse_detail_html(html_text)
    return detail, diagnose_detail_page(html_text)


def parse_detail_html(html_text: str) -> dict:
    """Detail-page fields from raw HTML (empty result when the tag
    is missing or does not parse)."""
    data = _extract_next_data(html_text)
    if data is None:
        return {
            "description": None, "priceHistory": [], "soldPrice": None,
            "tenure": None, "sizeSqft": None,
        }
    return parse_detail_next_data(data)


def enrich_from_detail(item: dict, detail: dict) -> dict:
    """Merge detail-page fields into a listing record (in place).

    Detail values fill only what the list payload left empty — never
    overwrite list data with a differently formatted value — except
    ``priceHistory`` / ``originalPrice`` / ``soldPrice``, which only
    the detail page can provide. ``description`` from the detail page
    replaces a list-level summary (the detail text is the full one).
    """
    if detail.get("description"):
        item["description"] = detail["description"]
    if detail.get("priceHistory"):
        item["priceHistory"] = detail["priceHistory"]
        original = original_price_from_history(
            detail["priceHistory"], item.get("price")
        )
        if original is not None:
            item["originalPrice"] = original
    if detail.get("soldPrice") is not None and item.get("soldPrice") is None:
        item["soldPrice"] = detail["soldPrice"]
    if detail.get("tenure") and not item.get("tenure"):
        item["tenure"] = detail["tenure"]
    if detail.get("sizeSqft") is not None and not item.get("sizeSqft"):
        item["sizeSqft"] = detail["sizeSqft"]
    return item


async def _enrich_details_and_push(
    items: list[dict],
    *,
    load_detail,
    push,
    log,
    detail_timeout_s: float = DETAIL_TIMEOUT_S,
    stage_budget_s: float = DETAIL_STAGE_BUDGET_S,
    hard_timeout_grace_s: float = DETAIL_HARD_TIMEOUT_GRACE_S,
    delay_s: float = 0.0,
    liveness=None,
    now=time.monotonic,
) -> dict:
    """Detail enrichment with streaming push (round 8).

    ``load_detail(item)`` returns the ``_load_real_page`` tuple
    (html, title, http_status, saw_challenge) for one listing.
    Each item is pushed IMMEDIATELY after its detail attempt —
    before this round the push ran only after the whole detail
    stage, so a platform timeout mid-stage (build 0.0.7: two
    challenged details ate 300s) lost every collected row and the
    dataset was 0 rows. Now a kill mid-stage keeps every row
    pushed so far; rows whose detail never ran are pushed
    unenriched (list data only — the same as a failed detail).
    The list fetch itself is untouched; only the push timing
    moved.

    Budgets: each detail load is capped at ``detail_timeout_s``
    inside ``load_detail`` (monotonic deadline in
    ``_load_real_page``) with a hard ``asyncio.wait_for`` backstop
    ``hard_timeout_grace_s`` later, covering the unbounded
    ``page.content()`` / ``title()`` reads; the whole stage stops
    after ``stage_budget_s`` and the remaining items are pushed
    unenriched. A per-detail ``TimeoutError`` counts as failed,
    never kills the run; an ``asyncio.CancelledError`` (platform
    kill) is NOT caught — it propagates, and the already-pushed
    rows survive it. ``liveness`` (optional callable returning
    the ``_browser_liveness`` string) is appended to exception
    lines. Returns the detail counts dict.
    """
    counts = {
        "attempted": 0,
        "loaded": 0,
        "with_history": 0,
        "no_history": 0,
        "parse_missed": 0,
        "no_next_data": 0,
        "challenged": 0,
        "failed": 0,
    }
    stage_deadline = now() + stage_budget_s
    hard_timeout = detail_timeout_s + hard_timeout_grace_s
    remaining = list(items)
    while remaining:
        if now() >= stage_deadline:
            log(
                f"detail stage budget exhausted after "
                f"{stage_budget_s:g}s: pushing the remaining "
                f"{len(remaining)} listing(s) without details"
            )
            break
        item = remaining.pop(0)
        if not item.get("listingUrl"):
            await push(item)
            log(f"pushed {item['id']}")
            continue
        counts["attempted"] += 1
        try:
            html_text, title, http_status, saw_challenge = await asyncio.wait_for(
                load_detail(item), timeout=hard_timeout
            )
        except TimeoutError:
            counts["failed"] += 1
            log(_format_detail_log(
                item["id"], DETAIL_OUTCOME_LOAD_FAILED,
                _failed_detail_diagnosis())
                + f" (detail timed out after {detail_timeout_s:g}s "
                f"(hard backstop {hard_timeout:g}s)"
                + (f"; {liveness()}" if liveness else "") + ") "
                + _detail_evidence_suffix(None, None, "", False))
            await push(item)
            log(f"pushed {item['id']}")
            if delay_s:
                await asyncio.sleep(delay_s)
            continue
        except Exception as exc:  # noqa: BLE001 - one bad detail must not kill the run
            counts["failed"] += 1
            log(_format_detail_log(
                item["id"], DETAIL_OUTCOME_LOAD_FAILED,
                _failed_detail_diagnosis())
                + f" ({exc}"
                + (f"; {liveness()}" if liveness else "") + ") "
                + _detail_evidence_suffix(None, None, "", False))
            await push(item)
            log(f"pushed {item['id']}")
            if delay_s:
                await asyncio.sleep(delay_s)
            continue
        if _is_real_detail_page(html_text, title) and not _challenge_present(html_text, title):
            counts["loaded"] += 1
            detail, diagnosis = parse_detail_html_with_diagnosis(html_text)
            enrich_from_detail(item, detail)
            outcome = diagnosis["outcome"]
            if outcome == DETAIL_OUTCOME_OK:
                counts["with_history"] += 1
            elif outcome == DETAIL_OUTCOME_NO_HISTORY:
                counts["no_history"] += 1
            elif outcome == DETAIL_OUTCOME_PARSE_MISSED:
                counts["parse_missed"] += 1
            else:  # detail_no_next_data
                counts["no_next_data"] += 1
            # Round 9: the loaded branch MUST carry the evidence
            # suffix too. Round 8 wired it only into the challenge
            # and else branches, but the build 0.0.8 trial's 10/10
            # details went through THIS branch (page passed
            # _is_real_detail_page via price + title, yet
            # _extract_next_data returned None -> outcome
            # detail_no_next_data, counts["loaded"] += 1) — so the
            # trial log showed only the bare
            # "(next_data=False, history_keys=[], ...)" line and no
            # HTTP status / title / html_len / saw_challenge
            # anywhere. Every detail line now carries the suffix.
            log(_format_detail_log(item["id"], outcome, diagnosis)
                + " " + _detail_evidence_suffix(
                    http_status, title, html_text, saw_challenge))
            if outcome == DETAIL_OUTCOME_NO_NEXT_DATA:
                # Round 10: the build 0.0.9 trial proved the page is
                # real (HTTP 200, property title, 400–890 KB) yet
                # carries no __NEXT_DATA__ at all — so log what IS
                # on the page (script inventory, JSON-LD types,
                # largest inline blobs' top keys, known-marker
                # presence). Diagnosis only: the parser still reads
                # __NEXT_DATA__ and nothing else.
                log(_format_detail_structure_log(
                    item["id"], diagnose_detail_page_structure(html_text)))
        elif _challenge_present(html_text, title):
            counts["challenged"] += 1
            diagnosis = diagnose_detail_page(html_text)
            diagnosis["outcome"] = DETAIL_OUTCOME_CHALLENGE
            log(_format_detail_log(
                item["id"], DETAIL_OUTCOME_CHALLENGE, diagnosis)
                + " (challenge page, keeping list data) "
                + _detail_evidence_suffix(
                    http_status, title, html_text, saw_challenge))
        else:
            counts["no_next_data"] += 1
            diagnosis = diagnose_detail_page(html_text)
            diagnosis["outcome"] = DETAIL_OUTCOME_NO_NEXT_DATA
            log(_format_detail_log(
                item["id"], DETAIL_OUTCOME_NO_NEXT_DATA, diagnosis)
                + " (page loaded but no __NEXT_DATA__, "
                "keeping list data) "
                + _detail_evidence_suffix(
                    http_status, title, html_text, saw_challenge))
            # Round 10: same structure line as the loaded branch —
            # this page also carries no data tag, so what IS on it
            # is the evidence the next trial needs.
            log(_format_detail_structure_log(
                item["id"], diagnose_detail_page_structure(html_text)))
        await push(item)
        # Round 9: one "pushed <id>" line per pushed row, so the
        # next trial's log proves streaming push directly — the
        # build 0.0.8 trial's log had only the final "Done: 10
        # listings pushed" line and no per-row push evidence, so
        # "were rows pushed as they were processed" was
        # unverifiable from the log. A platform kill mid-stage
        # leaves every "pushed" line so far in the log.
        log(f"pushed {item['id']}")
        if delay_s:
            await asyncio.sleep(delay_s)
    # Stage budget exhausted (or loop finished): push whatever was
    # never attempted, unenriched — a timeout must never lose rows.
    for item in remaining:
        await push(item)
        log(f"pushed {item['id']} (unenriched: stage budget exhausted)")
    # One summary line so the trial log answers, at a glance, why
    # priceHistory is empty (round 4): if no_history dominates,
    # the pages genuinely carry no history; if parse_missed
    # dominates, the parser is the gap; if failed/no_next_data /
    # challenged dominates, the loads are the gap — not the parser.
    log(
        "details: "
        f"{counts['attempted']} attempted, "
        f"{counts['loaded']} loaded, "
        f"{counts['with_history']} with priceHistory>0, "
        f"{counts['no_history']} loaded but no history on page, "
        f"{counts['parse_missed']} history present but unparsed, "
        f"{counts['no_next_data']} loaded but no __NEXT_DATA__, "
        f"{counts['challenged']} challenged, "
        f"{counts['failed']} failed to load"
    )
    return counts


# ---------------------------------------------------------------------------
# Incremental state (onlyNew) — DBA pattern, id -> last price
# ---------------------------------------------------------------------------

def compute_new_or_changed(items: list[dict], seen_prices: dict) -> tuple[list[dict], dict]:
    """Split collected items into the alert set.

    Returns (new_or_changed, changes) where ``changes`` maps id ->
    ("new", None) or ("price_changed", old_price). Price-unchanged
    listings are NOT in the alert set. ``seen_prices`` is updated in
    place for every item (so the next run remembers this run's
    prices even for unchanged listings).
    """
    new_or_changed: list[dict] = []
    changes: dict = {}
    for item in items:
        item_id = item.get("id")
        old = seen_prices.get(item_id)
        if old is None:
            new_or_changed.append(item)
            changes[item_id] = ("new", None)
        elif old != item.get("price"):
            new_or_changed.append(item)
            changes[item_id] = ("price_changed", old)
        seen_prices[item_id] = item.get("price")
    return new_or_changed, changes


# ---------------------------------------------------------------------------
# Notifications: webhook / Slack / Telegram (DBA pattern)
# ---------------------------------------------------------------------------
# One message per channel per run — or several, when a platform's
# message limit forces a split (Slack 40,000 chars, Telegram 4,096).
# Slack/Telegram push only four fields per listing: id, title (as the
# link), listingUrl, status ("NEW" / "Price changed"). No prices in
# chat messages. The webhook payload is JSON {"source",
# "newOrChanged", "total", "items": [...]} with the FULL new/changed
# list (no item cap — it is machine-read). Channels are independent:
# one failing never blocks the others or the run. Notifications only
# run when onlyNew found new/price-changed listings.

def build_run_url() -> str | None:
    """Link to this run in the Apify Console; None on a local run."""
    actor_id = os.environ.get("APIFY_ACTOR_ID")
    run_id = os.environ.get("APIFY_RUN_ID")
    if not actor_id or not run_id:
        return None
    return f"https://console.apify.com/actors/{actor_id}/runs/{run_id}"


def _summary_line(total: int, location: str) -> str:
    """'Rightmove Property Monitor: 6 new or price-changed listings for "London" '."""
    noun = "listing" if total == 1 else "listings"
    line = f"Rightmove Property Monitor: {total} new or price-changed {noun}"
    if location:
        line += f' for "{location}"'
    return line


def _item_suffix(item: dict, changes: dict) -> str:
    """' — NEW' / ' — Price changed' / ''."""
    change = changes.get(item.get("id"))
    if not change:
        return ""
    kind, _old_price = change
    if kind == "new":
        return " — NEW"
    if kind == "price_changed":
        return " — Price changed"
    return ""


def _item_line(item: dict, changes: dict, telegram: bool) -> str:
    """One listing as four fields: id, title (linked to its URL), status."""
    title = item.get("title") or "Untitled listing"
    url = item.get("listingUrl") or ""
    listing_id = item.get("id")
    id_prefix = f"{listing_id} — " if listing_id not in (None, "") else ""
    if telegram:
        title = html.escape(title)
        url = html.escape(url, quote=True)
        id_prefix = html.escape(id_prefix)
        return f"• {id_prefix}<a href=\"{url}\">{title}</a>{_item_suffix(item, changes)}"
    return f"• {id_prefix}<{url}|{title}>{_item_suffix(item, changes)}"


def _chunk_message(
    item_lines: list[str], max_chars: int, header: str, footer: str
) -> list[str]:
    """Split item lines into messages of at most max_chars, each
    starting with the header and ending with the footer. Nothing is
    dropped: a run that does not fit in one message is split into
    several. A single line longer than the limit is truncated (with
    "…") so it can still be sent."""
    chunks: list[str] = []
    current: list[str] = []
    base_len = len(header) + 1 + len(footer)
    current_len = base_len
    for line in item_lines:
        if len(header) + 1 + len(line) + 1 + len(footer) > max_chars:
            keep = max_chars - len(header) - len(footer) - 3
            line = line[: max(keep, 0)] + "…"
        if current and current_len + 1 + len(line) > max_chars:
            chunks.append("\n".join([header, *current, footer]))
            current = []
            current_len = base_len
        current.append(line)
        current_len += 1 + len(line)
    chunks.append("\n".join([header, *current, footer]))
    return chunks


def build_slack_messages(
    items: list[dict],
    total: int,
    run_url: str | None,
    location: str,
    changes: dict,
) -> list[str]:
    """Slack messages: summary + one 4-field line per new/changed listing."""
    header = _summary_line(total, location)
    footer = f"<{run_url}|View run>" if run_url else "Full results are in the run's dataset."
    lines = [_item_line(item, changes, telegram=False) for item in items]
    return _chunk_message(lines, SLACK_MAX_CHARS, header, footer)


def build_telegram_messages(
    items: list[dict],
    total: int,
    run_url: str | None,
    location: str,
    changes: dict,
) -> list[str]:
    """Same content as the Slack messages, as Telegram HTML."""
    header = f"<b>{html.escape(_summary_line(total, location))}</b>"
    if run_url:
        footer = f"<a href=\"{html.escape(run_url, quote=True)}\">View run</a>"
    else:
        footer = "Full results are in the run's dataset."
    lines = [_item_line(item, changes, telegram=True) for item in items]
    return _chunk_message(lines, TELEGRAM_MAX_CHARS, header, footer)


def _post_chunks(post_one, chunks: list[str], delay_s: float = NOTIFICATION_CHUNK_DELAY_S) -> bool:
    """Post each chunk with a pause between them. True only when every
    chunk posted; never raises, so a failed notification can never
    fail the run."""
    ok = True
    for i, text in enumerate(chunks):
        if i:
            time.sleep(delay_s)
        if not post_one(text):
            ok = False
    return ok


def _post_json(
    url: str, payload: dict, extra_headers: dict | None = None
) -> bool:
    """POST a JSON body to an http(s) URL. True on a 2xx response,
    False otherwise — never raises. The URL itself is never logged
    (it may carry a secret token)."""
    if not url or not str(url).startswith(("http://", "https://")):
        return False
    headers = {"Content-Type": "application/json"}
    if extra_headers:
        headers.update({str(k): str(v) for k, v in extra_headers.items()})
    try:
        resp = requests.post(
            str(url), json=payload, headers=headers, timeout=NOTIFICATION_TIMEOUT_S
        )
    except requests.RequestException as exc:
        LOGGER.warning(
            "Notification POST to %s failed: %s",
            urlparse(str(url)).netloc or "notification endpoint",
            exc,
        )
        return False
    if 200 <= resp.status_code < 300:
        return True
    LOGGER.warning(
        "Notification POST to %s returned HTTP %s.",
        urlparse(str(url)).netloc or "notification endpoint",
        resp.status_code,
    )
    return False


def post_webhook(
    webhook_url: str | None, payload: dict, headers: dict | None = None
) -> bool:
    """POST the payload to the generic webhook URL."""
    if not webhook_url or not str(webhook_url).startswith(("http://", "https://")):
        LOGGER.warning("webhookUrl is not an http(s) URL, skipping webhook.")
        return False
    return _post_json(webhook_url, payload, headers)


def post_slack(slack_webhook_url: str | None, text: str) -> bool:
    """POST {"text": ...} to a Slack Incoming Webhook URL."""
    if not slack_webhook_url or not str(slack_webhook_url).startswith(
        ("http://", "https://")
    ):
        LOGGER.warning("slackWebhookUrl is not an http(s) URL, skipping Slack.")
        return False
    return _post_json(slack_webhook_url, {"text": text})


def post_telegram(
    bot_token: str | None,
    chat_id: str | None,
    text: str,
    api_base: str = "https://api.telegram.org",
) -> bool:
    """Send a Telegram Bot API sendMessage. The token is part of the
    URL, so it is never logged. ``api_base`` exists only so tests can
    point the call at a local server; production always uses
    api.telegram.org."""
    if not bot_token or not chat_id:
        return False
    url = f"{api_base}/bot{bot_token}/sendMessage"
    return _post_json(
        url,
        {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
    )


# ---------------------------------------------------------------------------
# Browser run
# ---------------------------------------------------------------------------

async def _load_real_page(page, url: str, poll_seconds: int, *, budget_s: float | None = None, is_real=None) -> tuple[str, str | None, int | None, bool]:
    """Load a URL and poll until it is a real page (or the poll runs
    out). Returns (html, title, http_status, saw_challenge). Never
    raises for a bad page — the caller judges the result.

    Round 8: ``budget_s`` caps the WHOLE load (goto + poll +
    final reads) by a monotonic deadline. Before this round the
    real bound was goto 90s + the poll loop (``poll_seconds`` 90s)
    = ~180s per call, with no per-detail or stage budget anywhere
    — two challenged detail pages at ~150s each ate the 300s
    platform timeout (build 0.0.7). With a budget the goto timeout
    is min(90s, remaining), each poll wait is min(5s, remaining),
    and the final content/title reads are skipped once the
    deadline passes (the last polled values are returned).
    Without a budget the behaviour is unchanged (search pages).
    ``is_real`` overrides the real-page test (detail pages pass
    ``_is_real_detail_page``); the default is ``_is_real_page``.
    """
    check = is_real or _is_real_page
    deadline = time.monotonic() + budget_s if budget_s is not None else None

    def _remaining_ms() -> int:
        if deadline is None:
            return 90000
        return max(1, int((deadline - time.monotonic()) * 1000))

    resp = await page.goto(url, wait_until="domcontentloaded", timeout=_remaining_ms())
    http_status = resp.status if resp else None
    saw_challenge = False
    html_text, title = "", None
    for _ in range(max(1, poll_seconds // 5)):
        if deadline is not None and time.monotonic() >= deadline:
            break
        html_text = await page.content()
        title = await page.title()
        if check(html_text, title):
            break
        if _challenge_present(html_text, title):
            saw_challenge = True
        wait_ms = 5000 if deadline is None else max(
            0, int((deadline - time.monotonic()) * 1000))
        if wait_ms:
            await page.wait_for_timeout(min(5000, wait_ms))
    if deadline is None or time.monotonic() < deadline:
        html_text = await page.content()
        title = await page.title()
    return html_text, title, http_status, saw_challenge


async def run_browser(actor_input: dict, push, log) -> dict:
    """Camoufox run: resolve area -> page through search results ->
    optional detail enrichment -> push. ``push`` is an async callable
    taking one output record; rows are pushed as they are processed
    (round 8: streaming push — a platform timeout mid-detail-stage
    must not lose already-collected rows). Returns a summary dict."""
    location = (actor_input.get("location") or "").strip()
    location_identifier_in = actor_input.get("locationIdentifier") or None
    max_items = int(actor_input.get("maxItems") or 50)
    max_pages = int(actor_input.get("maxPagesPerSearch") or 0)
    fetch_details = bool(actor_input.get("fetchDetails"))
    poll_seconds = int(actor_input.get("pollSeconds") or POLL_SECONDS_DEFAULT)
    delay_s = (int(actor_input.get("requestDelayMs") or 300)) / 1000.0

    proxy_cfg = apply_proxy_defaults(dict(actor_input.get("proxyConfiguration") or {}))
    proxy_configuration = await resolve_proxy_configuration(proxy_cfg)
    session_id = "rightmove_" + uuid.uuid4().hex[:12]
    proxy_url = None
    if proxy_configuration is not None:
        proxy_url = await resolve_attempt_proxy_url(proxy_configuration, session_id=session_id)
    elif proxy_cfg.get("proxyUrls"):
        proxy_url = proxy_cfg["proxyUrls"][0]
    if not proxy_url:
        raise RuntimeError(
            "No Apify Proxy configuration — check the run's proxy settings."
        )

    from camoufox.async_api import AsyncCamoufox

    collected: list[dict] = []
    result_count: int | None = None
    pages_loaded = 0
    async with AsyncCamoufox(**_camoufox_launch_kwargs(proxy_url)) as browser:
        page, context = await _open_page(browser, proxy_url)
        try:
            location_id = await resolve_location_identifier(
                page, location, location_identifier_in
            )
            log(f"Location resolved: {location_id}")
            page_index = 0
            while True:
                if max_items and len(collected) >= max_items:
                    break
                if max_pages and page_index >= max_pages:
                    break
                url = build_search_url(location_id, actor_input, index=page_index * PAGE_SIZE)
                html_text, title, http_status, saw_challenge = await _load_real_page(
                    page, url, poll_seconds
                )
                pages_loaded += 1
                if _challenge_present(html_text, title):
                    raise RuntimeError(
                        f"Rightmove challenge/block page on {url} "
                        f"(HTTP {http_status}, title {title!r}). "
                        "Try re-running with apifyProxyGroups UNBLOCKER."
                    )
                if not _is_real_page(html_text, title):
                    raise RuntimeError(
                        f"Search page did not load as a real listing page: {url} "
                        f"(HTTP {http_status}, title {title!r}, "
                        f"saw_challenge={saw_challenge})."
                    )
                raw_listings, page_result_count, parse_ok = extract_search_listings(html_text)
                if not parse_ok:
                    raise RuntimeError(
                        f"__NEXT_DATA__ missing or unparsable on {url} "
                        "(site may have changed shape)."
                    )
                if page_result_count is not None:
                    result_count = page_result_count
                log(
                    f"Page {page_index + 1}: {len(raw_listings)} listings "
                    f"(resultCount={page_result_count})"
                )
                if not raw_listings:
                    break
                for raw in raw_listings:
                    item = normalize_property(raw, url)
                    if not item.get("id"):
                        continue
                    if passes_filters(item, actor_input):
                        collected.append(item)
                collected = dedupe_items(collected)
                if len(raw_listings) < PAGE_SIZE:
                    break  # last page
                if result_count is not None and len(collected) >= result_count:
                    break
                page_index += 1
                if delay_s:
                    await asyncio.sleep(delay_s)

            collected = collected[:max_items] if max_items else collected

            detail_counts = {
                "attempted": 0,
                "loaded": 0,
                "with_history": 0,
                "no_history": 0,
                "parse_missed": 0,
                "no_next_data": 0,
                "challenged": 0,
                "failed": 0,
            }
            if fetch_details:
                # Round 8: each detail load is capped at
                # DETAIL_TIMEOUT_S inside _load_real_page (monotonic
                # deadline) with a hard asyncio.wait_for backstop in
                # _enrich_details_and_push; the whole stage stops
                # after DETAIL_STAGE_BUDGET_S. Rows are pushed as
                # they are processed (streaming) — the old code
                # pushed only after the whole stage, so a platform
                # timeout mid-stage lost every collected row.
                # Round 11: detail-page response sniffing (diagnosis
                # only, default on — input ``sniffDetailResponses``).
                # Verified by grep: this codebase has NO response
                # listener anywhere (99acres has ``_on_response``;
                # Rightmove never did), so the React-shell question
                # — does the data arrive over a later API request? —
                # has never been observed. The listener is attached
                # to the same page the detail loads use, gated by
                # ``sniff_on`` so only the detail stage is recorded
                # (search-page traffic is not sniffed), and it
                # records only JSON content-type responses: URL +
                # content-type in the sync handler, top-level keys
                # logged after each load by
                # ``_log_sniffed_responses``. No body, price, or
                # personal data is stored; nothing sniffed feeds
                # the parser. The flag (not page.off) gates it:
                # detaching is avoided so a missing/renamed off
                # API can never break the run, and the page is
                # closed at the end of this function anyway.
                sniff = bool(actor_input.get(
                    "sniffDetailResponses", True))
                sniffed: list = []
                sniff_on = False

                def _on_detail_response(response):
                    if not sniff_on:
                        return
                    try:
                        ctype = ((response.headers or {}).get(
                            "content-type", "") or "")
                    except Exception:  # noqa: BLE001 - no headers
                        return
                    if "json" not in ctype.lower():
                        return
                    if len(sniffed) >= _DETAIL_SNIFF_MAX_TOTAL:
                        return
                    sniffed.append(response)

                if sniff:
                    page.on("response", _on_detail_response)
                try:
                    sniff_on = True

                    async def _load_detail(item):
                        mark = len(sniffed)
                        result = await _load_real_page(
                            page, item["listingUrl"], poll_seconds,
                            budget_s=DETAIL_TIMEOUT_S,
                            is_real=_is_real_detail_page,
                        )
                        if sniff:
                            await _log_sniffed_responses(
                                item["id"], sniffed[mark:], log)
                        return result

                    detail_counts = await _enrich_details_and_push(
                        collected,
                        load_detail=_load_detail,
                        push=push,
                        log=log,
                        delay_s=delay_s,
                        liveness=lambda: _browser_liveness(browser, page),
                    )
                finally:
                    sniff_on = False
            else:
                for item in collected:
                    await push(item)
        finally:
            await page.close()
            if context is not None:
                await context.close()

    return {
        "items": len(collected),
        "pagesLoaded": pages_loaded,
        "resultCount": result_count,
        "locationIdentifier": location_id,
        "detailsAttempted": detail_counts["attempted"],
        "detailsLoaded": detail_counts["loaded"],
        "detailsWithHistory": detail_counts["with_history"],
        "detailsNoHistory": detail_counts["no_history"],
        "detailsParseMissed": detail_counts["parse_missed"],
        "detailsNoNextData": detail_counts["no_next_data"],
        "detailsChallenged": detail_counts["challenged"],
        "detailsFailed": detail_counts["failed"],
    }


async def send_notifications(actor_input: dict, pushed: list[dict], changes: dict, new_or_changed: list[dict]) -> None:
    """Post the alert set to webhook / Slack / Telegram (independent
    channels; a failure in one never blocks the others or the run)."""
    if not new_or_changed:
        return
    location = (actor_input.get("location") or "").strip()
    run_url = build_run_url()
    webhook_url = actor_input.get("webhookUrl")
    if webhook_url:
        headers = {"Content-Type": "application/json"}
        headers.update(actor_input.get("webhookHeaders") or {})
        if post_webhook(
            webhook_url,
            {
                "source": "rightmove-property-monitor",
                "newOrChanged": len(new_or_changed),
                "total": len(pushed),
                "items": new_or_changed,
            },
            headers,
        ):
            Actor.log.info("Webhook notification sent.")
        else:
            Actor.log.warning("webhook failed (ignored)")
    slack_url = actor_input.get("slackWebhookUrl")
    if slack_url:
        chunks = build_slack_messages(
            new_or_changed, len(new_or_changed), run_url, location, changes
        )
        if _post_chunks(lambda t: post_slack(slack_url, t), chunks):
            msg = "Slack notification sent"
            if len(chunks) > 1:
                msg += f" ({len(chunks)} messages)"
            Actor.log.info(msg + ".")
        else:
            Actor.log.warning("Slack notification failed (ignored)")
    telegram_token = actor_input.get("telegramBotToken")
    telegram_chat_id = actor_input.get("telegramChatId")
    if telegram_token or telegram_chat_id:
        if not (telegram_token and telegram_chat_id):
            Actor.log.warning(
                "Telegram needs both telegramBotToken and telegramChatId; "
                "only one is set, skipping Telegram."
            )
        else:
            chunks = build_telegram_messages(
                new_or_changed, len(new_or_changed), run_url, location, changes
            )
            if _post_chunks(
                lambda t: post_telegram(telegram_token, telegram_chat_id, t),
                chunks,
            ):
                msg = "Telegram notification sent"
                if len(chunks) > 1:
                    msg += f" ({len(chunks)} messages)"
                Actor.log.info(msg + ".")
            else:
                Actor.log.warning("Telegram notification failed (ignored)")


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        # No setdefault() on actor_input fields, and no "default" on any
        # array field in input_schema.json: a schema "default" on an
        # array makes the platform rewrite a pasted empty array, and a
        # code setdefault would silently change an API/timer caller's
        # input. (Same lesson as the US registry Actor, 2026-11-28.)
        # The only setdefault() calls in this file are inside
        # apply_proxy_defaults(), which fills the *proxy sub-object*
        # at runtime from the verified probe — the platform never
        # rewrites those.

        pushed: list[dict] = []

        async def push(item: dict) -> None:
            pushed.append(item)
            await Actor.push_data(item)

        # Incremental state: named KV store, id -> last price.
        only_new = bool(actor_input.get("onlyNew"))
        reset_state = bool(actor_input.get("resetState"))
        store = None
        seen_prices: dict = {}
        if only_new:
            store = await Actor.open_key_value_store(name=STATE_STORE_NAME)
            if reset_state:
                await store.set_value("seen-prices", {})
            else:
                seen_prices = await store.get_value("seen-prices") or {}

        result = await run_browser(
            actor_input, push, lambda msg: Actor.log.info(msg)
        )

        if only_new and store is not None:
            new_or_changed, changes = compute_new_or_changed(pushed, seen_prices)
            await store.set_value("seen-prices", seen_prices)
            Actor.log.info(
                f"onlyNew: {len(new_or_changed)} new/changed of {len(pushed)} total"
            )
            await send_notifications(actor_input, pushed, changes, new_or_changed)

        Actor.log.info(
            f"Done: {result['items']} listings pushed "
            f"({result['pagesLoaded']} pages, resultCount={result['resultCount']})."
        )


if __name__ == "__main__":
    asyncio.run(main())
