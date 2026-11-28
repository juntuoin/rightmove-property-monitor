# Display information (Console → Publishing → Display information)

Paste these into the Console by hand. The store Description and Icon
are **not** synced from the repo: `actor.json`'s `description` does
not propagate to the store page, and whether a repo-root `icon.png`
is picked up by the Console build is unverified (Jobindex uses the
same convention — repo-root `icon.png`, 1600×1600 — also unverified).
The display title below is likewise a Console-side field: paste it
under Publishing → Display information. The Actor slug is unchanged.

## Display title (61 / 63 chars)

> Rightmove Property Monitor — New Listings & Price Drop Alerts

Core selling point (one only, against the stage-0 business problem):
price-drop alerts for UK buyers watching a target area — the drop
alert is the product, not a feature.

## Description (259 / 300 chars)

> Watch a UK area on Rightmove for new for-sale listings and price changes, with alerts to webhook, Slack or Telegram. List-only: no detail pages are loaded, so runs are fast and priceHistory is always empty — Rightmove detail pages carry no price-history data.

## Icon

`icon.png` in the repo root, 512×512 PNG (Console accepts 100–512px):
green background, white house, gold key. Replaces the default
initial-letter placeholder.
