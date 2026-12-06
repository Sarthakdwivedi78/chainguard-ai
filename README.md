# ChainGuard AI
### Multi-Agent Blockchain Security Intelligence System

**[Open the live Streamlit demo](https://chainguard-ai-sarthak.streamlit.app/)**

An **independent portfolio recreation**, built from scratch for reproducible defensive EVM research. **Not official Nethermind code, not affiliated with Nethermind, and not evidence of employment or internship work.**

ChainGuard collects a read-only contract snapshot, identifies bytecode review signals, checks supporting evidence, retrieves curated vector memory and produces remediation advice. It runs entirely offline by default. No wallets, signing, transaction submission, exploitation or private keys are used.

## Quick start

### Streamlit dashboard

```sh
python -m pip install -e '.[dev]'
streamlit run streamlit_app.py
```

The public dashboard is a credential-free **synthetic demo** with findings, agent traces,
retrieved context, JSON downloads and an executable regression evaluation. It deliberately
uses mock chain data and mock advice even when live-mode environment variables are present.
Live RPC and paid provider configuration remain available through the REST API described below.

For Streamlit Community Cloud, select repository `Sarthakdwivedi78/chainguard-ai`, branch
`main`, main file `streamlit_app.py`, and Python 3.12. No cloud secrets are required.
The committed `uv.lock` pins dependencies; `requirements.txt` supplies a fallback install.

### CLI and REST API

Requires Python 3.11–3.13. From this repository:

```sh
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell instead:
# .venv\Scripts\Activate.ps1
python -m pip install -e '.[dev]'
chainguard --network ethereum
python -m chainguard.evaluation
pytest -q
uvicorn chainguard.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for an interactive API demo. Execute `POST /analyze`:

```json
{"network":"ethereum","address":"0x1111111111111111111111111111111111111111"}
```

For the exact resolved dependency versions, install [uv](https://docs.astral.sh/uv/) and run
`uv sync --locked --extra dev`, then prefix commands with `uv run`. `uv.lock` records all transitive dependencies.

Mock mode always returns the same **synthetic** bytecode, independent of address. Its two review signals produce a score of 40. This score is a review-priority heuristic, not a probability or safety rating. A report with zero signals does not mean a contract is secure.

## Architecture

```mermaid
flowchart LR
    API[Validated REST request] --> C[Collector agent]
    C --> R[Read-only RPC or synthetic fixture]
    R --> A[Bytecode analyst agent]
    A --> V[Evidence critic agent]
    V --> M[Curated vector retrieval]
    M --> P[Remediation agent: mock / GPT / Claude]
    P --> O[JSON risk and remediation report]
```

The four agents are explicit Python roles with inspectable inputs and outputs. Collection, analysis and critique are deterministic; the remediation agent optionally uses an LLM. This is not a claim that four autonomous LLMs debate or independently audit contracts.

* **Collector:** verifies chain ID and pins code/balance reads to the same block number.
* **Analyst:** decodes PUSH widths, flags DELEGATECALL and SELFDESTRUCT, handles empty code and deduplicates signals.
* **Critic:** rejects unsupported finding IDs or signals absent from the snapshot.
* **Remediator:** retrieves curated context and adds optional provider prose. It cannot alter deterministic findings or scores.

Vector memory uses reproducible SHA-256 hashed token vectors and cosine similarity over a small curated knowledge base. It is local lexical retrieval, not a trained semantic embedding service. Corpus IDs and similarity scores appear in reports. Memory is reconstructed from trusted documents per process; user input and model outputs are never indexed. It does not persist conversational history.

## Live configuration

Copy `.env.example` as a reference and **set variables in your shell**; `.env` is not automatically loaded. Never commit credentials. Mock chain mode and mock provider mode are independent, allowing live chain data without paid LLM calls.

| Network | Chain ID | Environment variable |
|---|---:|---|
| Ethereum | 1 | `ETHEREUM_RPC_URL` |
| Polygon | 137 | `POLYGON_RPC_URL` |
| Arbitrum One | 42161 | `ARBITRUM_RPC_URL` |
| Optimism | 10 | `OPTIMISM_RPC_URL` |

Set `CHAINGUARD_MODE=live` and an HTTPS RPC URL for each network you use. Only `eth_chainId`, `eth_blockNumber`, `eth_getCode` and `eth_getBalance` are allowed. URLs are operator configuration, never accepted from API requests. Block-number pinning does not protect against chain reorganizations.

To enable GPT, set `CHAINGUARD_PROVIDER=openai`, `OPENAI_API_KEY`, and `OPENAI_MODEL` to a model available to your account. For Claude, use `CHAINGUARD_PROVIDER=anthropic`, `ANTHROPIC_API_KEY`, and `ANTHROPIC_MODEL`. The Claude API version defaults to `2023-06-01` and can be configured with `ANTHROPIC_VERSION`. No model availability or historic model performance is assumed.

The OpenAI adapter uses the Responses API with storage disabled. Claude uses the Messages API. Live provider mode sends findings and curated context to the selected provider, incurs provider costs and requires network access. No provider tools are enabled. Advice is displayed as untrusted prose; it is not executed or promoted into verified findings.

## Reliability and API operation

Outbound calls share a four-request concurrency limit and use 20-second per-request timeouts. HTTP 429, 5xx and network failures receive at most three attempts with exponential backoff; HTTP retries include jitter. Nonretryable HTTP errors fail immediately. Redirects are disabled in the API client. Upstream errors return sanitized messages without URLs, headers or raw response bodies. RPC application errors fail closed. Provider retries may incur duplicate costs after uncertain network failures.

The API permits four simultaneous analyses and enforces a 90-second overall deadline, including queue time. Set `CHAINGUARD_API_TOKEN` to require `Authorization: Bearer <token>` on `/analyze`. Health and API documentation remain public. Default startup binds to localhost. Public hosting requires an authenticated gateway, request-size and rate limits, TLS and an operator budget; this repository does not provision hosting. Do not expose the unauthenticated default to the Internet.

## Evaluation and tests

```sh
ruff check .
pytest -q
python -m chainguard.evaluation
```

The evaluation contains ten benign, synthetic cases across five categories: opcode/data confusion, truncated PUSH instructions, duplicate signal inflation, unsupported findings and advisory instruction isolation. It measures deterministic regression pass rate only. Its injection-like text is delivered through a stub provider; it does **not** evaluate Claude/GPT resistance to jailbreaks. There are no live attacks or executable exploit payloads.

The full emitted cases and actual local results are in `examples/evaluation.json` and `VALIDATION.md`. There is no fabricated 70–92% improvement, baseline comparison, real-world detection-accuracy claim or held-out benchmark. Tests separately cover provider contracts, retry exhaustion, concurrency, all four network mappings, chain mismatch, read-only enforcement, retrieval and API authentication/validation. CI repeats tests on Python 3.11, 3.12 and 3.13 without secrets or external APIs.

## Limits and responsible interpretation

This small bytecode analyzer does not resolve control-flow reachability, distinguish all compiler metadata, fetch verified Solidity sources, inspect storage, simulate transactions, identify reentrancy or establish exploitability. A proxy's DELEGATECALL can be expected behavior. SELFDESTRUCT semantics depend on chain fork rules. An empty code response can be an EOA or an undeployed address. Findings are prompts for human review, not a completed security audit.

## References

* [Ethereum JSON-RPC](https://ethereum.org/developers/docs/apis/json-rpc/)
* [OpenAI Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)
* [Claude Messages API](https://platform.claude.com/docs/en/api/overview)
* [EIP-6780](https://eips.ethereum.org/EIPS/eip-6780)

MIT licensed. See `LICENSE`.
