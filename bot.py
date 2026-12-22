
import requests
from datetime import datetime, timezone

DEX = "https://api.dexscreener.com"
RPC = "https://api.mainnet-beta.solana.com"

MIN_LIQUIDITY = 20000
MIN_VOLUME = 5000
MIN_SCORE = 55

session = requests.Session()

def get(url):
    try:
        r = session.get(url, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None

def check_authorities(address):
    try:
        r = requests.post(
            RPC,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getAccountInfo",
                "params": [
                    address,
                    {"encoding": "jsonParsed"}
                ]
            },
            timeout=20
        )
        data = r.json()["result"]["value"]
        if not data:
            return None

        info = data["data"]["parsed"]["info"]

        return (
            info.get("mintAuthority") is None
            and info.get("freezeAuthority") is None
        )
    except Exception:
        return None

def score_coin(pair):
    score = 0
    reasons = []

    liquidity = float(
        pair.get("liquidity", {}).get("usd") or 0
    )
    volume = float(pair.get("volume", {}).get("h1") or 0)

    txns = pair.get("txns", {}).get("h1", {})
    buys = int(txns.get("buys") or 0)
    sells = int(txns.get("sells") or 0)

    change = float(
        pair.get("priceChange", {}).get("h1") or 0
    )

    created = pair.get("pairCreatedAt")
    age = None

    if created:
        age = (
            datetime.now(timezone.utc).timestamp() * 1000
            - created
        ) / 60000

    # Liquidity: 20 points
    if liquidity >= 50000:
        score += 20
        reasons.append("Strong liquidity")
    elif liquidity >= 30000:
        score += 15
        reasons.append("Good liquidity")
    elif liquidity >= MIN_LIQUIDITY:
        score += 10
        reasons.append("Minimum liquidity passed")
    else:
        return None

    # Volume: 20 points
    if volume >= 50000:
        score += 20
        reasons.append("High trading volume")
    elif volume >= 20000:
        score += 15
        reasons.append("Good trading volume")
    elif volume >= MIN_VOLUME:
        score += 10
        reasons.append("Minimum volume passed")
    else:
        return None

    # Buying activity: 15 points
    if buys + sells < 20:
        return None

    ratio = buys / max(sells, 1)

    if ratio >= 2:
        score += 15
        reasons.append("Strong buying activity")
    elif ratio >= 1.3:
        score += 10
        reasons.append("Positive buying activity")
    elif ratio > 1:
        score += 5
    else:
        reasons.append("Selling pressure")

    # Momentum: 15 points
    if 2 <= change <= 15:
        score += 15
        reasons.append("Healthy positive momentum")
    elif 0 < change < 2:
        score += 8
        reasons.append("Mild positive momentum")
    elif 15 < change <= 25:
        score += 5
        reasons.append("Fast momentum: caution")
    else:
        reasons.append("Weak or excessive momentum")

    # Pair age: 10 points
    if age is not None:
        if 30 <= age <= 1440:
            score += 10
            reasons.append("Established trading history")
        elif 5 <= age < 30:
            score += 5
            reasons.append("Very new pool")
        elif 1440 < age <= 4320:
            score += 7
            reasons.append("Older active pool")
        else:
            return None
    else:
        reasons.append("Pair age unavailable")

    # Mint and freeze authority: 10 points
    address = pair.get("baseToken", {}).get("address")
    authorities = check_authorities(address)

    if authorities is True:
        score += 10
        reasons.append("Mint and freeze authorities revoked")
    elif authorities is False:
        reasons.append("Active token authority: caution")
    else:
        reasons.append("Authority status unavailable")

    return {
        "score": score,
        "symbol": pair.get("baseToken", {}).get("symbol", "Unknown"),
        "address": address,
        "price": pair.get("priceUsd"),
        "liquidity": liquidity,
        "volume": volume,
        "buys": buys,
        "sells": sells,
        "change": change,
        "reasons": reasons,
        "url": pair.get("url")
    }

def scan():
    print("\nSOLANA MEMECOIN RANKER")
    print(datetime.now(timezone.utc))
    print("=" * 45)

    profiles = get(f"{DEX}/token-profiles/latest/v1")

    if not isinstance(profiles, list):
        print("Market data unavailable.")
        return

    addresses = list(dict.fromkeys(
        p["tokenAddress"]
        for p in profiles
        if p.get("chainId") == "solana"
        and p.get("tokenAddress")
    ))[:30]

    if not addresses:
        print("No Solana tokens found.")
        return

    url = f"{DEX}/tokens/v1/solana/{','.join(addresses)}"
    pairs = get(url)

    if not isinstance(pairs, list):
        print("Could not retrieve trading pairs.")
        return

    results = []

    for address in addresses:
        matching = [
            p for p in pairs
            if p.get("baseToken", {}).get("address") == address
        ]

        if not matching:
            continue

        best_pair = max(
            matching,
            key=lambda p: float(
                p.get("liquidity", {}).get("usd") or 0
            )
        )

        result = score_coin(best_pair)

        if result and result["score"] >= MIN_SCORE:
            results.append(result)

    results.sort(
        key=lambda x: x["score"],
        reverse=True
    )

    print(f"\nCandidates passing filters: {len(results)}")

    if not results:
        print("No qualifying coins. No trade.")
        return

    for i, coin in enumerate(results[:10], 1):
        print("\n" + "=" * 35)
        print(f"RANK #{i}: {coin['symbol']}")
        print(f"SCORE: {coin['score']}/90")
        print(f"Price: ${coin['price']}")
        print(f"Liquidity: ${coin['liquidity']:,.2f}")
        print(f"1h Volume: ${coin['volume']:,.2f}")
        print(f"1h Change: {coin['change']}%")
        print(f"Buys: {coin['buys']} | Sells: {coin['sells']}")
        print("Reasons:")
        for reason in coin["reasons"]:
            print("-", reason)
        print("Chart:", coin["url"])

    print("\nSCAN COMPLETE - NO REAL TRADES PLACED.")

if __name__ == "__main__":
    scan()
