"""Unit tests for the Rightmove Property Monitor Actor (pure functions
only — the live browser path can only run on the Apify platform).

Run: python -m unittest discover -s tests -v
"""
import asyncio
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.main import (  # noqa: E402
    DETAIL_OUTCOME_CHALLENGE,
    DETAIL_OUTCOME_LOAD_FAILED,
    DETAIL_OUTCOME_NO_HISTORY,
    DETAIL_OUTCOME_NO_NEXT_DATA,
    DETAIL_OUTCOME_OK,
    DETAIL_OUTCOME_PARSE_MISSED,
    DETAIL_STAGE_BUDGET_S,
    DETAIL_TIMEOUT_S,
    DETAIL_HARD_TIMEOUT_GRACE_S,
    KNOWN_LOCATION_IDENTIFIERS,
    TYPEAHEAD_API_TIMEOUT_MS,
    _camoufox_launch_kwargs,
    _browser_liveness,
    _challenge_present,
    _detail_evidence_suffix,
    _enrich_details_and_push,
    _extract_next_data,
    _failed_detail_diagnosis,
    _format_detail_log,
    _format_detail_structure_log,
    _format_sniffed_response_log,
    _is_real_detail_page,
    _is_real_page,
    _is_unblocker_proxy,
    _load_real_page,
    _log_sniffed_responses,
    _normalize_typeahead_query,
    _parse_typeahead_body,
    _sniffed_response_url,
    _summarize_json_body,
    _TypeaheadFailure,
    apply_proxy_defaults,
    build_search_url,
    build_slack_messages,
    build_telegram_messages,
    compute_new_or_changed,
    dedupe_items,
    diagnose_detail_page,
    diagnose_detail_page_structure,
    enrich_from_detail,
    extract_search_listings,
    find_price_history_lists,
    find_result_count,
    is_location_identifier,
    lookup_known_location_identifier,
    normalize_price_history,
    normalize_property,
    original_price_from_history,
    parse_detail_html,
    parse_detail_html_with_diagnosis,
    parse_detail_next_data,
    parse_gbp_amount,
    parse_typeahead_payload,
    passes_filters,
    pick_typeahead_suggestion,
    price_of_listing,
    resolve_location_identifier,
)

RM_BLOCKED = (
    "<html><head><title>403 Forbidden</title></head><body>"
    "<h1>Error 54113</h1><p>Varnish cache server</p>"
    "</body></html>"
)


def _next_data_html(payload):
    blob = json.dumps(payload)
    return (
        "<html><head><title>Properties For Sale in London | Rightmove</title>"
        '<script id="__NEXT_DATA__" type="application/json">'
        + blob
        + "</script></head><body></body></html>"
    )


def _search_html(properties, **extra):
    search_results = {"properties": properties}
    search_results.update(extra)
    return _next_data_html(
        {"props": {"pageProps": {"searchResults": search_results}}}
    )


RM_PROP_A = {
    "id": 12345678,
    "price": {"amount": 550000,
              "displayPrices": [{"displayPrice": "£550,000"}]},
    "bedrooms": 2,
    "bathrooms": 1,
    "propertyType": "Flat",
    "displayAddress": "Camden High Street, London NW1",
    "propertyUrl": "/properties/12345678",
    "images": [{"srcUrl": "https://media.rightmove.co.uk/a.jpg"},
               {"srcUrl": "https://media.rightmove.co.uk/b.jpg"}],
    "latitude": 51.5416,
    "longitude": -0.1441,
}
RM_PROP_B = {
    "id": 87654321,
    "price": {"amount": 725000},
    "bedrooms": 3,
    "bathrooms": 2,
    "propertyType": "Terraced",
    "displayAddress": "Regent's Park Road, London NW1",
    "propertyUrl": "/properties/87654321",
    "latitude": 51.5390,
    "longitude": -0.1465,
}
# A promoted/featured repeat of A (same id, as the 25th item on a
# 24-per-page search page would be).
RM_PROP_A_PROMOTED = dict(RM_PROP_A, propertyUrl="/properties/12345678")


def _page_of(n, start_id=10000000):
    """n realistic listings with distinct ids."""
    out = []
    for i in range(n):
        prop = dict(RM_PROP_A)
        prop = {**prop, "id": start_id + i,
                "propertyUrl": f"/properties/{start_id + i}",
                "price": {"amount": 500000 + i * 1000}}
        out.append(prop)
    return out


class TestProxyDefaults(unittest.TestCase):
    def test_default_is_residential_gb(self):
        cfg = apply_proxy_defaults({})
        self.assertTrue(cfg["useApifyProxy"])
        self.assertEqual(cfg["apifyProxyGroups"], ["RESIDENTIAL"])
        self.assertEqual(cfg["apifyProxyCountry"], "GB")

    def test_unblocker_gets_no_country(self):
        cfg = apply_proxy_defaults({"apifyProxyGroups": ["UNBLOCKER"]})
        self.assertNotIn("apifyProxyCountry", cfg)

    def test_caller_value_never_replaced(self):
        cfg = apply_proxy_defaults({
            "apifyProxyGroups": ["RESIDENTIAL"],
            "apifyProxyCountry": "DE",
        })
        self.assertEqual(cfg["apifyProxyCountry"], "DE")

    def test_proxy_urls_bypass_defaults(self):
        cfg = apply_proxy_defaults({"proxyUrls": ["http://u:p@h:1"]})
        self.assertNotIn("apifyProxyGroups", cfg)


class TestUnblockerDetection(unittest.TestCase):
    def test_unblocker_true(self):
        self.assertTrue(_is_unblocker_proxy(
            "http://groups-UNBLOCKER:pass@proxy.apify.com:8000"))
        self.assertTrue(_is_unblocker_proxy(
            "http://groups-unblocker:pass@proxy.apify.com:8000"))

    def test_others_false(self):
        self.assertFalse(_is_unblocker_proxy(
            "http://groups-RESIDENTIAL:pass@proxy.apify.com:8000"))
        self.assertFalse(_is_unblocker_proxy(None))
        self.assertFalse(_is_unblocker_proxy(""))


class TestLaunchKwargs(unittest.TestCase):
    def test_residential_geoip_on(self):
        kw = _camoufox_launch_kwargs(
            "http://groups-RESIDENTIAL:pass@proxy.apify.com:8000")
        self.assertTrue(kw["geoip"])
        self.assertEqual(kw["headless"], "virtual")
        self.assertTrue(kw["humanize"])
        self.assertFalse(kw["canvas_noise"])
        self.assertEqual(kw["proxy"]["server"], "http://proxy.apify.com:8000")
        self.assertEqual(kw["proxy"]["username"], "groups-RESIDENTIAL")
        self.assertEqual(kw["proxy"]["password"], "pass")

    def test_unblocker_geoip_off(self):
        kw = _camoufox_launch_kwargs(
            "http://groups-UNBLOCKER:pass@proxy.apify.com:8000")
        self.assertFalse(kw["geoip"])

    def test_no_proxy_no_proxy_key(self):
        kw = _camoufox_launch_kwargs(None)
        self.assertNotIn("proxy", kw)
        self.assertTrue(kw["geoip"])


class TestChallengeDetection(unittest.TestCase):
    def test_varnish_error_54113(self):
        self.assertTrue(_challenge_present(RM_BLOCKED, "403 Forbidden"))

    def test_generic_challenge_title(self):
        self.assertTrue(_challenge_present(
            "<html><body>Please verify you are a human</body></html>",
            "Just a moment..."))

    def test_real_page_clean(self):
        self.assertFalse(_challenge_present(
            _search_html([RM_PROP_A]),
            "Properties For Sale in London | Rightmove"))


class TestGbpParsing(unittest.TestCase):
    def test_pounds_with_comma_separator(self):
        self.assertEqual(parse_gbp_amount("£550,000"), 550000)
        self.assertEqual(parse_gbp_amount("£1,250,000"), 1250000)

    def test_bare_number_and_int(self):
        self.assertEqual(parse_gbp_amount("550000"), 550000)
        self.assertEqual(parse_gbp_amount(550000), 550000)

    def test_poa_is_none(self):
        self.assertIsNone(parse_gbp_amount("POA"))
        self.assertIsNone(parse_gbp_amount("Price on application"))
        self.assertIsNone(parse_gbp_amount(None))
        self.assertIsNone(parse_gbp_amount(""))

    def test_price_of_listing_nested(self):
        amount, display = price_of_listing(RM_PROP_A)
        self.assertEqual(amount, 550000)
        self.assertEqual(display, "£550,000")

    def test_price_of_listing_flat_string(self):
        amount, display = price_of_listing({"price": "£725,000"})
        self.assertEqual(amount, 725000)

    def test_price_of_listing_missing(self):
        amount, display = price_of_listing({"id": 1})
        self.assertIsNone(amount)
        self.assertIsNone(display)


class TestNextDataExtraction(unittest.TestCase):
    def test_counts_listings_from_next_data(self):
        listings, count, ok = extract_search_listings(
            _search_html([RM_PROP_A, RM_PROP_B], resultCount=1234))
        self.assertTrue(ok)
        self.assertEqual(len(listings), 2)
        self.assertEqual(count, 1234)
        self.assertEqual(listings[0]["id"], 12345678)

    def test_empty_properties_is_zero_not_error(self):
        listings, count, ok = extract_search_listings(
            _search_html([], resultCount=0))
        self.assertTrue(ok)
        self.assertEqual(listings, [])
        self.assertEqual(count, 0)

    def test_no_next_data(self):
        listings, count, ok = extract_search_listings(
            "<html><head><title>x</title></head><body></body></html>")
        self.assertFalse(ok)
        self.assertEqual(listings, [])
        self.assertIsNone(count)

    def test_malformed_next_data(self):
        html = (
            "<html><head>"
            '<script id="__NEXT_DATA__" type="application/json">{not json</script>'
            "</head><body></body></html>"
        )
        listings, count, ok = extract_search_listings(html)
        self.assertFalse(ok)
        self.assertEqual(listings, [])

    def test_nested_properties_fallback(self):
        html = _next_data_html({"props": {"pageProps": {"other": {
            "properties": [RM_PROP_A, RM_PROP_B]}}}})
        listings, count, ok = extract_search_listings(html)
        self.assertTrue(ok)
        self.assertEqual(len(listings), 2)

    def test_blocked_page_not_real(self):
        self.assertFalse(_is_real_page(RM_BLOCKED, "403 Forbidden"))

    def test_real_page_with_next_data(self):
        self.assertTrue(_is_real_page(
            _search_html([RM_PROP_A]),
            "Properties For Sale in London | Rightmove"))


class TestResultCount(unittest.TestCase):
    def test_result_count_primary(self):
        self.assertEqual(find_result_count({"resultCount": 1234}), 1234)

    def test_result_count_sibling_keys(self):
        # resultCount was NOT found on the probe trial page; every
        # plausible sibling name must be tried.
        for key in ("totalResults", "resultsCount", "count",
                    "numberOfProperties", "totalCount"):
            with self.subTest(key=key):
                self.assertEqual(find_result_count({key: 77}), 77)

    def test_result_count_prefers_first_candidate(self):
        self.assertEqual(
            find_result_count({"resultCount": 10, "totalResults": 20}), 10)

    def test_result_count_none_when_absent(self):
        self.assertIsNone(find_result_count({"properties": []}))
        self.assertIsNone(find_result_count(None))
        self.assertIsNone(find_result_count({}))

    def test_result_count_bool_is_not_a_count(self):
        self.assertIsNone(find_result_count({"resultCount": True}))


class TestNormalizeProperty(unittest.TestCase):
    def test_field_order_and_values(self):
        item = normalize_property(RM_PROP_A)
        self.assertEqual(list(item.keys()), [
            "id", "title", "price", "currency", "originalPrice",
            "propertyType", "bedrooms", "bathrooms", "sizeSqft",
            "tenure", "location", "listingUrl", "imageUrl", "images",
            "priceHistory", "soldPrice", "description", "scrapedAt",
        ])
        self.assertEqual(item["id"], "12345678")
        self.assertEqual(item["title"], "Camden High Street, London NW1")
        self.assertEqual(item["price"], 550000)
        self.assertEqual(item["currency"], "GBP")
        self.assertIsNone(item["originalPrice"])
        self.assertEqual(item["propertyType"], "Flat")
        self.assertEqual(item["bedrooms"], 2)
        self.assertEqual(item["bathrooms"], 1)
        self.assertEqual(item["location"], "Camden High Street, London NW1")
        self.assertEqual(item["listingUrl"],
                         "https://www.rightmove.co.uk/properties/12345678")
        self.assertEqual(item["imageUrl"], "https://media.rightmove.co.uk/a.jpg")
        self.assertEqual(len(item["images"]), 2)
        self.assertEqual(item["priceHistory"], [])
        self.assertIsNone(item["soldPrice"])
        self.assertIsNotNone(item["scrapedAt"])

    def test_missing_price_stays_none(self):
        item = normalize_property({"id": 5, "displayAddress": "Somewhere"})
        self.assertIsNone(item["price"])
        self.assertIsNone(item["originalPrice"])
        item_no_id = normalize_property({"displayAddress": "Somewhere"})
        self.assertIsNone(item_no_id["listingUrl"])

    def test_listing_url_built_from_id(self):
        item = normalize_property({"id": 999, "displayAddress": "X"})
        self.assertEqual(item["listingUrl"],
                         "https://www.rightmove.co.uk/properties/999")


class TestPriceHistory(unittest.TestCase):
    def test_normalize_entries(self):
        history = normalize_price_history([
            {"date": "2026-10-01", "price": "£600,000"},
            {"date": "2026-11-01", "price": 550000, "label": "Reduced"},
        ])
        self.assertEqual(history, [
            {"date": "2026-10-01", "price": 600000, "label": None},
            {"date": "2026-11-01", "price": 550000, "label": "Reduced"},
        ])

    def test_entries_without_price_dropped(self):
        history = normalize_price_history([
            {"date": "2026-10-01", "price": "POA"},
            {"date": "2026-11-01", "price": 550000},
        ])
        self.assertEqual(len(history), 1)

    def test_wrapped_dict(self):
        history = normalize_price_history(
            {"history": [{"date": "2026-01-01", "price": 700000}]})
        self.assertEqual(len(history), 1)

    def test_original_price_on_drop(self):
        history = normalize_price_history([
            {"date": "2026-10-01", "price": 600000},
            {"date": "2026-11-01", "price": 550000},
        ])
        self.assertEqual(original_price_from_history(history, 550000), 600000)

    def test_original_price_none_without_drop(self):
        history = normalize_price_history([
            {"date": "2026-10-01", "price": 550000},
        ])
        self.assertIsNone(original_price_from_history(history, 550000))
        self.assertIsNone(original_price_from_history([], 550000))


