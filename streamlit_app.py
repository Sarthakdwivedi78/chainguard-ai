"""Public, credential-free portfolio demo. Live providers remain in the REST API."""
import asyncio
import json

import streamlit as st
from pydantic import ValidationError

from chainguard.agents import Pipeline
from chainguard.evaluation import evaluate
from chainguard.memory import VectorMemory
from chainguard.models import AnalysisRequest
from chainguard.providers import Provider
from chainguard.rpc import NETWORKS, RPC

st.set_page_config(page_title="ChainGuard AI | Security Intelligence", page_icon="🛡️", layout="wide")

with st.sidebar:
    st.title("🛡️ ChainGuard AI")
    st.caption("MULTI-AGENT SECURITY INTELLIGENCE")
    st.divider()
    st.success("Offline demo · No wallet needed")
    st.write("Explore a reproducible defensive EVM analysis workflow across four network configurations.")
    st.link_button("View source on GitHub", "https://github.com/Sarthakdwivedi78/chainguard-ai")
    st.caption("Independent portfolio recreation. Not affiliated with Nethermind.")

st.caption("EVM SECURITY / RESEARCH WORKBENCH")
st.title("Evidence first. Clear remediation.")
st.write("Follow four analysis agents from a contract snapshot to an inspectable security review.")
st.info("This public demo uses synthetic blockchain data and offline advice. Every valid address receives "
        "the same fixture. It does not scan real contracts or call paid AI services.")

with st.form("analysis"):
    left, right = st.columns([1, 3])
    network = left.selectbox("Network", list(NETWORKS), format_func=str.title)
    address = right.text_input("Contract address", value="0x" + "1" * 40)
    submitted = st.form_submit_button("Run demo analysis", type="primary")

if submitted:
    try:
        request = AnalysisRequest(network=network, address=address.strip())
        with st.spinner("Collecting evidence, checking signals and preparing remediation…"):
            pipeline = Pipeline(RPC(None, "mock"), Provider(None, "mock"), VectorMemory())
            st.session_state.report = asyncio.run(pipeline.analyze(request)).model_dump()
    except ValidationError:
        st.session_state.pop("report", None)
        st.error("Enter a valid EVM address: 0x followed by exactly 40 hexadecimal characters.")

report = st.session_state.get("report")
if report:
    st.subheader("Analysis report")
    st.caption(f"{report['network'].title()} · {report['address']} · Synthetic block {report['block']}")
    a, b, c = st.columns(3)
    a.metric("Review priority", f"{report['risk_score']} / 100")
    b.metric("Review signals", len(report["findings"]))
    c.metric("Agents completed", len(report["agent_trace"]))
    st.caption("Priority is a heuristic, not exploit probability. Signals are not confirmed vulnerabilities.")
    signals, trace, memory, raw = st.tabs(["Findings & remediation", "Agent workflow", "Retrieved context", "JSON report"])
    with signals:
        for finding in report["findings"]:
            with st.container(border=True):
                st.markdown(f"**{finding['title']}** · {finding['severity'].upper()}")
                st.write(finding["evidence"])
                st.markdown(f"**Next step:** {finding['remediation']}")
        st.subheader("Offline advisory")
        st.text(report["advisory"])
    with trace:
        for index, agent in enumerate(report["agent_trace"], 1):
            st.markdown(f"**{index:02d} / {agent['agent'].title()}**")
            st.json(agent, expanded=True)
    with memory:
        st.caption("Local hashed token vectors with cosine similarity over curated guidance.")
        for document in report["retrieved_context"]:
            st.markdown(f"**{document['id']}** · Similarity {document['score']:.3f}")
            st.write(document["text"])
    with raw:
        st.json(report)
    st.download_button("Download report (.json)", json.dumps(report, indent=2),
                       file_name="chainguard-demo-report.json", mime="application/json")
    with st.expander("Scope and limitations"):
        for limitation in report["limitations"]:
            st.write("• " + limitation)
else:
    st.subheader("Four roles. One inspectable report.")
    columns = st.columns(4)
    for column, title, detail in zip(columns,
        ["01 · Collector", "02 · Analyst", "03 · Critic", "04 · Remediator"],
        ["Collect a read-only snapshot.", "Identify bytecode review signals.",
         "Check findings against evidence.", "Retrieve context and propose next steps."]):
        with column.container(border=True):
            st.markdown(f"**{title}**")
            st.write(detail)

st.divider()
with st.expander("Reproduce the synthetic evaluation"):
    st.write("Ten hand-authored regression cases across five categories. This does not measure real-world "
             "detection accuracy or Claude/GPT jailbreak resistance.")
    if st.button("Run synthetic evaluation"):
        result = asyncio.run(evaluate())
        st.success(f"{result['passed']} / {result['total']} synthetic cases passed")
        st.json(result)

st.caption("No transactions. No private keys. No claims of a complete security audit.")
