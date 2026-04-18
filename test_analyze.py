import asyncio
import sys

# Ensure UTF-8 output regardless of terminal locale
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from server import analyze_paper


async def main() -> None:
    print("=== Test 1: high relevance ===")
    print(await analyze_paper("1706.03762", "sequence modelling and natural language processing"))

    print()
    print("=== Test 2: low relevance ===")
    print(await analyze_paper("1706.03762", "protein structure prediction in biology"))

    print()
    print("=== Test 3: paper not found ===")
    print(await analyze_paper("9999.99999", "anything"))


asyncio.run(main())