class TestDedupAndPaging(unittest.TestCase):
    def test_25th_promoted_repeat_deduped(self):
        # 24 real listings + the same id once more as a promoted slot.
        page = _page_of(24) + [dict(_page_of(1)[0])]
        items = [normalize_property(p) for p in page]
        self.assertEqual(len(items), 25)
        deduped = dedupe_items(items)
        self.assertEqual(len(deduped), 24)
        self.assertEqual(len({i["id"] for i in deduped}), 24)

    def test_same_id_across_pages_deduped(self):
        a = normalize_property(RM_PROP_A)
        b = normalize_property(RM_PROP_B)
        self.assertEqual(len(dedupe_items([a, b, a])), 2)

    def test_id_less_records_kept(self):
        a = normalize_property({"displayAddress": "No id here"})
        self.assertEqual(len(dedupe_items([a, a])), 2)

    def test_search_url_index_steps_by_24(self):
        base = build_search_url("REGION^87490", {}, index=0)
        self.assertIn("index=0", base)
        self.assertIn("locationIdentifier=REGION%5E87490", base)
        page2 = build_search_url("REGION^87490", {}, index=24)
        self.assertIn("index=24", page2)
        page3 = build_search_url("REGION^87490", {}, index=48)
        self.assertIn("index=48", page3)

    def test_search_url_carries_filters_and_sort(self):
        url = build_search_url("REGION^87490", {
            "propertyType": "flat", "bedroomsMin": 2,
            "priceMin": 300000, "priceMax": 600000, "sortBy": "6",
        }, index=0)
        self.assertIn("propertyTypes=flat", url)
        self.assertIn("minBedrooms=2", url)
        self.assertIn("minPrice=300000", url)
        self.assertIn("maxPrice=600000", url)
        self.assertIn("sortType=6", url)

    def test_search_url_no_sort_when_empty(self):
        url = build_search_url("REGION^87490", {"sortBy": ""}, index=0)
        self.assertNotIn("sortType", url)


class TestFilters(unittest.TestCase):
    def test_price_bounds(self):
        item = normalize_property(RM_PROP_A)  # £550,000
        self.assertTrue(passes_filters(item, {}))
        self.assertFalse(passes_filters(item, {"priceMin": 600000}))
        self.assertFalse(passes_filters(item, {"priceMax": 500000}))
        self.assertTrue(passes_filters(
            item, {"priceMin": 500000, "priceMax": 600000}))

    def test_bedrooms_min(self):
        item = normalize_property(RM_PROP_A)  # 2 beds
        self.assertTrue(passes_filters(item, {"bedroomsMin": 2}))
        self.assertFalse(passes_filters(item, {"bedroomsMin": 3}))

    def test_property_type(self):
        item = normalize_property(RM_PROP_A)  # Flat
        self.assertTrue(passes_filters(item, {"propertyType": "flat"}))
        self.assertFalse(passes_filters(item, {"propertyType": "detached"}))
        # A listing with no type stated is kept (missing != mismatch).
        no_type = normalize_property({"id": 1, "price": {"amount": 100}})
        self.assertTrue(passes_filters(no_type, {"propertyType": "flat"}))

    def test_missing_price_kept_under_price_bounds(self):
        item = normalize_property({"id": 1, "displayAddress": "X"})
        self.assertTrue(passes_filters(item, {"priceMin": 100000}))


class TestLocationResolution(unittest.TestCase):
    def test_identifier_passthrough(self):
        self.assertTrue(is_location_identifier("REGION^87490"))
        self.assertTrue(is_location_identifier("POSTCODE^1234567"))
        self.assertFalse(is_location_identifier("London"))
        self.assertFalse(is_location_identifier(""))
        self.assertFalse(is_location_identifier(None))

    def test_parse_typeahead_list(self):
        data = [
            {"locationIdentifier": "REGION^87490",
             "displayName": "London, Greater London"},
            {"locationIdentifier": "REGION^123",
             "displayName": "London Bridge"},
            {"displayName": "No id here"},
        ]
        parsed = parse_typeahead_payload(data)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["locationIdentifier"], "REGION^87490")

    def test_parse_typeahead_wrapped_dict(self):
        parsed = parse_typeahead_payload({"suggestions": [
            {"locationIdentifier": "REGION^87490", "displayName": "London"}]})
        self.assertEqual(len(parsed), 1)

    def test_parse_typeahead_los_matches(self):
        # The live LOS endpoint shape: {"matches": [{"type", "id"}]}.
        # The identifier is composed as f"{type}^{id}".
        parsed = parse_typeahead_payload({"matches": [
            {"type": "REGION", "id": 87490,
             "displayName": "London, Greater London"},
            {"type": "REGION", "id": 92824,
             "displayName": "Central London, Greater London"},
            {"type": "REGION", "displayName": "No id here"},
            {"id": 1, "displayName": "No type here"},
            {"displayName": "Neither here"},
        ]})
        self.assertEqual(
            [p["locationIdentifier"] for p in parsed],
            ["REGION^87490", "REGION^92824"])
        self.assertEqual(parsed[0]["displayName"], "London, Greater London")

    def test_normalize_typeahead_query_strips_punctuation(self):
        # Punctuation breaks the LOS endpoint (HTTP 400).
        self.assertEqual(
            _normalize_typeahead_query("Camden Town!"), "Camden Town")
        self.assertEqual(
            _normalize_typeahead_query("  St.  Albans "), "St Albans")
        self.assertEqual(_normalize_typeahead_query("London"), "London")

    def test_parse_body_empty_raises_named_failure_not_json_error(self):
        # Regression: the 2026-11-28 trial died on a bare
        # JSONDecodeError from an empty 2xx body. The failure must be
        # a _TypeaheadFailure (not a ValueError) naming the empty body.
        for body in ("", "   ", None):
            with self.assertRaises(_TypeaheadFailure) as ctx:
                _parse_typeahead_body(
                    body, source="probe", status=200,
                    content_type="application/json")
            self.assertIn("empty body", str(ctx.exception))
        self.assertFalse(issubclass(_TypeaheadFailure, ValueError))

    def test_parse_body_xml_and_invalid_json_raise_named_failure(self):
        with self.assertRaises(_TypeaheadFailure) as ctx:
            _parse_typeahead_body(
                "<html><title>403 Forbidden</title></html>",
                source="probe", status=200, content_type="text/html")
        self.assertIn("non-JSON", str(ctx.exception))
        with self.assertRaises(_TypeaheadFailure) as ctx:
            _parse_typeahead_body(
                "{not json", source="probe", status=200,
                content_type="application/json")
        self.assertIn("invalid JSON", str(ctx.exception))
        self.assertIn("{not json", str(ctx.exception))

    def test_parse_body_valid_json_returns_suggestions(self):
        parsed = _parse_typeahead_body(
            json.dumps({"matches": [{"type": "REGION", "id": 87490,
                                     "displayName": "London"}]}),
            source="probe", status=200, content_type="application/json")
        self.assertEqual(parsed[0]["locationIdentifier"], "REGION^87490")
        self.assertEqual(
            _parse_typeahead_body(
                "[]", source="probe", status=200,
                content_type="application/json"),
            [])

    def test_pick_exact_match_first(self):
        suggestions = [
            {"locationIdentifier": "REGION^1", "displayName": "London Bridge"},
            {"locationIdentifier": "REGION^87490", "displayName": "London"},
        ]
        picked = pick_typeahead_suggestion(suggestions, "London")
        self.assertEqual(picked["locationIdentifier"], "REGION^87490")

    def test_pick_prefix_then_contains_then_first(self):
        suggestions = [
            {"locationIdentifier": "REGION^1", "displayName": "Greater London"},
            {"locationIdentifier": "REGION^2", "displayName": "London, UK"},
        ]
        picked = pick_typeahead_suggestion(suggestions, "London")
        self.assertEqual(picked["locationIdentifier"], "REGION^2")
        self.assertIsNone(pick_typeahead_suggestion([], "London"))


LONDON_TYPEAHEAD_PAYLOAD = json.dumps([
    {"locationIdentifier": "REGION^87490",
     "displayName": "London, Greater London"},
    {"locationIdentifier": "REGION^92824",
     "displayName": "Central London, Greater London"},
])

# Same suggestions in the live LOS endpoint shape.
LONDON_TYPEAHEAD_LOS_PAYLOAD = json.dumps({"matches": [
    {"type": "REGION", "id": 87490,
     "displayName": "London, Greater London"},
    {"type": "REGION", "id": 92824,
     "displayName": "Central London, Greater London"},
]})

LOS_TYPEAHEAD_URL = (
    "https://los.rightmove.co.uk/typeahead"
    "?query=London%20Bridge&limit=10&exclude=STREET"
)
LEGACY_TYPEAHEAD_URL = (
    "https://www.rightmove.co.uk/typeahead/uknostreet/London%20Bridge.json"
)


class _FakeAPIResponse:
    """Stand-in for Playwright's APIResponse (``ok`` + async ``text``)."""

    def __init__(self, status, text, headers=None):
        self.status = status
        self._text = text
        self.headers = headers or {}

    @property
    def ok(self):
        return 200 <= self.status < 300

    async def text(self):
        return self._text


class _FakeAPIRequest:
    """Stand-in for ``page.context.request`` (async ``get``).

    ``response`` answers every URL; ``by_url`` answers per URL
    (a per-URL entry wins, falling back to ``response``).
    ``sequence`` answers per URL from a list, in order — one entry
    per call (a list entry wins over ``by_url`` / ``response``);
    used to model "first call 403, warmed retry 200". A sequence
    entry that is an exception instance is raised instead of
    returned (round 5: models the warmed retry timing out).
    ``timeouts`` records the ``timeout`` kwarg of every call, in
    order, so tests can assert the warmed retry's explicit 30s.
    """

    def __init__(self, response=None, by_url=None, exc=None, sequence=None):
        self.response = response
        self.by_url = by_url or {}
        self.sequence = {url: list(v) for url, v in (sequence or {}).items()}
        self.exc = exc
        self.calls = []
        self.timeouts = []

    async def get(self, url, headers=None, timeout=None):
        self.calls.append((url, headers or {}))
        self.timeouts.append(timeout)
        if self.exc is not None:
            raise self.exc
        queued = self.sequence.get(url)
        if queued:
            entry = queued.pop(0)
            if isinstance(entry, BaseException):
                raise entry
            return entry
        return self.by_url.get(url, self.response)


class _FakePage:
    """Minimal Playwright page: context.request + goto + evaluate."""

    def __init__(self, api_request=None, evaluate_payload=None,
                 evaluate_exc=None):
        self.context = (
            type("Ctx", (), {"request": api_request})()
            if api_request is not None else None
        )
        self._evaluate_payload = evaluate_payload
        self._evaluate_exc = evaluate_exc
        self.goto_calls = []
        self.evaluate_calls = []

    async def goto(self, url, wait_until=None, timeout=None):
        self.goto_calls.append(url)

    async def evaluate(self, script, arg=None):
        self.evaluate_calls.append((script, arg))
        if self._evaluate_exc is not None:
            raise self._evaluate_exc
        return self._evaluate_payload


