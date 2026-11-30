import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

print("Before asyncio.run with SelectorEventLoop", flush=True)
async def simple():
    print("Inside simple", flush=True)
    return 123

res = asyncio.run(simple())
print(f"After asyncio.run: {res}", flush=True)
