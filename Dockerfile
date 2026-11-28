FROM apify/actor-python:3.12

# Copy dependency list first so Docker layer caching works.
COPY requirements.txt ./

RUN echo "Python version:" \
    && python3 --version \
    && pip install --no-cache-dir -r requirements.txt

# Playwright's node binary needs libatomic.so.1 to start; the base image
# lacks it, so install it first — otherwise "playwright install
# --with-deps" itself cannot run to install its dependencies.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*

# Install Playwright's Chromium browser (last-resort fallback; the Actor
# uses Camoufox as its primary browser path).
RUN playwright install chromium --with-deps

# Camoufox is Firefox-based: its binary needs the Firefox system
# libraries (notably libgtk-3.so.0). The Chromium deps above do not
# guarantee them, and build 0.0.4 of the Trustpilot probe died at launch
# on the missing lib. install-deps pulls the OS packages without
# downloading another browser.
RUN playwright install-deps firefox

# Camoufox (Firefox-based anti-detect browser) is the primary browser
# path: same stack as Boat24 0.0.41. Pre-fetch the browser at build time
# so the Actor does not download it on every run — the bundle is ~2.4 GB.
# Camoufox unpacks into TMPDIR on first launch; point it at a directory
# on the image disk, not a small tmpfs /tmp.
ENV TMPDIR=/usr/src/app/.tmp
RUN mkdir -p /usr/src/app/.tmp && python3 -m camoufox fetch

COPY . ./

CMD ["python3", "-m", "src.main"]
