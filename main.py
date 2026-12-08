
import os
import re
import json
import html
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

PRODUCT_URL = (
    "https://direct.playstation.com/en-gb/"
    "buy-consoles/playstation5-pro-console-2-tb"
)

PRODUCT_NAME = "PlayStation 5 Pro Console - 2TB"
STATE_FILE = Path("state.json")


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts)


def get_page():
    request = urllib.request.Request(
        PRODUCT_URL,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; PS5StockChecker/1.0)",
            "Accept-Language": "en-GB,en;q=0.9",
        },
    )

    with urllib.request.urlopen(request, timeout=25) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP status: {response.status}")

        return response.read().decode("utf-8", errors="replace")


def check_stock():
    page = get_page()

    parser = TextExtractor()
    parser.feed(page)

    text = html.unescape(parser.get_text()).lower()
    text = re.sub(r"\s+", " ", text)

    if "playstation 5 pro" not in text and "playstation®5 pro" not in text:
        return "UNKNOWN", None

    out_signals = [
        "currently out of stock",
        "out of stock",
        "not available for purchase",
    ]

    if any(signal in text for signal in out_signals):
        return "OUT_OF_STOCK", None

    in_signals = [
        "add to basket",
        "add to cart",
    ]

    if any(signal in text for signal in in_signals):
        price_match = re.search(r"£\s?[\d,]+(?:\.\d{2})?", text)
        price = price_match.group(0) if price_match else "Fiyat belirtilmemiş"
        return "IN_STOCK", price

    return "UNKNOWN", None


def read_state():
    if not STATE_FILE.exists():
        return {}

    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_state(state):
    STATE_FILE.write_text(
        json.dumps(state, indent=2),
        encoding="utf-8",
    )


def send_telegram(message):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    data = json.dumps({
        "chat_id": chat_id,
        "text": message,
        "disable_web_page_preview": False,
    }).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode())

    if not result.get("ok"):
        raise RuntimeError("Telegram mesajı gönderilemedi.")


def main():
    print(f"Kontrol ediliyor: {PRODUCT_NAME}")

    try:
        status, price = check_stock()
    except Exception as error:
        print(f"UNKNOWN - Sayfa kontrol edilemedi: {error}")
        return

    print(f"Durum: {status}")

    if status == "UNKNOWN":
        print("Stok durumu doğrulanamadı. Bildirim gönderilmeyecek.")
        return

    state = read_state()
    previous_status = state.get("playstation_direct")

    if status == "IN_STOCK" and previous_status != "IN_STOCK":
        message = (
            "🎮 PS5 PRO STOKTA!\n\n"
            f"Mağaza: PlayStation Direct UK\n"
            f"Ürün: {PRODUCT_NAME}\n"
            f"Fiyat: {price}\n"
            "Satıcı: PlayStation Direct\n\n"
            f"Ürüne git: {PRODUCT_URL}"
        )

        send_telegram(message)
        print("Telegram stok bildirimi gönderildi.")

    elif status == "OUT_OF_STOCK":
        print("Ürün stokta değil.")

    else:
        print("Yeni stok bildirimi gerekmiyor.")

    state["playstation_direct"] = status
    save_state(state)


if __name__ == "__main__":
    main()
