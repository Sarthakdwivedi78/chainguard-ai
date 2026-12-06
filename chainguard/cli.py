import argparse
import asyncio
import json

import httpx

from .agents import Pipeline
from .memory import VectorMemory
from .models import AnalysisRequest
from .providers import Provider
from .rpc import RPC
from .transport import Transport


async def demo(network):
    async with httpx.AsyncClient() as client:
        transport = Transport(client)
        pipeline = Pipeline(RPC(transport), Provider(transport), VectorMemory())
        report = await pipeline.analyze(AnalysisRequest(network=network, address="0x" + "1" * 40))
        print(json.dumps(report.model_dump(), indent=2))


def main():
    parser = argparse.ArgumentParser(description="ChainGuard AI reproducible offline demo")
    parser.add_argument("--network", choices=["ethereum", "polygon", "arbitrum", "optimism"], default="ethereum")
    args = parser.parse_args()
    asyncio.run(demo(args.network))
