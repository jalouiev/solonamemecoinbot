import requests
from datetime import datetime, timezone

API = "https://api.dexscreener.com/token-profiles/latest/v1"

def scan():
    print("\nSOLANA MEMECOIN SCANNER")
    print(datetime.now(timezone.utc))

    try:
        response = requests.get(API, timeout=20)
        response.raise_for_status()
        tokens = response.json()

        count = 0

        for token in tokens:
            if token.get("chainId") != "solana":
                continue

            address = token.get("tokenAddress")

            if not address:
                continue

            url = f"https://api.dexscreener.com/token-pairs/v1/solana/{address}"
            result = requests.get(url, timeout=15)

            if result.status_code != 200:
                continue

            pairs = result.json()

            if not isinstance(pairs, list):
                continue

            for pair in pairs:
                liquidity = float(pair.get("liquidity", {}).get("usd") or 0)
                volume = float(pair.get("volume", {}).get("h1") or 0)

                if liquidity >= 10000 and volume >= 2000:
                    print(
                        pair.get("baseToken", {}).get("symbol"),
                        "Liquidity:", liquidity,
                        "Volume:", volume
                    )
                    count += 1

                    if count >= 10:
                        return

        print("Coins found:", count)

    except Exception as error:
        print("Scanner error:", error)

if __name__ == "__main__":
    scan()