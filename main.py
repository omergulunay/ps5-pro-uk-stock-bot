
import os
import re
import json
import html
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

STATE_FILE = Path("state.json")

PRODUCTS = [
    {
        "store": "PlayStation Direct",
        "name": "PS5 Pro 2TB",
        "url": "https://direct.playstation.com/en-gb/buy-consoles/playstation5-pro-console-2-tb"
    },
    {
        "store": "Smyths Toys",
        "name": "PS5 Pro 2TB",
        "url": "https://www.smythstoys.com/uk/en-gb/gaming-and-tech/playstation-5/playstation-5-consoles/playstation-5-pro-console-2tb-digital-edition-slim/p/244166"
    },
    {
        "store": "EE",
        "name": "PS5 Pro 2TB",
        "url": "https://ee.co.uk/products/ps5-pro-console-b-chassis?capacity=2TB&color=color-code-F4F4F2"
    },
    {
        "store": "Argos",
        "name": "PS5 Pro 2TB",
        "url": "https://www.argos.co.uk/product/7797426"
    },
    {
        "store": "Very",
        "name": "PS5 Pro 2TB",
        "url": "https://www.very.co.uk/playstation-playstationreg5-pro-console-2tb/1601230869.prd"
    },
    {
        "store": "Very",
        "name": "PS5 Pro Saros Bundle",
        "url": "https://www.very.co.uk/playstation-playstationreg5-pro-console-2tb-with-sarostrade-amp-disc-drive/1601288158.prd"
    },
    {
        "store": "Very",
        "name": "PS5 Pro Battlefield Bundle",
        "url": "https://www.very.co.uk/playstation-playstationreg5-pro-console-2tb-with-battlefield-6-amp-disc-drive/1601238400.prd"
    },
    {
        "store": "John Lewis",
        "name": "PS5 Pro 2TB",
        "url": "https://www.johnlewis.com/playstation-5-pro-console-with-dualsense-controller/p114409149"
    },
    {
        "store": "Harvey Norman",
        "name": "PS5 Pro 2TB",
        "url": "https://www.harveynorman.co.uk/products/sony-playstation-5-pro-console"
    },
    {
        "store": "The Entertainer",
        "name": "PS5 Pro 2TB",
        "url": "https://www.thetoyshop.com/brands/sony-playstation/ps5?page=2"
    },
    {
        "store": "HMV",
        "name": "PS5 Pro",
        "url": "https://hmv.com/store/gaming/playstation-consoles"
    },
    {
        "store": "ShopTo",
        "name": "PS5 Pro 2TB",
        "url": "https://www.shopto.net/en/ps5hw93-playstation5-pro-console-p1182475/"
    },
    {
        "store": "AO",
        "name": "PS5 Pro 2TB",
        "url": "https://ao.com/l/consoles-18067-priced_more_than_500-playstation_5_pro/1-20-23-219/107-290-291/"
    }
]

OUT_WORDS = [
    "out of stock",
    "currently out of stock",
    "sold out",
    "not available for purchase",
    "no longer available to purchase",
    "end of life",
    "sorry, this one's gone",
    "sorry this one is out of stock"
]

IN_WORDS = [
    "in stock",
    "add to basket",
    "add to trolley",
    "buy now",
    "available to order",
    "get it tomorrow"
]


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts)


def get_page(url):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; PS5StockMonitor/1.0)",
            "Accept-Language": "en-GB,en;q=0.9"
        }
    )

    with urllib.request.urlopen(request, timeout=25) as response:
        return response.read().decode("utf-8", errors="replace")


def check_product(product):
    try:
        page = get_page(product["url"])

        parser = TextParser()
        parser.feed(page)

        text = html.unescape(parser.get_text()).lower()
        text = re.sub(r"\s+", " ", text)

        # Find the PS5 Pro product context.
        positions = [
            m.start() for m in re.finditer(
                r"playstation.{0,5}5.{0,5}pro|ps5.{0,5}pro",
                text
            )
        ]

        if not positions:
            return "UNKNOWN", None

        contexts = [
            text[max(0, p - 500):p + 1200]
            for p in positions
        ]

        context = " ".join(contexts)

        # Out-of-stock signals take priority.
        if any(word in context for word in OUT_WORDS):
            return "OUT_OF_STOCK", None

        if any(word in context for word in IN_WORDS):
            price = re.search(r"£\s?[\d,]+(?:\.\d{2})?", context)
            return "IN_STOCK", price.group(0) if price else "Price not shown"

        return "UNKNOWN", None

    except Exception as error:
        print(f"Page error: {product['store']} - {error}")
        return "UNKNOWN", None


def read_state():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_state(state):
    STATE_FILE.write_text(
        json.dumps(state, indent=2),
        encoding="utf-8"
    )


def send_telegram(message):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    data = json.dumps({
        "chat_id": chat_id,
        "text": message,
        "disable_web_page_preview": False
    }).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode())

    if not result.get("ok"):
        raise RuntimeError("Telegram message failed")


def main():
    state = read_state()

    print(f"Total product pages: {len(PRODUCTS)}")

    for product in PRODUCTS:
        store = product["store"]
        name = product["name"]
        url = product["url"]

        key = store + "|" + name
        print(f"\nChecking: {store} - {name}")

        status, price = check_product(product)
        previous = state.get(key)

        print(f"Result: {status}")

        if status == "UNKNOWN":
            print("Could not verify stock. No alert.")
            continue

        if status == "IN_STOCK" and previous != "IN_STOCK":
            message = (
                "🎮 PS5 PRO STOCK ALERT!\n\n"
                f"Store: {store}\n"
                f"Product: {name}\n"
                f"Price: {price}\n"
                "Seller: Retailer product page\n\n"
                f"BUY HERE:\n{url}"
            )

            send_telegram(message)
            print("Telegram alert sent!")

        elif status == "OUT_OF_STOCK":
            print("Currently out of stock.")

        else:
            print("No new stock alert.")

        state[key] = status

    save_state(state)
    print("\nAll checks completed.")


if __name__ == "__main__":
    main()
