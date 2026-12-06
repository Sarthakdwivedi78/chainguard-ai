import asyncio
import hmac
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Header, HTTPException

from .agents import Pipeline
from .memory import VectorMemory
from .models import AnalysisRequest, Report
from .providers import Provider
from .rpc import RPC
from .transport import Transport, UpstreamError


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(follow_redirects=False) as client:
        transport = Transport(client)
        app.state.pipeline = Pipeline(RPC(transport, os.getenv("CHAINGUARD_MODE", "mock")),
            Provider(transport, os.getenv("CHAINGUARD_PROVIDER", "mock")), VectorMemory())
        app.state.jobs = asyncio.Semaphore(4)
        yield


app = FastAPI(title="ChainGuard AI", version="0.1.0", lifespan=lifespan,
              description="Independent defensive EVM research. Default: synthetic offline demo.")


@app.get("/health")
async def health():
    return {"status": "ok", "mode": app.state.pipeline.rpc.mode,
            "provider": app.state.pipeline.provider.name}


@app.post("/analyze", response_model=Report)
async def analyze(request: AnalysisRequest, authorization: str | None = Header(default=None)):
    token = os.getenv("CHAINGUARD_API_TOKEN")
    if token and not hmac.compare_digest(authorization or "", f"Bearer {token}"):
        raise HTTPException(401, "Invalid bearer token")
    try:
        async with asyncio.timeout(90):
            async with app.state.jobs:
                return await app.state.pipeline.analyze(request)
    except UpstreamError as exc:
        raise HTTPException(502, str(exc)) from None
    except TimeoutError:
        raise HTTPException(504, "Analysis deadline exceeded") from None
