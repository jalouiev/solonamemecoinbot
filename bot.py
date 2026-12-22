import requests
from datetime import datetime, timezone

session = requests.Session()
session.headers.update({"User-Agent": "Solana-Meme-Scanner/1.0"})

RPC_URL = "https://api.mainnet-beta.solana.com"

MIN_LIQUIDITY = 30000
MIN_VOLUME = 10000
MIN_SCORE = 65
MAX_HOURLY_DROP = -8
MAX_HOURLY_GAIN = 100


def get_json(url):
    try:
        response = session.get(url, timeout=20)
        response.raise_for_status()
        return response.json()
    except Exception:
        return None


def get_authorities(address):
    try:
        response = session.post(
            RPC_URL,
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
        response.raise_for_status()
        data = response.json()
        info = data["result"]["value"]["data"]["parsed"]["info"]

        return (
            info.get("mintAuthority") is None,
            info.get("freezeAuthority") is None
        )
    except Exception:
        return None, None


def get_candidates():
    data = get_json(
        "https://api.dexscreener.com/token-profiles/latest/v1"
    )

    if not data:
        return []

    addresses = list(dict.fromkeys(
        item.get("tokenAddress")
        for item in data
        if item.get("chainId") == "solana"
        and item.get("tokenAddress")
    ))[:30]

    if not addresses:
        return []

    url = (
        "https://api.dexscreener.com/tokens/v1/solana/"
        + ",".join(addresses)
    )

    pairs = get_json(url)

    if not isinstance(pairs, list):
        return []

    best_pairs = {}

    for pair in pairs:
        token = pair.get("baseToken", {})
        address = token.get("address")

        if not address:
            continue

        liquidity = pair.get("liquidity", {}).get("usd", 0) or 0

        if address not in best_pairs:
            best_pairs[address] = pair
        else:
            old_liquidity = (
                best_pairs[address].get("liquidity", {}).get("usd", 0)
                or 0
            )

            if liquidity > old_liquidity:
                best_pairs[address] = pair

    return list(best_pairs.values())


def score_coin(pair):
    token = pair.get("baseToken", {})
    address = token.get("address")
    name = token.get("name", "Unknown")

    liquidity = pair.get("liquidity", {}).get("usd", 0) or 0
    volume = pair.get("volume", {}).get("h1", 0) or 0
    change = pair.get("priceChange", {}).get("h1", 0) or 0

    txns = pair.get("txns", {}).get("h1", {})
    buys = txns.get("buys", 0) or 0
    sells = txns.get("sells", 0) or 0

    created = pair.get("pairCreatedAt")
    age_hours = 0

    if created:
        age_hours = (
            datetime.now(timezone.utc).timestamp()
            - created / 1000
        ) / 3600

    if liquidity < MIN_LIQUIDITY:
        return None

    if volume < MIN_VOLUME:
        return None

    if change < MAX_HOURLY_DROP:
        return None

    if change > MAX_HOURLY_GAIN:
        return None

    if buys + sells == 0:
        return None

    buy_ratio = buys / max(sells, 1)

    if buy_ratio < 1.05:
        return None

    score = 0
    reasons = []

    # Liquidity: 20 points
    if liquidity >= 100000:
        score += 20
    elif liquidity >= 50000:
        score += 15
    else:
        score += 10

    reasons.append("Liquidity passed")

    # Volume: 20 points
    if volume >= 100000:
        score += 20
    elif volume >= 30000:
        score += 15
    else:
        score += 10

    reasons.append("Trading volume passed")

    # Buying activity: 15 points
    if buy_ratio >= 1.5:
        score += 15
    elif buy_ratio >= 1.2:
        score += 12
    else:
        score += 8

    reasons.append("More buys than sells")

    # Momentum: 15 points
    if 0 <= change <= 35:
        score += 15
    elif -8 <= change < 0:
        score += 8
    else:
        score += 5

    reasons.append("Hourly price movement passed")

    # Trading history: 10 points
    if age_hours >= 24:
        score += 10
    elif age_hours >= 6:
        score += 7
    elif age_hours >= 1:
        score += 4

    reasons.append("Trading history checked")

    # Mint and freeze authority: 10 points
    mint_revoked, freeze_revoked = get_authorities(address)

    if mint_revoked is True and freeze_revoked is True:
        score += 10
        reasons.append("Mint and freeze authorities revoked")
    elif mint_revoked is True or freeze_revoked is True:
        score += 5
        reasons.append("One authority revoked")
    else:
        reasons.append("Authority check failed or not fully passed")

    return {
        "name": name,
        "address": address,
        "score": score,
        "price": pair.get("priceUsd", "Unknown"),
        "liquidity": liquidity,
        "volume": volume,
        "change": change,
        "buys": buys,
        "sells": sells,
        "age": age_hours,
        "reasons": reasons,
        "chart": pair.get("url", "")
    }


def main():
    print("\nSOLANA MEMECOIN RANKER")
    print(datetime.now(timezone.utc))
    print("=" * 45)

    pairs = get_candidates()
    results = []

    for pair in pairs:
        result = score_coin(pair)

        if result and result["score"] >= MIN_SCORE:
            results.append(result)

    results.sort(
        key=lambda coin: coin["score"],
        reverse=True
    )

    print(f"\nCandidates passing filters: {len(results)}")

    if not results:
        print("\nNo coins passed the safety filters.")
        print("Better to wait than force a trade.")
        return

    for number, coin in enumerate(results[:5], 1):
        print("\n" + "=" * 40)
        print(f"RANK #{number}: {coin['name']}")
        print(f"SCORE: {coin['score']}/100")
        print(f"Price: ${coin['price']}")
        print(f"Liquidity: ${coin['liquidity']:,.2f}")
        print(f"1h Volume: ${coin['volume']:,.2f}")
        print(f"1h Change: {coin['change']}%")
        print(f"Buys: {coin['buys']} | Sells: {coin['sells']}")
        print(f"Age: {coin['age']:.1f} hours")

        print("Reasons:")
        for reason in coin["reasons"]:
            print(f"- {reason}")

        print(f"Chart: {coin['chart']}")

    print("\nSCAN COMPLETE - NO REAL TRADES PLACED.")


if __name__ == "__main__":
    main()