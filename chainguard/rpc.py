import os
import re
from urllib.parse import urlparse

from .transport import UpstreamError

NETWORKS = {"ethereum": 1, "polygon": 137, "arbitrum": 42161, "optimism": 10}
ALLOWED = {"eth_chainId", "eth_blockNumber", "eth_getCode", "eth_getBalance"}


class RPC:
    def __init__(self, transport, mode="mock"):
        if mode not in {"mock", "live"}:
            raise ValueError("CHAINGUARD_MODE must be mock or live")
        self.transport, self.mode = transport, mode

    async def call(self, network, method, params):
        if network not in NETWORKS or method not in ALLOWED:
            raise ValueError("Only configured networks and read-only methods are allowed")
        url = os.getenv(f"{network.upper()}_RPC_URL", "")
        if urlparse(url).scheme != "https":
            raise UpstreamError("Configure an HTTPS RPC URL for this network")
        result = await self.transport.post(url, payload={
            "jsonrpc": "2.0", "id": 1, "method": method, "params": params,
        })
        if not isinstance(result, dict) or result.get("id") != 1 or "error" in result:
            raise UpstreamError("RPC returned an error or mismatched response")
        value = result.get("result")
        if not isinstance(value, str) or not re.fullmatch(r"0x[0-9a-fA-F]*", value):
            raise UpstreamError("RPC returned malformed hexadecimal data")
        return value

    async def snapshot(self, network, address):
        if network not in NETWORKS or not re.fullmatch(r"0x[0-9a-fA-F]{40}", address):
            raise ValueError("Invalid network or address")
        if self.mode == "mock":
            return {"chain_id": NETWORKS[network], "block": "0x1234", "balance": "0x0",
                    "code": "0x60006000f46000ff", "source": "synthetic fixture"}
        chain = await self.call(network, "eth_chainId", [])
        if chain != hex(NETWORKS[network]):
            raise UpstreamError("RPC chain ID does not match configured network")
        block = await self.call(network, "eth_blockNumber", [])
        if block == "0x":
            raise UpstreamError("Invalid block number")
        import asyncio
        code, balance = await asyncio.gather(
            self.call(network, "eth_getCode", [address, block]),
            self.call(network, "eth_getBalance", [address, block]),
        )
        if len(code) % 2 or balance == "0x":
            raise UpstreamError("Invalid contract snapshot")
        return {"chain_id": NETWORKS[network], "block": block, "balance": balance,
                "code": code, "source": "live RPC"}