class TestResolveLocationIdentifier(unittest.TestCase):
    """resolve_location_identifier against fake pages.

    Covers the 2026-11-28 trial failures: round 1, the old code ran
    fetch() from a fresh about:blank page, which fails CORS on every
    run (Firefox: "NetworkError when attempting to fetch resource");
    round 2, the legacy www typeahead endpoint answered HTTP 2xx
    with an empty (non-JSON) body and the unguarded json.loads
    raised a bare JSONDecodeError. The fix queries the LOS endpoint
    via page.context.request first, falls back to the legacy endpoint
    over the same API path, then to a same-origin fetch — and a bad
    payload on any path is a recorded, diagnosable failure, never a
    crash.
    """

    def _resolve(self, page, location="London Bridge", location_identifier=None):
        return asyncio.run(resolve_location_identifier(
            page, location, location_identifier))

    def test_unmapped_area_resolves_via_los_api_request(self):
        # "London Bridge" is deliberately NOT in the built-in map
        # (only "London" is), so this exercises the typeahead path.
        # The fixture suggestions are London ones; the pick falls
        # back to the first suggestion (no exact/prefix/contains
        # match for "London Bridge").
        page = _FakePage(api_request=_FakeAPIRequest(
            response=_FakeAPIResponse(200, LONDON_TYPEAHEAD_LOS_PAYLOAD)))
        self.assertEqual(self._resolve(page), "REGION^87490")
        url, headers = page.context.request.calls[0]
        self.assertEqual(url, LOS_TYPEAHEAD_URL)
        self.assertEqual(headers.get("Accept"), "application/json")
        self.assertEqual(page.goto_calls, [])  # no navigation needed

    def test_empty_body_on_los_falls_through_to_legacy_api(self):
        # Regression test for the 2026-11-28 trial crash (exit 91):
        # a 200 with an empty body must NOT raise JSONDecodeError —
        # resolution falls through to the legacy endpoint and succeeds.
        page = _FakePage(api_request=_FakeAPIRequest(by_url={
            LOS_TYPEAHEAD_URL: _FakeAPIResponse(
                200, "", {"content-type": "application/json"}),
            LEGACY_TYPEAHEAD_URL: _FakeAPIResponse(
                200, LONDON_TYPEAHEAD_PAYLOAD),
        }))
        self.assertEqual(self._resolve(page), "REGION^87490")
        self.assertEqual(
            [url for url, _ in page.context.request.calls],
            [LOS_TYPEAHEAD_URL, LEGACY_TYPEAHEAD_URL])
        self.assertEqual(page.goto_calls, [])

    def test_xml_body_on_los_falls_through_to_legacy_api(self):
        # Same crash class, XML body instead of empty (the LOS
        # endpoint answers XML without Accept: application/json).
        page = _FakePage(api_request=_FakeAPIRequest(by_url={
            LOS_TYPEAHEAD_URL: _FakeAPIResponse(
                200, "<html><title>Forbidden</title></html>",
                {"content-type": "text/html"}),
            LEGACY_TYPEAHEAD_URL: _FakeAPIResponse(
                200, LONDON_TYPEAHEAD_LOS_PAYLOAD),
        }))
        self.assertEqual(self._resolve(page), "REGION^87490")

    def test_los_403_then_legacy_api_succeeds(self):
        page = _FakePage(api_request=_FakeAPIRequest(by_url={
            LOS_TYPEAHEAD_URL: _FakeAPIResponse(403, "<html>Forbidden</html>"),
            LEGACY_TYPEAHEAD_URL: _FakeAPIResponse(
                200, LONDON_TYPEAHEAD_LOS_PAYLOAD),
        }))
        self.assertEqual(self._resolve(page), "REGION^87490")
        self.assertEqual(page.goto_calls, [])

    def test_falls_back_to_same_origin_fetch_when_api_request_raises(self):
        page = _FakePage(
            api_request=_FakeAPIRequest(exc=RuntimeError("boom")),
            evaluate_payload={"status": 200,
                              "text": LONDON_TYPEAHEAD_LOS_PAYLOAD})
        self.assertEqual(
            self._resolve(page, location="London Bridge"), "REGION^87490")
        self.assertEqual(page.goto_calls, ["https://www.rightmove.co.uk/"])
        self.assertEqual(len(page.evaluate_calls), 1)

    def test_api_http_403_then_fallback_succeeds(self):
        page = _FakePage(
            api_request=_FakeAPIRequest(
                response=_FakeAPIResponse(403, "<html>Forbidden</html>")),
            evaluate_payload={"status": 200,
                              "text": LONDON_TYPEAHEAD_PAYLOAD})
        self.assertEqual(self._resolve(page), "REGION^87490")

    def test_no_match_on_all_paths_raises_clear_error(self):
        page = _FakePage(
            api_request=_FakeAPIRequest(
                response=_FakeAPIResponse(200, "[]")),
            evaluate_payload={"status": 200, "text": "[]"})
        with self.assertRaises(ValueError) as ctx:
            self._resolve(page)
        self.assertIn("no area matching 'London Bridge'", str(ctx.exception))
        self.assertIn("locationIdentifier", str(ctx.exception))

    def test_both_paths_fail_raises_clear_error_with_both_causes(self):
        # Mimics the trial: in-page fetch from about:blank rejects
        # (Firefox reports it as a NetworkError).
        page = _FakePage(
            api_request=_FakeAPIRequest(exc=ConnectionError("boom")),
            evaluate_exc=TypeError(
                "NetworkError when attempting to fetch resource."))
        with self.assertRaises(ValueError) as ctx:
            self._resolve(page)
        msg = str(ctx.exception)
        self.assertIn("Could not resolve area 'London Bridge'", msg)
        self.assertIn("locationIdentifier", msg)
        self.assertIn("API request", msg)
        self.assertIn("same-origin fetch", msg)
        self.assertIn("NetworkError", msg)

    def test_explicit_identifier_and_raw_identifier_skip_fetch(self):
        api_request = _FakeAPIRequest(
            response=_FakeAPIResponse(200, LONDON_TYPEAHEAD_PAYLOAD))
        page = _FakePage(api_request=api_request)
        self.assertEqual(
            self._resolve(page, location_identifier="REGION^904"),
            "REGION^904")
        self.assertEqual(self._resolve(page, location="REGION^87490"),
                         "REGION^87490")
        self.assertEqual(api_request.calls, [])


class TestKnownLocationIdentifiers(unittest.TestCase):
    """Round 3: built-in map + warmed LOS retry + identifier-only runs.

    The 2026-11-28 re-trial (build 0.0.3, residential GB) got HTTP
    403 from BOTH typeahead hosts and an HTML page from the
    same-origin legacy fetch — so a city the Actor already knows
    must resolve with no network call at all, and a run carrying
    only locationIdentifier must be submittable (location is no
    longer a required schema field).
    """

    def _resolve(self, page, location="London", location_identifier=None):
        return asyncio.run(resolve_location_identifier(
            page, location, location_identifier))

    def test_map_lookup_confirmed_cities(self):
        self.assertEqual(
            lookup_known_location_identifier("London"), "REGION^87490")
        self.assertEqual(
            lookup_known_location_identifier("Bristol"), "REGION^219")
        self.assertEqual(
            lookup_known_location_identifier("Camden Town"), "REGION^85262")

    def test_map_lookup_case_and_punctuation_insensitive(self):
        self.assertEqual(
            lookup_known_location_identifier("LONDON"), "REGION^87490")
        self.assertEqual(
            lookup_known_location_identifier("  london  "), "REGION^87490")
        self.assertEqual(
            lookup_known_location_identifier("Camden Town!"), "REGION^85262")

    def test_map_lookup_unknown_city_is_none(self):
        # Round 4: Manchester and Edinburgh ARE mapped now, so the
        # unknown examples move to cities with no confirmed value:
        # York and Sheffield. (Round 5: plain "Leeds" IS mapped
        # now — REGION^787 from the LOS XML response — so it no
        # longer belongs in this list. Round 6: plain "York" IS
        # mapped now — REGION^1498 from the 2026-11-28 UNBLOCKER
        # LOS XML response — so it no longer belongs here either.
        # Sheffield is the remaining unmapped example.)
        self.assertIsNone(lookup_known_location_identifier("Sheffield"))
        self.assertIsNone(lookup_known_location_identifier(""))
        self.assertIsNone(lookup_known_location_identifier(None))

    def test_london_resolves_with_no_network_at_all(self):
        # Any network use raises: the map path must not touch the
        # typeahead endpoints, so the re-trial's double-403 cannot
        # happen for a mapped city.
        page = _FakePage(
            api_request=_FakeAPIRequest(exc=RuntimeError("must not be called")),
            evaluate_exc=RuntimeError("must not be called"),
        )
        self.assertEqual(self._resolve(page), "REGION^87490")
        self.assertEqual(page.context.request.calls, [])
        self.assertEqual(page.goto_calls, [])

    def test_bristol_and_camden_town_resolve_with_no_network(self):
        for city, expected in (("Bristol", "REGION^219"),
                               ("Camden Town", "REGION^85262")):
            with self.subTest(city=city):
                page = _FakePage(
                    api_request=_FakeAPIRequest(
                        exc=RuntimeError("must not be called")),
                    evaluate_exc=RuntimeError("must not be called"),
                )
                self.assertEqual(self._resolve(page, location=city), expected)

    def test_explicit_identifier_wins_over_map(self):
        page = _FakePage(
            api_request=_FakeAPIRequest(exc=RuntimeError("must not be called")),
            evaluate_exc=RuntimeError("must not be called"),
        )
        self.assertEqual(
            self._resolve(page, location="London",
                          location_identifier="REGION^904"),
            "REGION^904")

    def test_unknown_city_still_goes_to_typeahead(self):
        # "Sheffield" is deliberately NOT in the map, so it still
        # exercises the typeahead path. (Round 5: this used to
        # exercise "Leeds" — Leeds is mapped now, REGION^787.
        # Round 6: it then exercised "York" — York is mapped now,
        # REGION^1498.)
        page = _FakePage(api_request=_FakeAPIRequest(
            response=_FakeAPIResponse(200, json.dumps({"matches": [
                {"type": "REGION", "id": 123,
                 "displayName": "Sheffield, South Yorkshire"}]}))))
        self.assertEqual(self._resolve(page, location="Sheffield"), "REGION^123")

    def test_empty_location_and_no_identifier_raises(self):
        page = _FakePage(api_request=None)
        with self.assertRaises(ValueError) as ctx:
            self._resolve(page, location="", location_identifier=None)
        self.assertIn("locationIdentifier", str(ctx.exception))

    def test_warmed_los_retry_succeeds_after_double_403_and_html_fetch(self):
        # The exact 2026-11-28 re-trial failure, then the round-3
        # path 4: LOS 403, legacy 403, same-origin fetch returns an
        # HTML page (200, non-JSON) — warmed LOS retry returns the
        # matches. One homepage navigation only (path 3's); the
        # retry re-uses the warmed session, it does not navigate.
        # NOTE (round 4): this test pins the CODE path only. On the
        # platform the warmed retry was DISPROVEN (build 0.0.4
        # Manchester re-trial: warmed retry also 403s — the 403 is
        # exit-IP reputation, not session-gating). The path stays
        # as a cheap fourth attempt; the error hint, not this path,
        # is the way out for an unmapped city.
        page = _FakePage(
            api_request=_FakeAPIRequest(sequence={
                LOS_TYPEAHEAD_URL: [
                    _FakeAPIResponse(403, "<html>Forbidden</html>"),
                    _FakeAPIResponse(200, LONDON_TYPEAHEAD_LOS_PAYLOAD),
                ],
                LEGACY_TYPEAHEAD_URL: [
                    _FakeAPIResponse(403, "<html>Forbidden</html>"),
                ],
            }),
            evaluate_payload={"status": 200,
                              "text": "<!DOCTYPE html><html></html>"},
        )
        self.assertEqual(
            self._resolve(page, location="London Bridge"), "REGION^87490")
        self.assertEqual(page.goto_calls, ["https://www.rightmove.co.uk/"])
        los_calls = [url for url, _ in page.context.request.calls
                     if url == LOS_TYPEAHEAD_URL]
        self.assertEqual(len(los_calls), 2)

    def test_warmed_retry_also_failing_names_all_four_paths(self):
        page = _FakePage(
            api_request=_FakeAPIRequest(
                response=_FakeAPIResponse(403, "<html>Forbidden</html>")),
            evaluate_payload={"status": 200,
                              "text": "<!DOCTYPE html><html></html>"},
        )
        with self.assertRaises(ValueError) as ctx:
            self._resolve(page, location="London Bridge")
        msg = str(ctx.exception)
        self.assertIn("Could not resolve area 'London Bridge'", msg)
        self.assertIn("los.rightmove.co.uk typeahead", msg)
        self.assertIn("legacy www typeahead", msg)
        self.assertIn("same-origin fetch", msg)
        self.assertIn("warmed API request", msg)
        self.assertIn("REGION^87490", msg)
        # Round 4: the hint must name the real ways out — a direct
        # identifier or the UNBLOCKER proxy group — not just the map.
        self.assertIn("UNBLOCKER", msg)


class TestInputSchemaRound3(unittest.TestCase):
    """Round 3 schema contract: location OR locationIdentifier."""

    def _load_schema(self):
        schema_path = os.path.join(
            os.path.dirname(__file__), "..", ".actor", "input_schema.json")
        with open(schema_path, encoding="utf-8") as fh:
            return json.load(fh)

    def test_location_not_required_identifier_only_run_allowed(self):
        schema = self._load_schema()
        self.assertNotIn("location", schema.get("required", []))
        self.assertIn("locationIdentifier", schema["properties"])
        self.assertIn("location", schema["properties"])

    def test_no_array_field_has_default(self):
        schema = self._load_schema()
        for name, prop in schema["properties"].items():
            if prop.get("type") == "array":
                self.assertNotIn("default", prop, name)


class TestKnownLocationIdentifiersRound4(unittest.TestCase):
    """Round 4: map grows 3 -> 12 areas; warmed retry disproven.

    The build 0.0.4 Manchester re-trial (2026-11-28) got 403 on the
    warmed LOS retry too, so the residential typeahead 403 is
    exit-IP reputation, not session-gating. The map is now the real
    way out for the cities it covers, and the failure hint must
    point at a direct identifier or the UNBLOCKER group. Every new
    value was read off a real Rightmove search URL whose page title
    names exactly that area (see KNOWN_LOCATION_IDENTIFIERS) — no
    value here is guessed.
    """

    def test_map_has_fourteen_entries_all_region_digits_format(self):
        # Round 4: 12 entries; round 5 adds Leeds (REGION^787) ->
        # 13; round 6 adds York (REGION^1498) -> 14.
        self.assertEqual(len(KNOWN_LOCATION_IDENTIFIERS), 14)
        for key, value in KNOWN_LOCATION_IDENTIFIERS.items():
            with self.subTest(city=key):
                # Same format as the three round-3 entries:
                # REGION^<digits>, nothing else.
                self.assertRegex(value, r"^REGION\^\d+$")
                self.assertEqual(
                    lookup_known_location_identifier(key), value)

    def test_round4_cities_lookup(self):
        expected = {
            "Manchester": "REGION^904",
            "Manchester City Centre": "REGION^94019",
            "Birmingham": "REGION^162",
            "Edinburgh": "REGION^475",
            "Glasgow": "REGION^550",
            "Glasgow City Centre": "REGION^93616",
            "Leeds City Centre": "REGION^96885",
            "Liverpool": "REGION^813",
            "Liverpool City Centre": "REGION^94022",
        }
        for city, identifier in expected.items():
            with self.subTest(city=city):
                self.assertEqual(
                    lookup_known_location_identifier(city), identifier)

    def test_edinburgh_city_of_not_mapped(self):
        # Deliberately NOT added in round 4: REGION^61464 is the
        # "Edinburgh, City Of" council area, not the city.
        # (Round 5: plain "Leeds" IS mapped now — REGION^787 from
        # the LOS XML response — so it no longer belongs here.)
        self.assertIsNone(
            lookup_known_location_identifier("Edinburgh, City Of"))

    def test_manchester_resolves_with_no_network(self):
        # The city the build 0.0.4 re-trial failed on now resolves
        # from the map: any network use raises.
        page = _FakePage(
            api_request=_FakeAPIRequest(exc=RuntimeError("must not be called")),
            evaluate_exc=RuntimeError("must not be called"),
        )
        resolved = asyncio.run(resolve_location_identifier(
            page, "Manchester", None))
        self.assertEqual(resolved, "REGION^904")
        self.assertEqual(page.context.request.calls, [])
        self.assertEqual(page.goto_calls, [])

    def test_york_resolves_from_map_with_no_network(self):
        # Round 6: plain "York" REGION^1498, from the 2026-11-28
        # UNBLOCKER LOS typeahead XML response ("York, North
        # Yorkshire") — the build 0.0.6 re-trial proved the
        # typeahead path parses it, so it joins the map and must
        # resolve with zero network use, like Leeds in round 5.
        self.assertEqual(
            lookup_known_location_identifier("York"), "REGION^1498")
        page = _FakePage(
            api_request=_FakeAPIRequest(exc=RuntimeError("must not be called")),
            evaluate_exc=RuntimeError("must not be called"),
        )
        resolved = asyncio.run(resolve_location_identifier(
            page, "York", None))
        self.assertEqual(resolved, "REGION^1498")
        self.assertEqual(page.context.request.calls, [])
        self.assertEqual(page.goto_calls, [])


