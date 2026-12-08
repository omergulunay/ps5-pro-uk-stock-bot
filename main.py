
import json
import os
import re
import time
import urllib.request
import urllib.error
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

STATE_FILE = Path("state.json")

PRODUCTS = [
    {
        "store": "PlayStation Direct",
        "name": "PS5 Pro 2TB",
        "url": "https://direct.playstation.com/en-gb/buy-consoles/playstation5-pro-console-2-tb",
        "host": "direct.playstation.com",
    },
    {
        "store": "Currys",
        "name": "PS5 Pro 2TB",
        "url": "https://www.currys.co.uk/gaming/consoles/consoles/sony/ps5-pro",
        "host": "currys.co.uk",
    },
    {
        "store": "Smyths Toys",
        "name": "PS5 Pro 2TB",
        "url": "https://www.smythstoys.com/uk/en-gb/gaming-and-tech/playstation-5/playstation-5-consoles/playstation-5-pro-console-2tb-digital-edition-slim/p/244166",
        "host": "smythstoys.com",
    },
    {
        "store": "EE",
        "name": "PS5 Pro 2TB",
        "url": "https://ee.co.uk/products/ps5-pro-console-b-chassis?capacity=2TB&color=color-code-F4F4F2",
        "host": "ee.co.uk",
    },
    {
        "store": "Argos",
        "name": "PS5 Pro 2TB",
        "url": "https://www.argos.co.uk/product/7797426",
        "host": "argos.co.uk",
    },
    {
        "store": "Very",
        "name": "PS5 Pro 2TB",
        "url": "https://www.very.co.uk/playstation-playstationreg5-pro-console-2tb/1601230869.prd",
        "host": "very.co.uk",
    },
    {
        "store": "Very",
        "name": "PS5 Pro Saros Bundle",
        "url": "https://www.very.co.uk/playstation-playstationreg5-pro-console-2tb-with-sarostrade-amp-disc-drive/1601288158.prd",
        "host": "very.co.uk",
    },
    {
        "store": "Very",
        "name": "PS5 Pro Battlefield Bundle",
        "url": "https://www.very.co.uk/playstation-playstationreg5-pro-console-2tb-with-battlefield-6-amp-disc-drive/1601238400.prd",
        "host": "very.co.uk",
    },
    {
        "store": "John Lewis",
        "name": "PS5 Pro 2TB",
        "url": "https://www.johnlewis.com/playstation-5-pro-console-with-dualsense-controller/p114409149",
        "host": "johnlewis.com",
    },
    {
        "store": "Harvey Norman",
        "name": "PS5 Pro 2TB",
        "url": "https://www.harveynorman.co.uk/products/sony-playstation-5-pro-console",
        "host": "harveynorman.co.uk",
    },
    {
        "store": "The Entertainer",
        "name": "PS5 Pro 2TB",
        "url": "https://www.thetoyshop.com/brands/sony-playstation/ps5?page=2",
        "host": "thetoyshop.com",
    },
    {
        "store": "HMV",
        "name": "PS5 Pro",
        "url": "https://hmv.com/store/gaming/playstation-consoles",
        "host": "hmv.com",
    },
    {
        "store": "ShopTo",
        "name": "PS5 Pro 2TB",
        "url": "https://www.shopto.net/en/ps5hw93-playstation5-pro-console-p1182475/",
        "host": "shopto.net",
    },
    {
        "store": "AO",
        "name": "PS5 Pro 2TB",
        "url": "https://ao.com/l/consoles-18067-priced_more_than_500-playstation_5_pro/1-20-23-219/107-290-291/",
        "host": "ao.com",
    },
    {
        "store": "Costco UK",
        "name": "PS5 Pro 2TB",
        "url": "https://www.costco.co.uk/TVs-Electronics-Security/Gaming-PCs-Consoles/Playstation-5-Pro-Console-2TB-in-White/p/537947",
        "host": "costco.co.uk",
    },
    {
        "store": "O2",
        "name": "PS5 Pro Bundle",
        "url": "https://www.o2.co.uk/shop/playstation/ps5-pro-console-with-gtavi-and-dualsense-edge-wireless-controller?saleTypes=device-only",
        "host": "o2.co.uk",
    },
    {
        "store": "Scan",
        "name": "PS5 Pro 2TB",
        "url": "https://www.scan.co.uk/products/sony-playstation-ps5-pro-slim-gaming-console-high-speed-2tb-ssd-ray-tracing-hdr-dualsense-controller",
        "host": "scan.co.uk",
    },
    {
        "store": "Overclockers UK",
        "name": "PS5 Pro 2TB",
        "url": "https://www.overclockers.co.uk/sony-playstation-5-pro-console-2tb-ps5-pro-gam-sony-09196.html",
        "host": "overclockers.co.uk",
    },
]

