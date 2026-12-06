from .models import Finding, Report


def opcodes(code):
    """Skip PUSH immediate bytes so embedded data does not become an opcode signal."""
    raw = bytes.fromhex(code.removeprefix("0x"))
    cursor = 0
    while cursor < len(raw):
        opcode = raw[cursor]
        yield cursor, opcode
        cursor += 1 + (opcode - 0x5f if 0x60 <= opcode <= 0x7f else 0)


class CollectorAgent:
    async def run(self, rpc, request):
        return await rpc.snapshot(request.network, request.address)


class AnalystAgent:
    def run(self, snapshot):
        findings = []
        if snapshot["code"] == "0x":
            findings.append(Finding(id="empty-code", title="No runtime code observed", severity="info",
                evidence="eth_getCode returned 0x at the pinned block", confidence="observed",
                remediation="Verify network, address and deployment block before reviewing a contract."))
        rules = {
            0xf4: ("delegatecall", "DELEGATECALL review signal", "medium",
                   "Review proxy implementation, storage layout and upgrade authorization."),
            0xff: ("selfdestruct", "SELFDESTRUCT review signal", "low",
                   "Review lifecycle assumptions against this chain's fork rules, including EIP-6780."),
        }
        seen = set()
        for offset, opcode in opcodes(snapshot["code"]):
            if opcode in rules and opcode not in seen:
                seen.add(opcode)
                identifier, title, severity, remediation = rules[opcode]
                findings.append(Finding(id=identifier, title=title, severity=severity,
                    evidence=f"Opcode 0x{opcode:02x} at byte offset {offset}; reachability unproven",
                    remediation=remediation))
        return findings


class CriticAgent:
    def run(self, findings, snapshot):
        # An independent evidence gate: unsupported IDs or opcode evidence are rejected.
        present = {opcode for _, opcode in opcodes(snapshot["code"])}
        requirements = {"delegatecall": 0xf4, "selfdestruct": 0xff}
        return [f for f in findings if
                (f.id in requirements and requirements[f.id] in present) or
                (f.id == "empty-code" and snapshot["code"] == "0x")]


class RemediationAgent:
    async def run(self, provider, findings, context):
        return await provider.review({"findings": [f.model_dump() for f in findings],
                                      "curated_context": context})


class Pipeline:
    def __init__(self, rpc, provider, memory):
        self.rpc, self.provider, self.memory = rpc, provider, memory

    async def analyze(self, request):
        snapshot = await CollectorAgent().run(self.rpc, request)
        candidates = AnalystAgent().run(snapshot)
        findings = CriticAgent().run(candidates, snapshot)
        context = self.memory.retrieve(" ".join(f.title for f in findings) or "source review scope")
        advisory = await RemediationAgent().run(self.provider, findings, context)
        score = min(100, sum({"info": 0, "low": 10, "medium": 30, "high": 60}[f.severity]
                             for f in findings))
        return Report(network=request.network, address=request.address, mode=self.rpc.mode,
            provider=self.provider.name, block=snapshot["block"], findings=findings,
            risk_score=score, retrieved_context=context, advisory=advisory,
            agent_trace=[{"agent": "collector", "source": snapshot["source"], "block": snapshot["block"]},
                         {"agent": "analyst", "candidates": len(candidates)},
                         {"agent": "critic", "accepted": len(findings)},
                         {"agent": "remediator", "provider": self.provider.name}],
            limitations=["Independent recreation; not affiliated with Nethermind.",
                         "Opcode presence is not proof of a vulnerability; reachability and metadata are not resolved.",
                         "Score is a review-priority heuristic, not probability of exploitation or a safety rating.",
                         "No verified source, storage, transaction simulation or complete contract audit.",
                         "LLM advice is untrusted prose and cannot modify findings, scores, memory or execute tools."])