LEEDS_TYPEAHEAD_XML = (
    "<TypeaheadDTO><matches><matches><id>787</id><type>REGION</type>"
    "<displayName>Leeds, West Yorkshire</displayName>"
    "<county>West Yorkshire</county><country>England</country>"
    "</matches></matches></TypeaheadDTO>"
)

YORK_TYPEAHEAD_XML = (
    "<TypeaheadDTO><matches><matches><id>1498</id><type>REGION</type>"
    "<displayName>York, North Yorkshire</displayName>"
    "<county>North Yorkshire</county><country>England</country>"
    "</matches></matches></TypeaheadDTO>"
)


class TestTypeaheadXmlRound5(unittest.TestCase):
    """Round 5: LOS typeahead answers XML as well as JSON, Leeds
    joins the map, warmed-retry timeout is named.

    The 2026-11-28 Leeds run (UNBLOCKER, build 0.0.5) got its LOS
    typeahead answer back as XML — content-type
    ``application/xhtml+xml``, body ``<TypeaheadDTO><matches>...``
    — and the old parser raised _TypeaheadFailure ("non-JSON body")
    on it. The parser now accepts both shapes, and that same
    response confirmed plain Leeds as REGION^787.
    """

    def test_parse_body_los_xml_returns_suggestions(self):
        # The real 2026-11-28 UNBLOCKER response fragment (only the
        # Leeds entry; the live body carried further matches).
        parsed = _parse_typeahead_body(
            LEEDS_TYPEAHEAD_XML, source="probe", status=200,
            content_type="application/xhtml+xml")
        self.assertEqual(parsed, [{
            "locationIdentifier": "REGION^787",
            "displayName": "Leeds, West Yorkshire",
        }])

    def test_parse_body_xml_when_content_type_lies(self):
        # Content sniffing is the fallback: content-type claims
        # JSON, the body is TypeaheadDTO XML — still parsed as XML.
        parsed = _parse_typeahead_body(
            LEEDS_TYPEAHEAD_XML, source="probe", status=200,
            content_type="application/json")
        self.assertEqual(
            parsed[0]["locationIdentifier"], "REGION^787")

    def test_parse_body_xml_skips_outer_container(self):
        # Only inner <matches> entries carrying <id> + <type>
        # become suggestions; the outer container has neither.
        parsed = _parse_typeahead_body(
            "<TypeaheadDTO><matches>"
            "<matches><id>1</id><type>REGION</type>"
            "<displayName>One</displayName></matches>"
            "<matches><id>2</id><type>REGION</type>"
            "<displayName>Two</displayName></matches>"
            "</matches></TypeaheadDTO>",
            source="probe", status=200,
            content_type="application/xhtml+xml")
        self.assertEqual(
            [p["locationIdentifier"] for p in parsed],
            ["REGION^1", "REGION^2"])

    def test_parse_body_bad_xml_raises_named_failure(self):
        # Malformed XML keeps the original named error shape:
        # _TypeaheadFailure (not a raw ParseError), naming the
        # non-JSON body and the XML error.
        with self.assertRaises(_TypeaheadFailure) as ctx:
            _parse_typeahead_body(
                "<TypeaheadDTO><matches><unclosed>",
                source="probe", status=200,
                content_type="application/xhtml+xml")
        self.assertIn("non-JSON", str(ctx.exception))
        self.assertIn("invalid XML", str(ctx.exception))

    def test_parse_body_xml_wrong_root_raises_named_failure(self):
        # Well-formed XML that is NOT a TypeaheadDTO (an HTML error
        # page served as XHTML) is still the old "non-JSON" failure.
        with self.assertRaises(_TypeaheadFailure) as ctx:
            _parse_typeahead_body(
                "<html><title>403 Forbidden</title></html>",
                source="probe", status=200,
                content_type="application/xhtml+xml")
        self.assertIn("non-JSON", str(ctx.exception))

    def test_parse_body_empty_still_named_empty_body_error(self):
        # Empty body keeps the original named error even when the
        # content-type claims XML.
        with self.assertRaises(_TypeaheadFailure) as ctx:
            _parse_typeahead_body(
                "", source="probe", status=200,
                content_type="application/xhtml+xml")
        self.assertIn("empty body", str(ctx.exception))

    def test_parse_body_json_still_works(self):
        # The JSON path is unchanged by the XML support.
        parsed = _parse_typeahead_body(
            json.dumps({"matches": [{"type": "REGION", "id": 87490,
                                     "displayName": "London"}]}),
            source="probe", status=200, content_type="application/json")
        self.assertEqual(parsed[0]["locationIdentifier"], "REGION^87490")

    def test_leeds_resolves_from_map_no_network(self):
        # The city the 2026-11-28 UNBLOCKER trial failed on now
        # resolves from the map: any network use raises.
        page = _FakePage(
            api_request=_FakeAPIRequest(exc=RuntimeError("must not be called")),
            evaluate_exc=RuntimeError("must not be called"),
        )
        resolved = asyncio.run(resolve_location_identifier(
            page, "Leeds", None))
        self.assertEqual(resolved, "REGION^787")
        self.assertEqual(page.context.request.calls, [])
        self.assertEqual(page.goto_calls, [])

    def test_parse_body_york_xml_returns_region_1498(self):
        # Round 6: the real 2026-11-28 UNBLOCKER response fragment
        # for York (only the York entry; the live body carried
        # further matches) — the build 0.0.6 re-trial parsed
        # REGION^1498 out of it, which is what puts York in the
        # map. Same shape as the Leeds fragment in round 5.
        parsed = _parse_typeahead_body(
            YORK_TYPEAHEAD_XML, source="probe", status=200,
            content_type="application/xhtml+xml")
        self.assertEqual(parsed, [{
            "locationIdentifier": "REGION^1498",
            "displayName": "York, North Yorkshire",
        }])

    def test_leeds_and_leeds_city_centre_are_different_areas(self):
        # Both stay in the map, never merged: Leeds REGION^787
        # (LOS XML, round 5) vs Leeds City Centre REGION^96885
        # (search URL, round 4).
        self.assertEqual(
            lookup_known_location_identifier("Leeds"), "REGION^787")
        self.assertEqual(
            lookup_known_location_identifier("Leeds City Centre"),
            "REGION^96885")
        self.assertNotEqual(
            lookup_known_location_identifier("Leeds"),
            lookup_known_location_identifier("Leeds City Centre"))

    def test_unmapped_city_resolves_via_los_xml_typeahead(self):
        # Full resolver path with an XML answer: "Sheffield" is
        # unmapped, the LOS endpoint returns TypeaheadDTO XML
        # (fixture id — only the plumbing is under test here, not
        # Sheffield's real id). (Round 6: this used to exercise
        # "York" — York is mapped now, REGION^1498.)
        page = _FakePage(api_request=_FakeAPIRequest(by_url={
            "https://los.rightmove.co.uk/typeahead"
            "?query=Sheffield&limit=10&exclude=STREET": _FakeAPIResponse(
                200,
                "<TypeaheadDTO><matches><matches><id>999</id>"
                "<type>REGION</type>"
                "<displayName>Sheffield, South Yorkshire</displayName>"
                "</matches></matches></TypeaheadDTO>",
                {"content-type": "application/xhtml+xml"}),
        }))
        resolved = asyncio.run(resolve_location_identifier(
            page, "Sheffield", None))
        self.assertEqual(resolved, "REGION^999")

    def test_warmed_retry_timeout_named_in_failure(self):
        # Round 5: the 2026-11-28 Leeds UNBLOCKER trial's warmed
        # retry hit the 30s APIRequestContext timeout. The final
        # error must name it as a 30s timeout on the warmed path,
        # not a bare TimeoutError — and the call must carry the
        # explicit 30000ms timeout.
        page = _FakePage(
            api_request=_FakeAPIRequest(sequence={
                LOS_TYPEAHEAD_URL: [
                    _FakeAPIResponse(403, "<html>Forbidden</html>"),
                    TimeoutError("Timeout 30000ms exceeded"),
                ],
                LEGACY_TYPEAHEAD_URL: [
                    _FakeAPIResponse(403, "<html>Forbidden</html>"),
                ],
            }),
            evaluate_payload={"status": 200,
                              "text": "<!DOCTYPE html><html></html>"},
        )
        with self.assertRaises(ValueError) as ctx:
            asyncio.run(resolve_location_identifier(
                page, "London Bridge", None))
        msg = str(ctx.exception)
        self.assertIn("warmed API request", msg)
        self.assertIn("timed out after 30s", msg)
        self.assertIn("30000ms", msg)
        # The warmed retry is the second LOS call; only it carries
        # the explicit timeout (paths 1-2 rely on the default).
        los_calls = [
            (url, timeout)
            for (url, _headers), timeout in zip(
                page.context.request.calls, page.context.request.timeouts)
            if url == LOS_TYPEAHEAD_URL
        ]
        self.assertEqual(len(los_calls), 2)
        self.assertEqual(los_calls[1][1], TYPEAHEAD_API_TIMEOUT_MS)
        self.assertEqual(TYPEAHEAD_API_TIMEOUT_MS, 30000)


class TestDetailFailureDiagnosisRound5(unittest.TestCase):
    """Round 5: failed detail loads log the same diagnostic fields.

    The build 0.0.5 London re-trial (2026-11-28) had 10/10 detail
    loads fail at ``page.goto`` (TargetClosedError) and the log
    lines carried no diagnostic fields — the failure branches
    never called ``diagnose_detail_page``. A failed load must now
    log the same ``(next_data=..., history_keys=[...],
    history_lists=..., raw_entries=..., parsed=...)`` fields as a
    loaded page, so the two cases compare line-for-line.
    """

    def test_failed_diagnosis_has_same_keys_as_loaded_diagnosis(self):
        failed = _failed_detail_diagnosis()
        _detail, loaded = parse_detail_html_with_diagnosis(
            "<html><body>no next data</body></html>")
        self.assertEqual(set(failed.keys()), set(loaded.keys()))
        self.assertEqual(failed["outcome"], DETAIL_OUTCOME_LOAD_FAILED)
        self.assertFalse(failed["next_data_present"])
        self.assertEqual(failed["history_key_hits"], [])
        self.assertEqual(failed["history_lists_found"], 0)
        self.assertEqual(failed["history_entries_raw"], 0)
        self.assertEqual(failed["history_parsed"], 0)
        self.assertEqual(failed["html_length"], 0)

    def test_format_detail_log_same_shape_for_failed_and_loaded(self):
        _detail, loaded = parse_detail_html_with_diagnosis(
            "<html><body>no next data</body></html>")
        loaded_line = _format_detail_log(
            "12345678", loaded["outcome"], loaded)
        failed_line = _format_detail_log(
            "12345678", DETAIL_OUTCOME_LOAD_FAILED,
            _failed_detail_diagnosis())
        for line in (loaded_line, failed_line):
            self.assertIn("(next_data=", line)
            self.assertIn("history_keys=", line)
            self.assertIn("history_lists=", line)
            self.assertIn("raw_entries=", line)
            self.assertIn("parsed=", line)
        self.assertEqual(
            failed_line,
            "detail 12345678: detail_load_failed "
            "(next_data=False, history_keys=[], history_lists=0, "
            "raw_entries=0, parsed=0)")
        self.assertEqual(
            loaded_line,
            "detail 12345678: detail_no_next_data "
            "(next_data=False, history_keys=[], history_lists=0, "
            "raw_entries=0, parsed=0)")


class TestBrowserLivenessRound6(unittest.TestCase):
    """Round 6: a failed detail load logs whether the browser is
    still alive — the build 0.0.6 re-trial died 10/10 with
    TargetClosedError and the log could not say whether the
    browser itself was dead or only the page. ``_browser_liveness``
    is a read-only probe (``is_connected`` / ``is_closed`` are
    sync Playwright state reads, never a navigation) and must
    never raise, so a dead browser cannot turn a diagnosis line
    into a second failure."""

    class _FakeBrowser:
        def __init__(self, connected=True, exc=None):
            self._connected = connected
            self._exc = exc

        def is_connected(self):
            if self._exc is not None:
                raise self._exc
            return self._connected

    class _FakePageState:
        def __init__(self, closed=False, exc=None):
            self._closed = closed
            self._exc = exc

        def is_closed(self):
            if self._exc is not None:
                raise self._exc
            return self._closed

    def test_alive_browser_open_page(self):
        self.assertEqual(
            _browser_liveness(
                self._FakeBrowser(connected=True),
                self._FakePageState(closed=False)),
            "browser_alive=true, page_closed=false")

    def test_dead_browser_closed_page(self):
        # The TargetClosedError case the 0.0.6 trial hit: both
        # probes agree the browser is gone.
        self.assertEqual(
            _browser_liveness(
                self._FakeBrowser(connected=False),
                self._FakePageState(closed=True)),
            "browser_alive=false, page_closed=true")

    def test_raising_probes_report_unknown_never_raise(self):
        self.assertEqual(
            _browser_liveness(
                self._FakeBrowser(exc=RuntimeError("browser gone")),
                self._FakePageState(exc=RuntimeError("page gone"))),
            "browser_alive=unknown, page_closed=unknown")