OUT_WORDS = [
    "out of stock",
    "currently unavailable",
    "currently out of stock",
    "sold out",
    "notify me when available",
    "no longer available",
    "not available for purchase",
    "unavailable for delivery",
]

IN_WORDS = [
    "add to basket",
    "add to bag",
    "add to trolley",
    "buy now",
    "in stock",
    "available to order",
    "available for delivery",
]

MARKETPLACE_WORDS = [
    "marketplace seller",
    "sold by a marketplace seller",
    "sold by third party",
    "third-party seller",
    "fulfilled by a third party",
    "sold and shipped by a partner",
]


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text_parts = []
        self.json_ld = []
        self.in_script = False
        self.script_type = ""
        self.current_script = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag.lower() == "script":
            self.in_script = True
            self.script_type = attrs.get("type", "").lower()
            self.current_script = []

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self.in_script:
            if "ld+json" in self.script_type:
                self.json_ld.append("".join(self.current_script))

            self.in_script = False
            self.script_type = ""
            self.current_script = []

    def handle_data(self, data):
        if self.in_script:
            self.current_script.append(data)
        else:
            self.text_parts.append(data)


def load_state():
    """Read old and new state.json formats safely."""
    try:
        data = json.loads(
            STATE_FILE.read_text(encoding="utf-8")
        )

        if not isinstance(data, dict):
            return {}

        fixed = {}

        for key, value in data.items():
            if isinstance(value, dict):
                fixed[key] = value

            elif isinstance(value, str):
                fixed[key] = {"status": value}

            else:
                fixed[key] = {"status": "UNKNOWN"}

        return fixed

    except Exception:
        return {}


def save_state(state):
    STATE_FILE.write_text(
        json.dumps(state, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def send_telegram(message):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print("Telegram secrets are missing.")
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    payload = json.dumps({
        "chat_id": chat_id,
        "text": message,
        "disable_web_page_preview": False
    }).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))

            if result.get("ok"):
                print("Telegram notification sent.")
                return True

            print("Telegram rejected the message.")
            return False

    except Exception as error:
        print("Telegram error:", error)
        return False


def fetch_page(product):
    request = urllib.request.Request(
        product["url"],
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-GB,en;q=0.9",
            "Cache-Control": "no-cache",
        }
    )

    with urllib.request.urlopen(request, timeout=25) as response:
        final_host = urlparse(response.geturl()).netloc.lower()
        expected_host = product["host"].lower()

        if not (
            final_host == expected_host
            or final_host.endswith("." + expected_host)
        ):
            raise ValueError(
                "Redirected away from the retailer's own website"
            )

        raw = response.read()
        encoding = response.headers.get_content_charset() or "utf-8"
        html = raw.decode(encoding, errors="replace")

    parser = PageParser()
    parser.feed(html)

    visible_text = unescape(" ".join(parser.text_parts))
    visible_text = re.sub(r"\s+", " ", visible_text).lower()

    return visible_text, parser.json_ld


def find_product_context(text):
    patterns = [
        r"playstation.{0,15}5.{0,10}pro",
        r"ps5.{0,10}pro",
    ]

    contexts = []

    for pattern in patterns:
        for match in re.finditer(pattern, text, re.I):
            start = max(0, match.start() - 700)
            end = min(len(text), match.end() + 1000)
            contexts.append(text[start:end])

    return " ".join(contexts)


def get_product_json_availability(json_blocks):
    """Only use availability attached to a matching PS5 Pro Product."""
    found = []

    def walk(obj):
        if isinstance(obj, dict):
            types = obj.get("@type", [])
            if isinstance(types, str):
                types = [types]

            name = str(obj.get("name", "")).lower()
            is_product = any(
                str(item).lower() == "product"
                for item in types
            )
            is_ps5_pro = (
                "ps5 pro" in name
                or "playstation 5 pro" in name
            )

            if is_product and is_ps5_pro:
                offers = obj.get("offers", [])

                if isinstance(offers, dict):
                    offers = [offers]

                for offer in offers if isinstance(offers, list) else []:
                    if isinstance(offer, dict):
                        availability = offer.get("availability", "")
                        if availability:
                            found.append(str(availability).lower())

            for value in obj.values():
                walk(value)

        elif isinstance(obj, list):
            for value in obj:
                walk(value)

    for block in json_blocks:
        try:
            walk(json.loads(block))
        except Exception:
            continue

    if any(
        "outofstock" in value or "soldout" in value
        for value in found
    ):
        return "OUT_OF_STOCK"

    if any(
        "instock" in value or "limitedavailability" in value
        for value in found
    ):
        return "IN_STOCK"

    return "UNKNOWN"


