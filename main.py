
import os
import re
import json
import time
import html
import urllib.request
import urllib.error
from html.parser import HTMLParser
from urllib.parse import urlparse

# PS5 Pro UK - toplu erişim testi
# Amazon ve eBay özellikle dahil edilmemiştir.

PRODUCTS = [
    {
        "name": "PlayStation Direct",
        "url": "https://direct.playstation.com/en-gb/buy-consoles/playstation5-pro-console-2-tb",
    },
    {
        "name": "Argos",
        "url": "https://www.argos.co.uk/product/7797426",
    },
    {
        "name": "Currys",
        "url": "https://www.currys.co.uk/products/sony-playstation-5-pro-10272138.html",
    },
    {
        "name": "Smyths Toys",
        "url": "https://www.smythstoys.com/uk/en-gb/gaming-and-tech/playstation-5/playstation-5-consoles/playstation-5-pro-console-2tb-digital-edition-slim/p/244166",
    },
    {
        "name": "John Lewis",
        "url": "https://www.johnlewis.com/playstation-5-pro-console-with-dualsense-controller/p114409149",
    },
    {
        "name": "Very",
        "url": "https://www.very.co.uk/playstation-playstationreg5-pro-console-2tb/1601230869.prd",
    },
    {
        "name": "EE",
        "url": "https://ee.co.uk/products/ps5-pro-console-b-chassis?capacity=2TB&color=color-code-F4F4F2",
    },
    {
        "name": "AO",
        "url": "https://ao.com/product/p5hehwsny02440-playstation-playstation5-pro-game-console-white-109447-291.aspx",
    },
    {
        "name": "Costco UK",
        "url": "https://www.costco.co.uk/TVs-Electronics-Security/Gaming-PCs-Consoles/Playstation-5-Pro-Console-2TB-in-White/p/537947",
    },
    {
        "name": "Harvey Norman",
        "url": "https://www.harveynorman.co.uk/products/sony-playstation-5-pro-console",
    },
    {
        "name": "ShopTo",
        "url": "https://www.shopto.net/en/ps5hw93-playstation5-pro-console-p1182475/",
    },
    {
        "name": "Overclockers UK",
        "url": "https://www.overclockers.co.uk/sony-playstation-5-pro-console-2tb-ps5-pro/GAM-SON-09196.html",
    },
    {
        "name": "The Game Collection",
        "url": "https://www.thegamecollection.net/products/playstation-r-5-pro-console-2-tb-ea-sports-fc-26-bundle-ps5",
    },
    {
        "name": "Littlewoods",
        "url": "https://www.littlewoods.com/playstation-playstationreg5-pro-console-2tb/1601230869.prd",
    },
    {
        "name": "Scan",
        "url": "https://www.scan.co.uk/shop/gaming-and-sims/gaming-consoles/playstation-ps5-consoles",
    },
    {
        "name": "The Entertainer",
        "url": "https://www.thetoyshop.com/brands/sony-playstation/ps5?page=2",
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
    "Connection": "close",
}

class TitleParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_title = False
        self.title = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)


def telegram_send(message):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print("Telegram secrets bulunamadı; rapor yalnızca loga yazıldı.")
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "disable_web_page_preview": True,
    }

    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            print("Telegram raporu gönderildi:", response.status)
    except Exception as error:
        print("Telegram gönderim hatası:", error)