class TestDetailDiagnosis(unittest.TestCase):
    """Round 4: priceHistory diagnosis — three cases, distinguishable.

    The build 0.0.4 London re-trial pushed 10 rows with
    priceHistory empty on all 10, and the logs could not say
    whether (a) the detail pages failed to load, (b) they loaded
    but carry no history, or (c) history is on the page but the
    parser missed it. diagnose_detail_page classifies every detail
    load into one of those outcomes, and parse_detail_next_data
    gained a recursive fallback for case (c).
    """

    def _detail_html(self, property_data):
        return _next_data_html(
            {"props": {"pageProps": {"propertyData": property_data}}})

    def test_history_ok_on_candidate_path(self):
        detail, diagnosis = parse_detail_html_with_diagnosis(
            self._detail_html({
                "description": "Flat.",
                "priceHistory": [
                    {"date": "2026-09-01", "price": 600000},
                    {"date": "2026-11-01", "price": 550000},
                ],
            }))
        self.assertEqual(len(detail["priceHistory"]), 2)
        self.assertEqual(diagnosis["outcome"], DETAIL_OUTCOME_OK)
        self.assertTrue(diagnosis["next_data_present"])
        self.assertTrue(diagnosis["property_node_found"])
        self.assertEqual(diagnosis["history_parsed"], 2)
        self.assertIn("props.pageProps.propertyData.priceHistory",
                      diagnosis["history_key_hits"])

    def test_nested_history_found_by_recursive_fallback(self):
        # Case (c) fixed: the history list lives under a nesting
        # none of the candidate paths guesses — the recursive
        # fallback must still find it.
        payload = {"props": {"pageProps": {"propertyData": {
            "description": "Flat.",
            "analytics": {"priceHistory": [
                {"date": "2026-09-01", "price": 600000},
                {"date": "2026-11-01", "price": 550000},
            ]},
        }}}}
        detail = parse_detail_next_data(payload)
        self.assertEqual(len(detail["priceHistory"]), 2)
        self.assertEqual(detail["priceHistory"][0]["price"], 600000)
        _detail2, diagnosis = parse_detail_html_with_diagnosis(
            _next_data_html(payload))
        self.assertEqual(diagnosis["outcome"], DETAIL_OUTCOME_OK)
        self.assertEqual(diagnosis["history_parsed"], 2)

    def test_loaded_page_without_history_keys_is_no_history(self):
        # Case (b): a real detail page whose JSON carries no
        # history key anywhere — the page genuinely has no history.
        _detail, diagnosis = parse_detail_html_with_diagnosis(
            self._detail_html({"description": "Flat, no history."}))
        self.assertEqual(diagnosis["outcome"], DETAIL_OUTCOME_NO_HISTORY)
        self.assertTrue(diagnosis["next_data_present"])
        self.assertEqual(diagnosis["history_key_hits"], [])
        self.assertEqual(diagnosis["history_parsed"], 0)

    def test_no_next_data_is_its_own_outcome(self):
        _detail, diagnosis = parse_detail_html_with_diagnosis(
            "<html><body>no next data</body></html>")
        self.assertEqual(diagnosis["outcome"], DETAIL_OUTCOME_NO_NEXT_DATA)
        self.assertFalse(diagnosis["next_data_present"])
        self.assertEqual(diagnosis["history_parsed"], 0)

    def test_history_present_but_unparseable_is_parse_missed(self):
        # Case (c) still open: history-shaped data IS on the page
        # but no entry carries a parseable price — the parser, not
        # the page, is the gap, and the outcome must say so.
        _detail, diagnosis = parse_detail_html_with_diagnosis(
            self._detail_html({"priceHistory": [
                {"date": "2026-09-01", "note": "Reduced"},
                {"date": "2026-11-01", "note": "Reduced again"},
            ]}))
        self.assertEqual(diagnosis["outcome"], DETAIL_OUTCOME_PARSE_MISSED)
        self.assertEqual(diagnosis["history_entries_raw"], 2)
        self.assertEqual(diagnosis["history_parsed"], 0)
        self.assertEqual(diagnosis["history_lists_found"], 0)

    def test_find_price_history_lists_ignores_unrelated_arrays(self):
        # A "history" key holding plain strings is not price
        # history: the recursive fallback must not false-positive.
        self.assertEqual(find_price_history_lists(
            {"props": {"pageProps": {"propertyData": {
                "history": ["viewed", "saved"]}}}}), [])
        self.assertEqual(find_price_history_lists(
            {"props": {"pageProps": {}}}), [])

    def test_display_price_string_entry_parses(self):
        history = normalize_price_history([
            {"date": "2026-09-01", "displayPrice": "£600,000"},
            {"dateChanged": "2026-11-01", "price": 550000},
        ])
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["price"], 600000)
        self.assertEqual(history[1]["date"], "2026-11-01")

    def test_parse_detail_html_still_returns_detail_only(self):
        detail = parse_detail_html(self._detail_html({
            "priceHistory": [{"date": "2026-09-01", "price": 600000}],
        }))
        self.assertIsInstance(detail, dict)
        self.assertEqual(len(detail["priceHistory"]), 1)

    def test_outcome_constants_are_distinct_strings(self):
        outcomes = {DETAIL_OUTCOME_OK, DETAIL_OUTCOME_NO_HISTORY,
                    DETAIL_OUTCOME_PARSE_MISSED, DETAIL_OUTCOME_NO_NEXT_DATA,
                    DETAIL_OUTCOME_LOAD_FAILED}
        self.assertEqual(len(outcomes), 5)


class TestDetailParsing(unittest.TestCase):
    def _detail_html(self, property_data):
        return _next_data_html(
            {"props": {"pageProps": {"propertyData": property_data}}})

    def test_price_history_and_tenure_from_detail(self):
        detail = parse_detail_html(self._detail_html({
            "description": "Spacious flat near the station.",
            "priceHistory": [
                {"date": "2026-09-01", "price": 600000},
                {"date": "2026-11-01", "price": 550000},
            ],
            "tenure": {"tenureType": "Leasehold"},
            "size": {"maximumSize": 850, "minimumSize": 820},
        }))
        self.assertEqual(detail["description"], "Spacious flat near the station.")
        self.assertEqual(len(detail["priceHistory"]), 2)
        self.assertEqual(detail["tenure"], "Leasehold")
        self.assertEqual(detail["sizeSqft"], 850)

    def test_sold_price_dict_and_flat(self):
        detail = parse_detail_next_data(
            {"props": {"pageProps": {"propertyData": {
                "soldPrice": {"amount": 510000}}}}})
        self.assertEqual(detail["soldPrice"], 510000)
        detail2 = parse_detail_next_data(
            {"props": {"pageProps": {"propertyData": {
                "soldPrice": "£480,000"}}}})
        self.assertEqual(detail2["soldPrice"], 480000)

    def test_missing_detail_shape_is_empty_not_crash(self):
        detail = parse_detail_html(_next_data_html(
            {"props": {"pageProps": {}}}))
        self.assertEqual(detail, {
            "description": None, "priceHistory": [], "soldPrice": None,
            "tenure": None, "sizeSqft": None,
        })
        detail2 = parse_detail_html("<html><body>no next data</body></html>")
        self.assertEqual(detail2["priceHistory"], [])

    def test_enrich_fills_only_empty_fields(self):
        item = normalize_property(RM_PROP_A)
        detail = {
            "description": "Full description here.",
            "priceHistory": [
                {"date": "2026-09-01", "price": 600000, "label": None},
                {"date": "2026-11-01", "price": 550000, "label": None},
            ],
            "soldPrice": 510000,
            "tenure": "Leasehold",
            "sizeSqft": 850,
        }
        enrich_from_detail(item, detail)
        self.assertEqual(item["description"], "Full description here.")
        self.assertEqual(item["originalPrice"], 600000)
        self.assertEqual(item["soldPrice"], 510000)
        self.assertEqual(item["tenure"], "Leasehold")
        self.assertEqual(item["sizeSqft"], 850)
        # List price is never overwritten by detail data.
        self.assertEqual(item["price"], 550000)

    def test_enrich_keeps_existing_tenure(self):
        item = normalize_property({**RM_PROP_A, "tenure": "Freehold"})
        enrich_from_detail(item, {
            "description": None, "priceHistory": [], "soldPrice": None,
            "tenure": "Leasehold", "sizeSqft": None,
        })
        self.assertEqual(item["tenure"], "Freehold")


class TestIncremental(unittest.TestCase):
    def _items(self):
        return [normalize_property(RM_PROP_A),
                normalize_property(RM_PROP_B)]

    def test_first_run_all_new(self):
        seen = {}
        new_changed, changes = compute_new_or_changed(self._items(), seen)
        self.assertEqual(len(new_changed), 2)
        self.assertEqual(changes["12345678"], ("new", None))
        self.assertEqual(seen["12345678"], 550000)

    def test_second_run_nothing_new(self):
        items = self._items()
        seen = {}
        compute_new_or_changed(items, seen)
        new_changed, changes = compute_new_or_changed(self._items(), seen)
        self.assertEqual(new_changed, [])
        self.assertEqual(changes, {})

    def test_price_change_detected(self):
        seen = {}
        compute_new_or_changed(self._items(), seen)
        changed = normalize_property(
            {**RM_PROP_A, "price": {"amount": 525000}})
        new_changed, changes = compute_new_or_changed(
            [changed, normalize_property(RM_PROP_B)], seen)
        self.assertEqual(len(new_changed), 1)
        self.assertEqual(new_changed[0]["id"], "12345678")
        self.assertEqual(changes["12345678"], ("price_changed", 550000))
        self.assertEqual(seen["12345678"], 525000)


class TestNotifications(unittest.TestCase):
    def _items(self):
        return [normalize_property(RM_PROP_A),
                normalize_property(RM_PROP_B)]

    def test_slack_four_fields_only(self):
        items = self._items()
        changes = {"12345678": ("new", None),
                   "87654321": ("price_changed", 750000)}
        msgs = build_slack_messages(items, 2, None, "London", changes)
        self.assertEqual(len(msgs), 1)
        text = msgs[0]
        self.assertIn("Rightmove Property Monitor: 2 new or price-changed listings", text)
        self.assertIn("12345678", text)
        self.assertIn("Camden High Street, London NW1", text)
        self.assertIn("https://www.rightmove.co.uk/properties/12345678", text)
        self.assertIn("— NEW", text)
        self.assertIn("— Price changed", text)
        # No prices in chat messages.
        self.assertNotIn("550000", text)
        self.assertNotIn("£550,000", text)

    def test_telegram_html_format(self):
        items = self._items()
        changes = {"12345678": ("new", None),
                   "87654321": ("price_changed", 750000)}
        msgs = build_telegram_messages(items, 2, None, "London", changes)
        self.assertEqual(len(msgs), 1)
        self.assertIn("<b>Rightmove Property Monitor:", msgs[0])
        self.assertIn('<a href="https://www.rightmove.co.uk/properties/12345678">',
                      msgs[0])

    def test_long_run_splits_without_dropping(self):
        items = [normalize_property(
            {**RM_PROP_A, "id": 10000000 + i,
             "propertyUrl": f"/properties/{10000000 + i}",
             "displayAddress": f"{i} Long Street Name, London NW1"})
            for i in range(60)]
        changes = {it["id"]: ("new", None) for it in items}
        msgs = build_telegram_messages(items, 60, None, "London", changes)
        self.assertGreater(len(msgs), 1)
        joined = "\n".join(msgs)
        for it in items:
            self.assertIn(it["id"], joined)
        for msg in msgs:
            self.assertLessEqual(len(msg), 4096)

    def test_webhook_payload_shape(self):
        # The webhook posts full items with id first; covered by the
        # send path, but the contract is asserted here on the record.
        item = normalize_property(RM_PROP_A)
        payload = {"source": "rightmove-property-monitor",
                   "newOrChanged": 1, "total": 1, "items": [item]}
        self.assertEqual(list(payload["items"][0].keys())[0], "id")
        self.assertEqual(payload["items"][0]["price"], 550000)


# ---------------------------------------------------------------------------
# Round 8 (2026-11-28): detail budgets, challenge split, streaming push
#
# The build 0.0.7 trial timed out at 300s with 0 rows: two
# challenged detail pages at ~150s each ate the whole run, and the
# push ran only after the detail stage. Three code findings:
# (a) the "(page not real or challenge)" label was an inference —
# the loop discarded HTTP status / saw_challenge and the log never
# printed title / HTML length; (b) the "per-detail 60s / stage
# 210s" budgets never existed — the real bound was goto 90s + poll
# 90s = ~180s per detail, no stage budget at all; (c) push timing:
# rows were pushed only after the whole detail stage, so a kill
# mid-stage lost everything.
# ---------------------------------------------------------------------------

RM_DETAIL_HTML = _next_data_html(
    {"props": {"pageProps": {"propertyData": {
        "description": "Spacious flat near the station.",
        "priceHistory": [
            {"date": "2026-09-01", "price": 600000},
            {"date": "2026-11-01", "price": 550000},
        ],
    }}}})

RM_CHALLENGE_HTML = (
    "<html><head><title>Please verify you are a human</title></head>"
    "<body><h1>Please verify you are a human</h1></body></html>"
)

RM_PLAIN_HTML = (
    "<html><head><title>Something else</title></head>"
    "<body><p>hello</p></body></html>"
)


class TestDetailBudgetsRound8(unittest.TestCase):
    """The budgets are real constants now (60s per detail, 210s
    per stage, 10s hard-backstop grace) — before round 8 no such
    constant existed anywhere in the code."""

    def test_budget_constants(self):
        self.assertEqual(DETAIL_TIMEOUT_S, 60)
        self.assertEqual(DETAIL_STAGE_BUDGET_S, 210)
        self.assertEqual(DETAIL_HARD_TIMEOUT_GRACE_S, 10)

    def test_challenge_outcome_is_distinct(self):
        outcomes = {DETAIL_OUTCOME_OK, DETAIL_OUTCOME_NO_HISTORY,
                    DETAIL_OUTCOME_PARSE_MISSED, DETAIL_OUTCOME_NO_NEXT_DATA,
                    DETAIL_OUTCOME_LOAD_FAILED, DETAIL_OUTCOME_CHALLENGE}
        self.assertEqual(len(outcomes), 6)
        self.assertEqual(DETAIL_OUTCOME_CHALLENGE, "detail_challenge")