def check_seller(text, product):
    if any(word in text for word in MARKETPLACE_WORDS):
        return False, "Third-party/marketplace wording detected"

    return True, (
        "Retailer website; no third-party wording detected. "
        "Seller identity is not independently confirmed."
    )


def check_product(product):
    print(
        f"\nChecking: {product['store']} - {product['name']}"
    )

    try:
        text, json_blocks = fetch_page(product)

        context = find_product_context(text)

        if not context:
            print("Result: UNKNOWN - product not found on page")
            return "UNKNOWN", "Seller not verified", ""

        seller_ok, seller_note = check_seller(text, product)

        if not seller_ok:
            print("Result: UNKNOWN -", seller_note)
            return "UNKNOWN", seller_note, ""

        structured_status = get_product_json_availability(
            json_blocks
        )

        if structured_status != "UNKNOWN":
            status = structured_status
        else:
            out_found = any(
                word in context for word in OUT_WORDS
            )
            in_found = any(
                word in context for word in IN_WORDS
            )

            if out_found:
                status = "OUT_OF_STOCK"
            elif in_found:
                status = "IN_STOCK"
            else:
                status = "UNKNOWN"

        price_match = re.search(
            r"£\s?[\d,]+(?:\.\d{2})?",
            context
        )

        price = (
            price_match.group(0)
            if price_match
            else "Price not detected"
        )

        print("Seller check:", seller_note)
        print("Result:", status)
        print("Price:", price)

        return status, seller_note, price

    except urllib.error.HTTPError as error:
        print(f"Page error: HTTP {error.code}")
        return "UNKNOWN", f"HTTP {error.code}", ""

    except Exception as error:
        print("Page error:", str(error)[:250])
        return "UNKNOWN", str(error)[:150], ""


def main():
    state = load_state()

    print("Total product pages:", len(PRODUCTS))

    for product in PRODUCTS:
        key = product["store"] + "|" + product["name"]

        old_record = state.get(key, {})
        if isinstance(old_record, str):
            old_status = old_record
        elif isinstance(old_record, dict):
            old_status = old_record.get("status", "UNKNOWN")
        else:
            old_status = "UNKNOWN"

        status, seller_note, price = check_product(product)

        if status == "UNKNOWN":
            print("Could not verify stock. No alert.")
            continue

        if status == "IN_STOCK":
            if old_status != "IN_STOCK":
                message = (
                    "🎮 PS5 PRO STOCK ALERT\n\n"
                    f"Store: {product['store']}\n"
                    f"Product: {product['name']}\n"
                    f"Price: {price}\n"
                    f"Seller: {seller_note}\n"
                    "Stock: IN STOCK\n\n"
                    f"Direct link: {product['url']}"
                )

                sent = send_telegram(message)

                if sent:
                    state[key] = {
                        "status": "IN_STOCK",
                        "price": price,
                        "url": product["url"],
                        "checked_at": time.strftime(
                            "%Y-%m-%d %H:%M:%S UTC",
                            time.gmtime()
                        )
                    }
            else:
                print("Still in stock. No repeated alert.")

                state[key] = {
                    "status": "IN_STOCK",
                    "price": price,
                    "url": product["url"],
                    "checked_at": time.strftime(
                        "%Y-%m-%d %H:%M:%S UTC",
                        time.gmtime()
                    )
                }

        elif status == "OUT_OF_STOCK":
            print("Product is out of stock.")

            state[key] = {
                "status": "OUT_OF_STOCK",
                "price": price,
                "url": product["url"],
                "checked_at": time.strftime(
                    "%Y-%m-%d %H:%M:%S UTC",
                    time.gmtime()
                )
            }

        time.sleep(1)

    save_state(state)
    print("\nAll checks completed.")


if __name__ == "__main__":
    main()
