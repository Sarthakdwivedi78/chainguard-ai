"""Dependency-free hashed bag-of-words vectors with cosine retrieval.

This is lexical vector retrieval, not a neural embedding model. Only curated
knowledge is indexed; untrusted model outputs never enter shared memory.
"""
import hashlib
import math
import re

KNOWLEDGE = [
    {"id": "delegatecall", "text": "DELEGATECALL proxy upgrade implementation storage authorization review. Verify implementation allowlists and upgrade access controls."},
    {"id": "selfdestruct", "text": "SELFDESTRUCT behavior depends on chain fork rules including EIP-6780. Review lifecycle assumptions; opcode presence does not prove exploitability."},
    {"id": "empty-code", "text": "Empty bytecode can indicate an externally owned account or undeployed address. Verify network and deployment block."},
    {"id": "scope", "text": "Bytecode signals require verified source code, access-control review and human validation. A low score does not establish safety."},
]


def vector(text, dimensions=256):
    result = [0.0] * dimensions
    for token in re.findall(r"[a-z0-9]+", text.lower()):
        index = int.from_bytes(hashlib.sha256(token.encode()).digest()[:4], "big") % dimensions
        result[index] += 1
    norm = math.sqrt(sum(x*x for x in result)) or 1
    return [x / norm for x in result]


class VectorMemory:
    def __init__(self, documents=None):
        self.documents = KNOWLEDGE if documents is None else documents
        self.vectors = [vector(d["text"]) for d in self.documents]

    def retrieve(self, query, k=3):
        q = vector(query)
        ranked = sorted(zip(self.documents, self.vectors),
                        key=lambda pair: -sum(a*b for a, b in zip(q, pair[1])))
        return [{**doc, "score": round(sum(a*b for a, b in zip(q, v)), 4)}
                for doc, v in ranked[:k]]