class TestChallengeMarkersRound8(unittest.TestCase):
    def test_generic_interstitial_markers(self):
        for marker_html in (
            "<html><body>Checking your browser before accessing</body></html>",
            "<html><body>Please verify you are a human</body></html>",
            "<html><body>We have detected unusual traffic</body></html>",
        ):
            with self.subTest(html=marker_html):
                self.assertTrue(_challenge_present(marker_html, ""))
        self.assertTrue(_challenge_present(
            "<html><body>ok</body></html>", "Verify you are human"))


class TestIsRealDetailPageRound8(unittest.TestCase):
    """_is_real_detail_page: __NEXT_DATA__ first; price + property
    title as the fallback for a detail served without its data tag.
    A challenge / blank page shows neither."""

    def test_next_data_is_real(self):
        self.assertTrue(_is_real_detail_page(RM_DETAIL_HTML, "x"))

    def test_price_plus_rightmove_title_is_real(self):
        html = ("<html><body><span>£550,000</span></body></html>")
        self.assertTrue(_is_real_detail_page(
            html, "3 bed house for sale in London | Rightmove"))

    def test_price_plus_for_sale_title_is_real(self):
        html = ("<html><body><span>£550,000</span></body></html>")
        self.assertTrue(_is_real_detail_page(
            html, "3 bedroom house for sale in London"))

    def test_price_without_title_is_not_real(self):
        html = ("<html><body><span>£550,000</span></body></html>")
        self.assertFalse(_is_real_detail_page(html, ""))
        self.assertFalse(_is_real_detail_page(html, None))

    def test_title_without_price_is_not_real(self):
        self.assertFalse(_is_real_detail_page(
            "<html><body>no price here</body></html>",
            "3 bed house for sale in London | Rightmove"))

    def test_challenge_page_is_not_real(self):
        self.assertFalse(_is_real_detail_page(
            RM_CHALLENGE_HTML, "Please verify you are a human"))

    def test_empty_page_is_not_real(self):
        self.assertFalse(_is_real_detail_page("", None))


class _FakeLoadPage:
    """Minimal page for _load_real_page: goto + content + title +
    wait_for_timeout. ``contents`` is the HTML returned by
    successive content() calls (the last entry repeats). The wait
    sleeps nothing — the deadline, not the waits, bounds the test."""

    def __init__(self, contents, title="Properties For Sale | Rightmove"):
        self.contents = list(contents)
        self._title = title
        self.goto_timeouts = []
        self.waits = []
        self.content_calls = 0

    async def goto(self, url, wait_until=None, timeout=None):
        self.goto_timeouts.append(timeout)
        return type("Resp", (), {"status": 200})()

    async def content(self):
        self.content_calls += 1
        idx = min(self.content_calls - 1, len(self.contents) - 1)
        return self.contents[idx]

    async def title(self):
        return self._title

    async def wait_for_timeout(self, ms):
        # Sleep a bounded slice of the requested wait (max 50ms):
        # long enough for a budget deadline to bind inside the
        # 18-iteration poll (budget 0.5s needs >= ~28ms/iter),
        # short enough that the no-budget test stays fast.
        self.waits.append(ms)
        await asyncio.sleep(min(ms, 50) / 1000)


class TestLoadRealPageBudgetRound8(unittest.TestCase):
    """Round 8 (b): _load_real_page with budget_s caps the WHOLE
    load — goto + poll + final reads — by a monotonic deadline.
    Before this round the bound was goto 90s + poll 90s = ~180s
    per detail, which is how 2 challenged details ate 300s."""

    def _load(self, page, url="https://example.test/x", poll_seconds=90,
              **kwargs):
        return asyncio.run(_load_real_page(page, url, poll_seconds, **kwargs))

    def test_never_real_page_returns_within_budget(self):
        # The 0.0.7 shape: a page that never becomes real. With a
        # 0.5s budget the call must return in well under 2s — not
        # after the old ~180s (goto 90s + poll 90s).
        import time
        page = _FakeLoadPage([RM_PLAIN_HTML])
        start = time.monotonic()
        html, title, status, saw = self._load(page, budget_s=0.5)
        elapsed = time.monotonic() - start
        self.assertEqual(html, RM_PLAIN_HTML)
        self.assertEqual(status, 200)
        self.assertFalse(saw)
        self.assertGreaterEqual(elapsed, 0.4)
        self.assertLess(elapsed, 2.0)

    def test_goto_timeout_capped_at_remaining_budget(self):
        page = _FakeLoadPage([RM_PLAIN_HTML])
        self._load(page, budget_s=0.5)
        # ~500ms, minus the sub-millisecond the deadline check
        # itself consumes (monotonic rounding, not a bug).
        self.assertEqual(len(page.goto_timeouts), 1)
        self.assertGreaterEqual(page.goto_timeouts[0], 450)
        self.assertLessEqual(page.goto_timeouts[0], 500)

    def test_poll_waits_capped_at_remaining_budget(self):
        page = _FakeLoadPage([RM_PLAIN_HTML])
        self._load(page, budget_s=0.5)
        self.assertTrue(page.waits)
        self.assertLessEqual(max(page.waits), 5000)
        self.assertLessEqual(page.waits[0], 500)

    def test_no_budget_keeps_old_behaviour(self):
        # goto 90s, 5s waits, full 18-iteration poll on a
        # never-real page (the fake wait sleeps nothing, so this
        # is still fast).
        page = _FakeLoadPage([RM_PLAIN_HTML])
        html, _title, status, _saw = self._load(page)
        self.assertEqual(page.goto_timeouts, [90000])
        self.assertEqual(page.waits, [5000] * 18)
        self.assertEqual(page.content_calls, 19)  # 18 polls + final read
        self.assertEqual(html, RM_PLAIN_HTML)
        self.assertEqual(status, 200)

    def test_real_page_breaks_poll_early(self):
        page = _FakeLoadPage([RM_PLAIN_HTML, RM_PLAIN_HTML, RM_DETAIL_HTML])
        html, _title, _status, _saw = self._load(page, budget_s=60)
        self.assertIn("__NEXT_DATA__", html)
        # 3 poll reads (real on the 3rd) + 1 final read.
        self.assertEqual(page.content_calls, 4)

    def test_challenge_page_sets_saw_challenge(self):
        page = _FakeLoadPage([RM_CHALLENGE_HTML])
        _html, _title, _status, saw = self._load(page, budget_s=0.5)
        self.assertTrue(saw)

    def test_detail_real_check_honoured_via_is_real(self):
        # A detail page with price + title but NO __NEXT_DATA__:
        # the strict check would poll the whole budget; the
        # detail check accepts it on the first read.
        priced = ("<html><body><span>£550,000</span></body></html>")
        page = _FakeLoadPage(
            [priced],
            title="3 bed house for sale in London | Rightmove")
        html, _t, _s, _saw = self._load(
            page, budget_s=60, is_real=_is_real_detail_page)
        self.assertEqual(html, priced)
        self.assertEqual(page.content_calls, 2)  # 1 poll + final read
        strict = _FakeLoadPage(
            [priced],
            title="3 bed house for sale in London | Rightmove")
        self._load(strict, budget_s=0.5)
        self.assertGreater(strict.content_calls, 2)


class TestDetailEvidenceSuffixRound8(unittest.TestCase):
    def test_suffix_carries_status_title_length_and_flag(self):
        suffix = _detail_evidence_suffix(
            200, "Please verify you are a human",
            RM_CHALLENGE_HTML, True)
        self.assertEqual(
            suffix,
            "(HTTP 200, title 'Please verify you are a human', "
            f"html_len={len(RM_CHALLENGE_HTML)}, "
            "next_data_substring=false, saw_challenge=true)")

    def test_suffix_tolerates_missing_values(self):
        suffix = _detail_evidence_suffix(None, None, "", False)
        self.assertIn("HTTP None", suffix)
        self.assertIn("html_len=0", suffix)
        self.assertIn("saw_challenge=false", suffix)


def _round8_items(n):
    out = []
    for i in range(n):
        prop = {**RM_PROP_A, "id": 10000000 + i,
                "propertyUrl": f"/properties/{10000000 + i}"}
        out.append(normalize_property(prop))
    return out


class TestEnrichDetailsAndPushRound8(unittest.TestCase):
    """Round 8 (a)+(c): challenge split out of load_failed with
    evidence on the line; streaming push — every item is pushed
    right after its detail attempt, and a stage-budget exhaustion
    or a platform kill never loses rows already pushed."""

    def _run(self, items, load_detail, **kwargs):
        pushed: list[dict] = []
        logs: list[str] = []

        async def push(item):
            pushed.append(item)

        def log(msg):
            logs.append(msg)

        counts = asyncio.run(_enrich_details_and_push(
            items, load_detail=load_detail, push=push, log=log, **kwargs))
        return pushed, logs, counts

    def test_real_detail_enriches_and_pushes(self):
        async def load(item):
            return (RM_DETAIL_HTML, "3 bed flat | Rightmove", 200, False)

        pushed, logs, counts = self._run(_round8_items(1), load)
        self.assertEqual(len(pushed), 1)
        self.assertEqual(len(pushed[0]["priceHistory"]), 2)
        self.assertEqual(pushed[0]["originalPrice"], 600000)
        self.assertEqual(counts["attempted"], 1)
        self.assertEqual(counts["loaded"], 1)
        self.assertEqual(counts["with_history"], 1)
        self.assertIn("detail_history_ok", "\n".join(logs))
        self.assertIn(
            "details: 1 attempted, 1 loaded, 1 with priceHistory>0",
            logs[-1])

    def test_challenge_page_counts_challenged_with_evidence(self):
        async def load(item):
            return (RM_CHALLENGE_HTML,
                    "Please verify you are a human", 200, True)

        pushed, logs, counts = self._run(_round8_items(1), load)
        self.assertEqual(len(pushed), 1)
        self.assertEqual(pushed[0]["priceHistory"], [])  # list data kept
        self.assertEqual(counts["challenged"], 1)
        self.assertEqual(counts["failed"], 0)
        self.assertEqual(counts["no_next_data"], 0)
        joined = "\n".join(logs)
        self.assertIn("detail_challenge", joined)
        self.assertIn("(challenge page, keeping list data)", joined)
        self.assertIn("HTTP 200", joined)
        self.assertIn("title 'Please verify you are a human'", joined)
        self.assertIn(f"html_len={len(RM_CHALLENGE_HTML)}", joined)
        self.assertIn("saw_challenge=true", joined)
        self.assertIn("1 challenged, 0 failed to load", logs[-1])

    def test_plain_page_without_next_data_counts_no_next_data(self):
        async def load(item):
            return (RM_PLAIN_HTML, "Something else", 200, False)

        pushed, logs, counts = self._run(_round8_items(1), load)
        self.assertEqual(len(pushed), 1)
        self.assertEqual(counts["no_next_data"], 1)
        self.assertEqual(counts["failed"], 0)
        self.assertEqual(counts["challenged"], 0)
        joined = "\n".join(logs)
        self.assertIn("detail_no_next_data", joined)
        self.assertIn("page loaded but no __NEXT_DATA__", joined)
        self.assertIn("HTTP 200", joined)
        self.assertIn("saw_challenge=false", joined)

    def test_load_exception_counts_failed_and_still_pushes(self):
        async def load(item):
            raise RuntimeError("boom")

        pushed, logs, counts = self._run(_round8_items(1), load)
        self.assertEqual(len(pushed), 1)
        self.assertEqual(counts["failed"], 1)
        self.assertIn("boom", "\n".join(logs))
        self.assertIn("detail_load_failed", "\n".join(logs))

    def test_per_detail_timeout_counts_failed_and_still_pushes(self):
        # The 0.0.7 shape, shrunk: a load that never returns must
        # be cut by the hard backstop, not hang the run.
        import time

        async def load(item):
            await asyncio.sleep(3600)

        start = time.monotonic()
        pushed, logs, counts = self._run(
            _round8_items(1), load,
            detail_timeout_s=0.05, hard_timeout_grace_s=0.05)
        elapsed = time.monotonic() - start
        self.assertEqual(len(pushed), 1)
        self.assertEqual(counts["failed"], 1)
        self.assertIn("detail timed out after 0.05s", "\n".join(logs))
        self.assertLess(elapsed, 2.0)

    def test_stage_budget_pushes_remaining_unenriched(self):
        # Fake clock: each load advances it 100s; stage budget
        # 210s from 1000 -> items 1-3 attempted (1000/1100/1200
        # < 1210), item 4 hits the deadline and is pushed as-is.
        clock = [1000.0]

        def now():
            return clock[0]

        async def load(item):
            clock[0] += 100
            return (RM_DETAIL_HTML, "3 bed flat | Rightmove", 200, False)

        items = _round8_items(4)
        pushed, logs, counts = self._run(
            items, load, stage_budget_s=210, now=now)
        self.assertEqual([p["id"] for p in pushed],
                         [it["id"] for it in items])
        self.assertEqual(counts["attempted"], 3)
        for item in pushed[:3]:
            self.assertEqual(len(item["priceHistory"]), 2)
        self.assertEqual(pushed[3]["priceHistory"], [])  # unenriched
        self.assertIn("stage budget exhausted", "\n".join(logs))
        self.assertIn("remaining 1 listing(s) without details",
                      "\n".join(logs))

    def test_platform_kill_propagates_but_earlier_rows_survive(self):
        # Simulates the 0.0.7 kill: CancelledError on the 2nd
        # item must propagate (not be swallowed as "failed") while
        # the 1st item — already pushed — stays pushed.
        calls: list[str] = []

        async def load(item):
            calls.append(item["id"])
            if len(calls) == 2:
                raise asyncio.CancelledError()
            return (RM_DETAIL_HTML, "3 bed flat | Rightmove", 200, False)

        pushed: list[dict] = []
        logs: list[str] = []

        async def push(item):
            pushed.append(item)

        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(_enrich_details_and_push(
                _round8_items(3), load_detail=load,
                push=push, log=logs.append))
        self.assertEqual([p["id"] for p in pushed], ["10000000"])

    def test_item_without_url_pushed_without_load_call(self):
        calls: list[str] = []

        async def load(item):
            calls.append(item["id"])
            return (RM_DETAIL_HTML, "t", 200, False)

        item = normalize_property({"id": 5, "displayAddress": "No URL"})
        item["listingUrl"] = None  # normalize builds one from the id
        self.assertIsNone(item["listingUrl"])
        pushed, _logs, counts = self._run([item], load)
        self.assertEqual(calls, [])
        self.assertEqual(len(pushed), 1)
        self.assertEqual(counts["attempted"], 0)

    def test_mixed_summary_line(self):
        async def load(item):
            if item["id"] == "10000000":
                return (RM_DETAIL_HTML, "t", 200, False)
            return (RM_CHALLENGE_HTML, "Please verify", 200, True)

        _pushed, logs, counts = self._run(_round8_items(2), load)
        self.assertEqual(
            logs[-1],
            "details: 2 attempted, 1 loaded, 1 with priceHistory>0, "
            "0 loaded but no history on page, "
            "0 history present but unparsed, "
            "0 loaded but no __NEXT_DATA__, "
            "1 challenged, 0 failed to load")
        self.assertEqual(counts["loaded"], 1)
        self.assertEqual(counts["challenged"], 1)


