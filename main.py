
import os
import re
import json
import html
import urllib.request
import urllib.error
from html.parser import HTMLParser

PRODUCTS = [
    {
        "name": "PlayStation Direct",
        "url": "https://www.playstation.com/en-gb/ps5/ps5-pro/buy-now/",
    },
    {
        "name": "Argos",
        "url": "https://www.argos.co.uk/product/7797426",
    },
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-GB,en;q=0.9",
}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = []
        self.in_title = False
        self.scripts = []
        self.in_json_script = False
        self.current_script = []
        self.meta = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag == "title":
            self.in_title = True

        if tag == "meta":
            self.meta.append(attrs)

        if tag == "script":
            script_type = attrs.get("type", "").lower()
            if "ld+json" in script_type:
                self.in_json_script = True
                self.current_script = []

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

        if tag == "script" and self.in_json_script:
            self.scripts.append("".join(self.current_script))
            self.current_script = []
            self.in_json_script = False

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)

        if self.in_json_script:
            self.current_script.append(data)
        else:
            self.text.append(data)


def walk_json(data):
    if isinstance(data, dict):
        yield data
        for value in data.values():
            yield from walk_json(value)
    elif isinstance(data, list):
        for item in data:
            yield from walk_json(item)


def get_product_data(parser):
    for script in parser.scripts:
        try:
            data = json.loads(script)
        except Exception:
            continue

        for item in walk_json(data):
            product_type = item.get("@type", "")
            if isinstance(product_type, list):
                product_type = " ".join(product_type)

            name = str(item.get("name", ""))

            if (
                "product" not in str(product_type).lower()
                or not re.search(r"ps5|playstation", name, re.I)
                or not re.search(r"pro", name, re.I)
            ):
                continue

            offers = item.get("offers", {})
            if isinstance(offers, list):
                offers = offers[0] if offers else {}

            if isinstance(offers, dict) and "offers" in offers:
                nested = offers.get("offers")
                if isinstance(nested, list):
                    offers = nested[0] if nested else {}
                elif isinstance(nested, dict):
                    offers = nested

            price = None
            availability = None

            if isinstance(offers, dict):
                price = offers.get("price")
                availability = offers.get("availability")

                if price is None:
                    price_spec = offers.get("priceSpecification", {})
                    if isinstance(price_spec, dict):
                        price = price_spec.get("price")

            return {
                "product_name": name,
                "price": price,
                "availability": availability,
            }

    return None


def get_meta_value(parser, *keys):
    for meta in parser.meta:
        key = (
            meta.get("property")
            or meta.get("name")
            or meta.get("itemprop")
            or ""
        ).lower()

        if key in keys:
            return meta.get("content")

    return None


def check_product(product):
    print()
    print("=" * 55)
    print("Checking:", product["name"])
    print("URL:", product["url"])

    request = urllib.request.Request(
        product["url"],
        headers=HEADERS,
    )

    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            code = response.status
            final_url = response.geturl()
            page = response.read(4_000_000).decode(
                "utf-8", errors="ignore"
            )

        print("HTTP:", code)
        print("Final URL:", final_url)

    except urllib.error.HTTPError as error:
        if error.code == 403:
            return {
                "name": product["name"],
                "status": "BLOCKED_403",
                "detail": "Mağaza GitHub isteğini engelledi.",
            }

        return {
            "name": product["name"],
            "status": f"HTTP_{error.code}",
            "detail": str(error),
        }

    except Exception as error:
        return {
            "name": product["name"],
            "status": "CONNECTION_ERROR",
            "detail": str(error)[:180],
        }

    parser = PageParser()
    parser.feed(page)

    title = html.unescape(" ".join(parser.title)).strip()
    visible_text = html.unescape(" ".join(parser.text)).lower()
    visible_text = re.sub(r"\s+", " ", visible_text)

    print("Page title:", title[:150])

    product_data = get_product_data(parser)

    if not product_data:
        product_name = get_meta_value(
            parser, "og:title", "twitter:title"
        )

        if product_name and re.search(
            r"ps5|playstation", product_name, re.I
        ) and re.search(r"pro", product_name, re.I):
            product_data = {
                "product_name": product_name,
                "price": get_meta_value(
                    parser,
                    "product:price:amount",
                    "og:price:amount",
                ),
                "availability": get_meta_value(
                    parser,
                    "product:availability",
                ),
            }

    if not product_data:
        if (
            "captcha" in visible_text
            or "pardon our interruption" in title.lower()
            or "access denied" in visible_text
        ):
            return {
                "name": product["name"],
                "status": "BOT_CHALLENGE",
                "detail": "Güvenlik kontrolü gösterildi.",
            }

        return {
            "name": product["name"],
            "status": "PRODUCT_NOT_CONFIRMED",
            "detail": "Sayfa açıldı ancak PS5 Pro ürün verisi doğrulanamadı.",
        }

    product_name = product_data["product_name"]
    price = product_data["price"]
    availability = str(
        product_data["availability"] or ""
    ).lower()

    print("Product:", product_name)
    print("Structured price:", price)
    print("Structured availability:", availability)

    if price is not None:
        try:
            numeric_price = float(str(price).replace(",", ""))
            if not 400 <= numeric_price <= 1000:
                price_result = "SUSPICIOUS_PRICE"
            else:
                price_result = f"£{numeric_price:.2f}"
        except Exception:
            price_result = "PRICE_UNREADABLE"
    else:
        price_result = "PRICE_NOT_FOUND"

    if "instock" in availability:
        stock = "IN_STOCK_SCHEMA"
    elif "outofstock" in availability:
        stock = "OUT_OF_STOCK_SCHEMA"
    elif "preorder" in availability:
        stock = "PREORDER_SCHEMA"
    elif "discontinued" in availability:
        stock = "DISCONTINUED_SCHEMA"
    else:
        stock = "STOCK_UNKNOWN"

    return {
        "name": product["name"],
        "status": stock,
        "detail": (
            f"Ürün: {product_name}; "
            f"Fiyat: {price_result}; "
            f"Stok: {stock}"
        ),
    }


def send_telegram(message):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print("Telegram secrets bulunamadı.")
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    payload = {
        "chat_id": chat_id,
        "text": message,
        "disable_web_page_preview": True,
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            print("Telegram raporu gönderildi:", response.status)
    except Exception as error:
        print("Telegram hatası:", error)


def main():
    print("=" * 55)
    print("PS5 PRO - PLAYSTATION DIRECT + ARGOS")
    print("=" * 55)

    results = []

    for product in PRODUCTS:
        result = check_product(product)
        results.append(result)
        print("RESULT:", result["status"])
        print("DETAIL:", result["detail"])

    print()
    print("=" * 55)
    print("FINAL REPORT")
    print("=" * 55)

    for result in results:
        print(result["name"], "-", result["status"])
        print(result["detail"])

    message = [
        "🎮 PS5 PRO UK - 2 MAGAZA TESTI",
        "",
    ]

    for result in results:
        message.append(
            f"{result['name']}\n"
            f"Sonuç: {result['status']}\n"
            f"{result['detail']}"
        )

    message.append(
        "\nBu test stok alarmı değildir. "
        "Yalnızca ürün ve stok verisini okuma denemesidir."
    )

    send_telegram("\n\n".join(message))


if __name__ == "__main__":
    main()
