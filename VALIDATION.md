# Validation record

Measured locally on 6 December 2026 with CPython 3.12.16 on Windows.

* `pytest -q`: 37 tests passed, including Streamlit report generation, invalid address handling, synthetic evaluation and enforced mock mode.
* `ruff check .`: passed.
* `python -m chainguard.evaluation`: 10 / 10 synthetic cases passed across five categories.
* `chainguard --network ethereum`: emitted the checked-in `examples/mock-report.json`.
* Provider HTTP contracts and all four network mappings were tested with mocked HTTP responses.
* Streamlit Community Cloud deployment verified at https://chainguard-ai-sarthak.streamlit.app/ : the public page generated a report with two synthetic signals, priority 40 / 100 and four completed agents.

The synthetic 100% pass rate describes a tiny hand-authored regression suite, not detection accuracy, real-world security performance, or Claude/GPT jailbreak resistance. No 70–92% comparison is claimed.

Live paid provider calls and real blockchain RPC endpoints were not exercised: no project API credentials or RPC endpoints were supplied. CI runs the offline checks on Python 3.11–3.13; its authoritative status is visible in the repository's Actions tab.

One third-party deprecation warning is emitted by Starlette's TestClient when used with the locked AnyIO version. It does not affect test outcomes.