def check_page(product):
    name = product["name"]
    url = product["url"]

    request = urllib.request.Request(url, headers=HEADERS)

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            status_code = response.status
            final_url = response.geturl()
            page = response.read(3_000_000).decode(
                "utf-8", errors="ignore"
            )

    except urllib.error.HTTPError as error:
        code = error.code

        if code == 403:
            return {
                "name": name,
                "result": "BLOCKED_403",
                "detail": "Mağaza erişimi engelledi",
                "url": url,
            }

        if code == 404:
            return {
                "name": name,
                "result": "BROKEN_404",
                "detail": "Sayfa bulunamadı",
                "url": url,
            }

        if code == 429:
            return {
                "name": name,
                "result": "RATE_LIMIT",
                "detail": "İstek sınırına takıldı",
                "url": url,
            }

        return {
            "name": name,
            "result": f"HTTP_{code}",
            "detail": str(error),
            "url": url,
        }

    except Exception as error:
        return {
            "name": name,
            "result": "CONNECTION_ERROR",
            "detail": str(error)[:120],
            "url": url,
        }

    parser = TitleParser()
    parser.feed(page)
    title = html.unescape(" ".join(parser.title)).strip()

    text = html.unescape(page)
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", text,
                  flags=re.I | re.S)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text,
                  flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).lower()

    if "verify you are human" in text or "access denied" in text:
        result = "BOT_CHALLENGE"
        detail = "Güvenlik kontrolü gösterildi"

    elif "captcha" in text or "unusual traffic" in text:
        result = "BOT_CHALLENGE"
        detail = "CAPTCHA veya güvenlik engeli"

    elif "ps5 pro" not in text and "playstation 5 pro" not in text:
        result = "PRODUCT_NOT_FOUND"
        detail = "Sayfa açıldı ama PS5 Pro bulunamadı"

    else:
        prices = re.findall(r"£\s?[\d,]+(?:\.\d{2})?", text)
        price = prices[0] if prices else "Fiyat bulunamadı"

        out_words = [
            "out of stock",
            "sold out",
            "currently unavailable",
            "not available for purchase",
            "notify me when available",
            "notify me when in stock",
        ]

        in_words = [
            "add to basket",
            "add to trolley",
            "available now",
            "in stock",
        ]

        if any(word in text for word in out_words):
            result = "PAGE_OK_OUT_OF_STOCK"
            detail = f"Ürün bulundu; görünen fiyat: {price}"

        elif any(word in text for word in in_words):
            result = "PAGE_OK_POSSIBLE_IN_STOCK"
            detail = f"Ürün bulundu; stok işareti var; fiyat: {price}"

        else:
            result = "PAGE_OK_STATUS_UNKNOWN"
            detail = f"Ürün bulundu; stok net değil; fiyat: {price}"

    return {
        "name": name,
        "result": result,
        "detail": detail,
        "title": title[:100],
        "url": final_url,
    }


def main():
    print("=" * 55)
    print("PS5 PRO UK - 16 MAGAZA TOPLU TEST")
    print("=" * 55)

    # Workflow'un state.json adımı bozulmasın.
    if not os.path.exists("state.json"):
        with open("state.json", "w", encoding="utf-8") as file:
            json.dump({}, file)

    results = []

    for index, product in enumerate(PRODUCTS, start=1):
        print()
        print(f"[{index}/{len(PRODUCTS)}] {product['name']}")
        result = check_page(product)
        results.append(result)

        print("Sonuç:", result["result"])
        print("Detay:", result["detail"])
        if result.get("title"):
            print("Başlık:", result["title"])
        print("Adres:", result["url"])

        time.sleep(1)

    counts = {}
    for result in results:
        key = result["result"]
        counts[key] = counts.get(key, 0) + 1

    print()
    print("=" * 55)
    print("TOPLU TEST SONUCU")
    print("=" * 55)

    for key, count in sorted(counts.items()):
        print(f"{key}: {count}")

    report = [
        "🎮 PS5 PRO UK - TOPLU TEST",
        f"Kontrol edilen mağaza: {len(results)}",
        "",
    ]

    for result in results:
        report.append(
            f"{result['name']}: {result['result']}\n"
            f"{result['detail']}\n"
            f"{result['url']}"
        )

    report.append("")
    report.append("Bu bir erişim testidir; henüz stok bildirimi değildir.")

    telegram_send("\n\n".join(report))

    print()
    print("TÜM TESTLER TAMAMLANDI.")


if __name__ == "__main__":
    main()