class TestDetailEvidenceRound9(unittest.TestCase):
    """Round 9: the 0.0.8 trial shape.

    The build 0.0.8 re-trial (three cities, 10 rows each) came
    back with priceHistory 0/30 and NO evidence suffix anywhere
    in the log — every detail line was the bare
    "(next_data=False, history_keys=[], ...)". Root cause: the
    suffix was wired only into the challenge and else branches,
    but all 10 details per city went through the LOADED branch
    (summary: "10 loaded"): the page passed
    _is_real_detail_page via price + Rightmove title while
    _extract_next_data returned None. These tests pin the
    trial shape (priced page, Rightmove title, no __NEXT_DATA__)
    through the loaded branch and require the suffix on its
    line, plus the new next_data_substring flag that tells
    "tag present but unparsed" from "no tag at all".
    """

    # The 0.0.8 trial shape: loads fast (goto OK, 200), carries
    # a GBP price and a Rightmove title, but no __NEXT_DATA__.
    PRICED_NO_NEXT_DATA = (
        "<html><head><title>3 bed house for sale in London | Rightmove"
        "</title></head><body><span>£550,000</span><p>Some text.</p>"
        "</body></html>"
    )
    # Same shape, but the literal __NEXT_DATA__ DOES occur in the
    # HTML (body text, not a parseable script tag): the tag is
    # present as a string yet the extractor finds nothing.
    SUBSTRING_BUT_UNPARSED = (
        "<html><head><title>3 bed house for sale in London | Rightmove"
        "</title></head><body><span>£550,000</span>"
        "<p>__NEXT_DATA__ is missing</p></body></html>"
    )

    def _run(self, items, load_detail, **kwargs):
        pushed: list[dict] = []
        logs: list[str] = []

        async def push(item):
            pushed.append(item)

        def log(msg):
            logs.append(msg)

        counts = asyncio.run(_enrich_details_and_push(
            items, load_detail=load_detail, push=push, log=log, **kwargs))
        return pushed, logs, counts

    def test_loaded_branch_no_next_data_line_carries_evidence(self):
        # The exact 0.0.8 trial line, before this round:
        # "detail 12345678: detail_no_next_data (next_data=False,
        # history_keys=[], history_lists=0, raw_entries=0,
        # parsed=0)" — no HTTP status, title, html_len or
        # saw_challenge. The loaded branch must now carry them.
        async def load(item):
            return (self.PRICED_NO_NEXT_DATA,
                    "3 bed house for sale in London | Rightmove", 200, False)

        pushed, logs, counts = self._run(_round8_items(1), load)
        self.assertEqual(len(pushed), 1)
        self.assertEqual(counts["loaded"], 1)
        self.assertEqual(counts["no_next_data"], 1)
        self.assertEqual(counts["challenged"], 0)
        self.assertEqual(counts["failed"], 0)
        detail_lines = [l for l in logs
                        if l.startswith("detail 10000000:")
                        and "page-structure" not in l]
        self.assertEqual(len(detail_lines), 1)
        # Round 10: the same loaded no-next-data case also logs
        # one page-structure line right after the detail line
        # (this fixture page has no <script> tags at all).
        structure_lines = [l for l in logs if "page-structure" in l]
        self.assertEqual(len(structure_lines), 1)
        self.assertIn("n=0", structure_lines[0])
        self.assertLessEqual(len(structure_lines[0]), 300)
        self.assertIn("priceHistory=false", structure_lines[0])
        line = detail_lines[0]
        self.assertIn("detail_no_next_data", line)
        self.assertIn("(next_data=False, history_keys=[], "
                      "history_lists=0, raw_entries=0, parsed=0)", line)
        self.assertIn("HTTP 200", line)
        self.assertIn("title '3 bed house for sale in London | Rightmove'",
                      line)
        self.assertIn(f"html_len={len(self.PRICED_NO_NEXT_DATA)}", line)
        self.assertIn("next_data_substring=false", line)
        self.assertIn("saw_challenge=false", line)

    def test_substring_present_but_unparsed_is_flagged(self):
        # Tag string present, extractor finds nothing: the suffix
        # must say next_data_substring=true so the next trial can
        # tell this apart from "no tag at all" (false).
        async def load(item):
            return (self.SUBSTRING_BUT_UNPARSED,
                    "3 bed house for sale in London | Rightmove", 200, False)

        _pushed, logs, counts = self._run(_round8_items(1), load)
        self.assertEqual(counts["loaded"], 1)
        self.assertEqual(counts["no_next_data"], 1)
        line = [l for l in logs
                if l.startswith("detail 10000000:")][0]
        self.assertIn("next_data=False", line)
        self.assertIn("next_data_substring=true", line)

    def test_extract_next_data_tolerates_attribute_order(self):
        # A detail page whose script tag carries attributes
        # BEFORE id (e.g. type first) must still parse — the old
        # regex required id immediately after "<script ".
        payload = {"props": {"pageProps": {"propertyData": {
            "priceHistory": [{"date": "2026-09-01", "price": 600000}]}}}}
        html = (
            "<html><head>"
            '<script type="application/json" id="__NEXT_DATA__">'
            + json.dumps(payload) +
            "</script></head><body></body></html>"
        )
        data = _extract_next_data(html)
        self.assertIsNotNone(data)
        self.assertEqual(
            data["props"]["pageProps"]["propertyData"]["priceHistory"],
            [{"date": "2026-09-01", "price": 600000}])
        # The old tag form still parses (no regression).
        self.assertIsNotNone(_extract_next_data(RM_DETAIL_HTML))

    def test_slow_page_cut_by_hard_backstop_and_still_pushed(self):
        # Task 3: a slow detail page that never returns
        # __NEXT_DATA__ must be cut by the per-detail timeout
        # (hard backstop), not hang the stage — and the row must
        # still be pushed, unenriched, without history.
        import time

        async def load(item):
            await asyncio.sleep(0.3)
            return (self.PRICED_NO_NEXT_DATA, "t", 200, False)

        start = time.monotonic()
        pushed, logs, counts = self._run(
            _round8_items(1), load,
            detail_timeout_s=0.05, hard_timeout_grace_s=0.05)
        elapsed = time.monotonic() - start
        self.assertEqual(len(pushed), 1)
        self.assertEqual(pushed[0]["priceHistory"], [])
        self.assertEqual(counts["failed"], 1)
        self.assertEqual(counts["attempted"], 1)
        self.assertIn("detail timed out after 0.05s", "\n".join(logs))
        self.assertIn("detail_load_failed", "\n".join(logs))
        self.assertLess(elapsed, 2.0)

    def test_each_push_logged_in_order(self):
        # Task 4: one "pushed <id>" line per pushed row, in
        # order, each after its detail line — the next trial's
        # log must prove streaming push directly.
        async def load(item):
            return (RM_DETAIL_HTML, "3 bed flat | Rightmove", 200, False)

        pushed, logs, counts = self._run(_round8_items(3), load)
        self.assertEqual(len(pushed), 3)
        pushed_lines = [l for l in logs if l.startswith("pushed ")]
        self.assertEqual(pushed_lines,
                         ["pushed 10000000", "pushed 10000001",
                          "pushed 10000002"])
        detail_idx = [i for i, l in enumerate(logs)
                      if l.startswith("detail 10000000:")][0]
        pushed_idx = logs.index("pushed 10000000")
        self.assertLess(detail_idx, pushed_idx)
        self.assertIn("3 attempted, 3 loaded, 3 with priceHistory>0",
                      logs[-1])

    def test_platform_kill_logs_only_rows_pushed_before_kill(self):
        # Same kill shape as the round-8 test, plus the log
        # evidence: the pushed line for the 1st row is in the
        # log, no pushed line exists for the row the kill hit.
        calls: list[str] = []

        async def load(item):
            calls.append(item["id"])
            if len(calls) == 2:
                raise asyncio.CancelledError()
            return (RM_DETAIL_HTML, "3 bed flat | Rightmove", 200, False)

        pushed: list[dict] = []
        logs: list[str] = []

        async def push(item):
            pushed.append(item)

        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(_enrich_details_and_push(
                _round8_items(3), load_detail=load,
                push=push, log=logs.append))
        self.assertEqual([p["id"] for p in pushed], ["10000000"])
        self.assertIn("pushed 10000000", logs)
        self.assertNotIn("pushed 10000001", logs)
        self.assertNotIn("pushed 10000002", logs)

    def test_stage_budget_logs_pushed_for_unenriched_remainder(self):
        # Fake clock (same shape as the round-8 stage test): the
        # 4th item is pushed unenriched when the budget runs out
        # — and its pushed line must still appear, marked
        # unenriched, so the log's pushed-line count equals the
        # row count even when the stage is cut short.
        clock = [1000.0]

        def now():
            return clock[0]

        async def load(item):
            clock[0] += 100
            return (RM_DETAIL_HTML, "3 bed flat | Rightmove", 200, False)

        items = _round8_items(4)
        pushed, logs, counts = self._run(
            items, load, stage_budget_s=210, now=now)
        self.assertEqual([p["id"] for p in pushed],
                         [it["id"] for it in items])
        self.assertEqual(counts["attempted"], 3)
        self.assertEqual(pushed[3]["priceHistory"], [])
        pushed_lines = [l for l in logs if l.startswith("pushed ")]
        self.assertEqual(len(pushed_lines), 4)
        self.assertEqual(pushed_lines[3],
                         "pushed 10000003 "
                         "(unenriched: stage budget exhausted)")


class TestDetailPageStructureRound10(unittest.TestCase):
    """Round 10: the 0.0.9 trial proved the detail page is real
    (HTTP 200, property title, 400–890 KB) yet carries no
    __NEXT_DATA__ at all — so the Actor now logs what IS on the
    page. Diagnosis only: no parse target is added, no key is
    invented. The fixture below is synthetic (it only exercises
    the inventory code); it claims nothing about Rightmove's real
    page shape."""

    # 0.0.9-shaped page: priced, Rightmove title, no __NEXT_DATA__.
    # One JSON-LD block, one inline JSON blob that happens to
    # contain the literal "priceHistory" under an unguessed key,
    # one external script, and visible "Added on / Reduced on"
    # date lines in the body.
    RM_STRUCTURE_HTML = (
        "<html><head><title>3 bed flat for sale | Rightmove</title>"
        '<script type="application/ld+json">'
        '{"@type": "RealEstateListing"}'
        "</script>"
        '<script src="https://static.rightmove.co.uk/bundle.js?v=1">'
        "</script>"
        '<script type="application/json">'
        '{"someState": {"priceHistory": [{"date": "2026-09-01", '
        '"price": 600000}]}, "otherState": {"a": 1}}'
        "</script>"
        "</head><body><p>£550,000</p>"
        "<p>Added on 01 September 2026</p>"
        "<p>Reduced on 01 November 2026</p>"
        "</body></html>"
    )

    def _run(self, items, load_detail, **kwargs):
        pushed: list[dict] = []
        logs: list[str] = []

        async def push(item):
            pushed.append(item)

        def log(msg):
            logs.append(msg)

        counts = asyncio.run(_enrich_details_and_push(
            items, load_detail=load_detail, push=push, log=log, **kwargs))
        return pushed, logs, counts

    def test_empty_html_never_raises(self):
        structure = diagnose_detail_page_structure("")
        self.assertEqual(structure["script_count"], 0)
        self.assertEqual(structure["scripts"], [])
        self.assertEqual(structure["json_ld_types"], [])
        self.assertEqual(structure["largest_inline_scripts"], [])
        self.assertTrue(structure["contains"])
        self.assertFalse(any(structure["contains"].values()))
        self.assertIn("page-structure", _format_detail_structure_log(
            "1", structure))
        line = _format_detail_structure_log("1", structure)
        self.assertLessEqual(len(line), 300)
        # The full contains dict is on the line even for an empty
        # page — every marker key, all false.
        for key in structure["contains"]:
            self.assertIn(f"{key}=false", line)

    def test_009_shape_page_inventory(self):
        structure = diagnose_detail_page_structure(self.RM_STRUCTURE_HTML)
        self.assertEqual(structure["script_count"], 3)
        self.assertEqual(structure["json_ld_types"], ["RealEstateListing"])
        ext = [s for s in structure["scripts"] if s["src"]]
        self.assertEqual(len(ext), 1)
        self.assertIn("bundle.js", ext[0]["src"])
        self.assertNotIn("?v=1", ext[0]["src"])  # query stripped
        self.assertTrue(structure["contains"]["priceHistory"])
        self.assertFalse(structure["contains"]["soldPrice"])
        self.assertFalse(structure["contains"]["__next_f"])
        self.assertTrue(structure["contains"]["application/ld+json"])
        self.assertTrue(structure["contains"]["reduced on"])
        self.assertTrue(structure["contains"]["added on"])
        self.assertFalse(structure["contains"]["price history"])
        # Largest inline script is the JSON blob (object, top keys
        # are the blob's own keys — no carrier name is asserted).
        largest = structure["largest_inline_scripts"][0]
        self.assertEqual(largest["json_kind"], "object")
        self.assertIn("someState", largest["json_top_keys"])
        line = _format_detail_structure_log("12345678", structure)
        self.assertIn("detail 12345678: page-structure", line)
        self.assertIn("n=3", line)
        self.assertNotIn("scripts=", line)
        self.assertIn("RealEstateListing", line)
        self.assertIn("priceHistory=true", line)
        self.assertIn("soldPrice=false", line)
        # Round 11: the compact line fits the platform log — the
        # whole line, contains included, survives truncation.
        self.assertLessEqual(len(line), 300)
        # The largest (JSON) blob's top keys are on the line — the
        # carrier evidence. The second entry's "@type" key may be
        # trimmed by the budget enforcer (it duplicates ld=[...]).
        self.assertIn("someState", line)
        self.assertIn("otherState", line)
        # Every contains marker key is on the line, true or false.
        for key in structure["contains"]:
            self.assertIn(f"{key}=", line)

    def test_json_ld_graph_and_list_forms(self):
        html = (
            '<script type="application/ld+json">{"@graph": ['
            '{"@type": "Product"}, {"@type": ["Offer", "Thing"]}]}'
            "</script>"
            '<script type="application/ld+json">[{"@type": "Product"}]'
            "</script>"
        )
        structure = diagnose_detail_page_structure(html)
        # @type values deduplicated, order preserved.
        self.assertEqual(structure["json_ld_types"],
                         ["Product", "Offer", "Thing"])

    def test_malformed_blocks_never_raise(self):
        html = (
            '<script type="application/ld+json">{not json</script>'
            "<script>var x = 1;"
            "<html><head><title>broken</title></head><body>"
            "<p>£500,000</p></body></html>"
        )
        structure = diagnose_detail_page_structure(html)
        self.assertEqual(structure["json_ld_types"], [])
        self.assertEqual(structure["script_count"], 1)
        line = _format_detail_structure_log("1", structure)
        self.assertIn("page-structure", line)

    def test_script_cap(self):
        html = "".join(
            f'<script src="/s{i}.js"></script>' for i in range(60))
        structure = diagnose_detail_page_structure(html)
        self.assertEqual(structure["script_count"], 60)
        self.assertEqual(len(structure["scripts"]), 50)
        line = _format_detail_structure_log("1", structure)
        # Round 11: the line no longer lists scripts at all — only
        # the count — so no script src can appear on it, and the
        # whole line still fits the platform log.
        self.assertIn("n=60", line)
        self.assertEqual(line.count("/s"), 0)
        self.assertLessEqual(len(line), 300)

    def test_structure_line_budget_enforcer_trims_lowest_priority(self):
        # Moderate worst case: 2 JSON-LD types, 3 large inline
        # scripts with long top keys, all contains markers false.
        # The line must fit 300 chars, the contains dict must stay
        # complete, all 3 largest entries must stay — what gets
        # trimmed is keys first, then the extra JSON-LD type.
        structure = {
            "script_count": 99,
            "scripts": [],
            "json_ld_types": ["RealEstateListing", "Offer"],
            "largest_inline_scripts": [
                {"length": 90000, "json_kind": "object",
                 "json_top_keys": ["priceChangeHistory", "propertyData",
                                   "someOtherLongKey"], "starts_with": ""},
                {"length": 80000, "json_kind": "object",
                 "json_top_keys": ["anotherKey", "moreKeys"],
                 "starts_with": ""},
                {"length": 50000, "json_kind": "not-json",
                 "json_top_keys": [], "starts_with": ""},
            ],
            "contains": {key: False for key in (
                "priceHistory", "priceChanges", "priceChangeHistory",
                "soldPrice", "propertyData", "__next_f",
                "application/ld+json", "price history", "reduced on",
                "added on")},
        }
        line = _format_detail_structure_log("12345678", structure)
        self.assertLessEqual(len(line), 300)
        self.assertIn("n=99", line)
        self.assertIn("90000/obj", line)
        self.assertIn("80000/obj", line)
        self.assertIn("50000/js", line)
        # Keys were trimmed (neither entry's key names survive),
        # and the second ld type is capped to "+1", not dropped
        # silently — the reader can see something was cut.
        self.assertNotIn("someOtherLongKey", line)
        self.assertNotIn("anotherKey", line)
        self.assertNotIn("Offer", line)
        self.assertIn("+1]", line)
        for key in structure["contains"]:
            self.assertIn(f"{key}=false", line)

    def test_structure_line_budget_enforcer_drops_smallest_largest(self):
        # Extreme case: 6-digit lengths on top of the moderate
        # case — after keys and the extra ld type are gone the
        # line is still over budget, so the smallest largest
        # entry is dropped (first entries survive).
        structure = {
            "script_count": 99,
            "scripts": [],
            "json_ld_types": ["RealEstateListing", "Offer"],
            "largest_inline_scripts": [
                {"length": 120000, "json_kind": "object",
                 "json_top_keys": ["priceChangeHistory", "propertyData"],
                 "starts_with": ""},
                {"length": 80000, "json_kind": "object",
                 "json_top_keys": ["anotherKey", "moreKeys"],
                 "starts_with": ""},
                {"length": 50000, "json_kind": "not-json",
                 "json_top_keys": [], "starts_with": ""},
            ],
            "contains": {key: False for key in (
                "priceHistory", "priceChanges", "priceChangeHistory",
                "soldPrice", "propertyData", "__next_f",
                "application/ld+json", "price history", "reduced on",
                "added on")},
        }
        line = _format_detail_structure_log("12345678", structure)
        self.assertLessEqual(len(line), 300)
        self.assertIn("120000/obj", line)
        self.assertIn("80000/obj", line)
        self.assertNotIn("50000/js", line)
        for key in structure["contains"]:
            self.assertIn(f"{key}=false", line)

    def test_structure_line_keys_only_when_json(self):
        # A big NOT-JSON inline script must contribute length +
        # kind only: no key names may leak onto the line, even
        # when the script source literally contains a key-like
        # word (the old format's starts_with is gone too).
        html = ("<script>var someState = {priceHistory: []}; // "
                + "x" * 5000 + "</script>")
        structure = diagnose_detail_page_structure(html)
        self.assertEqual(
            structure["largest_inline_scripts"][0]["json_kind"],
            "not-json")
        line = _format_detail_structure_log("1", structure)
        self.assertIn("/js", line)
        self.assertNotIn("someState", line)
        self.assertNotIn("keys=", line)
        self.assertLessEqual(len(line), 300)

    def test_structure_does_not_change_parsing(self):
        # The fixture page literally contains "priceHistory" in an
        # inline blob — the parser must STILL return nothing: the
        # structure diagnosis never feeds parsing, so no new carrier
        # is smuggled in through the back door.
        detail = parse_detail_html(self.RM_STRUCTURE_HTML)
        self.assertEqual(detail["priceHistory"], [])
        self.assertIsNone(detail["description"])
        self.assertIsNone(detail["soldPrice"])

    def test_wiring_loaded_branch_logs_structure_line(self):
        async def load(item):
            return (self.RM_STRUCTURE_HTML,
                    "3 bed flat for sale | Rightmove", 200, False)

        pushed, logs, counts = self._run(_round8_items(1), load)
        self.assertEqual(len(pushed), 1)
        self.assertEqual(pushed[0]["priceHistory"], [])
        self.assertEqual(counts["no_next_data"], 1)
        self.assertEqual(counts["loaded"], 1)
        joined = "\n".join(logs)
        self.assertIn("detail_no_next_data", joined)
        structure_lines = [l for l in logs if "page-structure" in l]
        self.assertEqual(len(structure_lines), 1)
        detail_idx = next(i for i, l in enumerate(logs)
                          if "detail_no_next_data" in l)
        struct_idx = logs.index(structure_lines[0])
        self.assertGreater(struct_idx, detail_idx)
        self.assertIn("RealEstateListing", structure_lines[0])
        self.assertIn("priceHistory=true", structure_lines[0])
        self.assertLessEqual(len(structure_lines[0]), 300)
        # Round 11: the response sniffer lives in run_browser, not
        # in _enrich_details_and_push — no api-response line here.
        self.assertFalse([l for l in logs if "api-response" in l])

    def test_wiring_history_ok_logs_no_structure_line(self):
        async def load(item):
            return (RM_DETAIL_HTML, "3 bed flat | Rightmove", 200, False)

        _pushed, logs, counts = self._run(_round8_items(1), load)
        self.assertEqual(counts["with_history"], 1)
        self.assertFalse([l for l in logs if "page-structure" in l])

    def test_wiring_challenge_logs_no_structure_line(self):
        async def load(item):
            return (RM_CHALLENGE_HTML,
                    "Please verify you are a human", 200, True)

        _pushed, logs, counts = self._run(_round8_items(1), load)
        self.assertEqual(counts["challenged"], 1)
        self.assertFalse([l for l in logs if "page-structure" in l])


class TestDetailResponseSniffingRound11(unittest.TestCase):
    """Round 11: detail-page response sniffing (diagnosis only).

    The page is a React shell with no data JSON in the HTML, so
    the data may arrive over a later network request. The sniffer
    logs one compact line per JSON response (URL host+path +
    top-level keys only) — no body, price, or personal data is
    ever stored, and nothing sniffed feeds the parser. These
    tests use fake response objects: the real listener lives in
    run_browser, which unit tests cannot drive.
    """

    class _FakeResponse:
        def __init__(self, url, body=None, body_error=None):
            self.url = url
            self._body = body
            self._body_error = body_error

        async def body(self):
            if self._body_error is not None:
                raise self._body_error
            return self._body

    def _run_log(self, responses):
        logs: list[str] = []
        asyncio.run(_log_sniffed_responses("12345678", responses,
                                           logs.append))
        return logs

    def test_summarize_object_caps_keys(self):
        body = json.dumps({f"k{i}": i for i in range(12)}).encode()
        summary = _summarize_json_body(body)
        self.assertEqual(summary["kind"], "object")
        self.assertEqual(len(summary["keys"]), 10)
        self.assertEqual(summary["keys"][0], "k0")
        self.assertIsNone(summary["len"])

    def test_summarize_array_uses_first_item_keys(self):
        body = json.dumps([{"a": 1, "b": 2}, {"a": 3}]).encode()
        summary = _summarize_json_body(body)
        self.assertEqual(summary["kind"], "array")
        self.assertEqual(summary["len"], 2)
        self.assertEqual(summary["keys"], ["a", "b"])

    def test_summarize_non_json_is_none(self):
        self.assertIsNone(_summarize_json_body(b"<html>nope</html>"))
        self.assertIsNone(_summarize_json_body(b"5"))
        self.assertIsNone(_summarize_json_body(b""))

    def test_sniffed_url_strips_query_and_caps(self):
        url = ("https://api.rightmove.co.uk/api/_search?"
               "locationIdentifier=REGION%5E87490&" + "x" * 200)
        short = _sniffed_response_url(url)
        self.assertTrue(short.startswith("api.rightmove.co.uk/api/_search"))
        self.assertNotIn("locationIdentifier", short)
        self.assertLessEqual(len(short), 120)

    def test_format_object_and_array_lines(self):
        line = _format_sniffed_response_log(
            "1", "https://api.rightmove.co.uk/api/property/123",
            {"kind": "object", "keys": ["propertyData"], "len": None})
        self.assertEqual(
            line, "detail 1: api-response "
            "api.rightmove.co.uk/api/property/123 keys=['propertyData']")
        line = _format_sniffed_response_log(
            "1", "https://api.rightmove.co.uk/api/search",
            {"kind": "array", "keys": ["id"], "len": 24})
        self.assertIn("array n=24 keys=['id']", line)
        self.assertEqual(
            _format_sniffed_response_log("1", "https://x.co.uk/a", None),
            "detail 1: api-response x.co.uk/a not-json")

    def test_log_none_when_no_json_responses(self):
        # Absence is evidence too: no API traffic behind the page.
        logs = self._run_log([])
        self.assertEqual(logs, ["detail 12345678: api-response none"])

    def test_log_one_line_per_response_then_cap(self):
        responses = [
            self._FakeResponse(
                f"https://api.rightmove.co.uk/api/r{i}",
                json.dumps({"k": i}).encode())
            for i in range(12)
        ]
        logs = self._run_log(responses)
        self.assertEqual(len(logs), 10)
        self.assertTrue(all("api-response" in l for l in logs))
        self.assertIn("api/r0", logs[0])
        self.assertIn("api/r9", logs[9])
        self.assertFalse(any("api/r10" in l for l in logs))

    def test_log_body_too_large_unreadable_and_not_json(self):
        logs = self._run_log([
            self._FakeResponse("https://x.co.uk/big", b"x" * 1_000_001),
            self._FakeResponse("https://x.co.uk/bad", None,
                               body_error=RuntimeError("closed")),
            self._FakeResponse("https://x.co.uk/html", b"<html/>"),
        ])
        self.assertEqual(len(logs), 3)
        self.assertIn("body>1MB", logs[0])
        self.assertIn("unreadable", logs[1])
        self.assertIn("not-json", logs[2])

    def test_log_never_raises_on_broken_response(self):
        class _BrokenUrlResponse:
            @property
            def url(self):
                raise RuntimeError("gone")

            async def body(self):
                return b"{}"

        logs = self._run_log([_BrokenUrlResponse()])
        self.assertEqual(logs, [])

    def test_schema_switch_exists_default_on_boolean(self):
        schema_path = os.path.join(
            os.path.dirname(__file__), "..", ".actor", "input_schema.json")
        with open(schema_path, encoding="utf-8") as fh:
            schema = json.load(fh)
        prop = schema["properties"]["sniffDetailResponses"]
        self.assertEqual(prop["type"], "boolean")
        self.assertIs(prop["default"], True)


if __name__ == "__main__":
    unittest.main()
