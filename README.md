# MCP Privacy Core

[![tests](https://github.com/can-pekdemir/mcp-privacy-core/actions/workflows/tests.yml/badge.svg)](https://github.com/can-pekdemir/mcp-privacy-core/actions/workflows/tests.yml)
![status: experimental](https://img.shields.io/badge/status-experimental-orange)
![licence: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)

> **Looking for the tools themselves, or a plain-language explanation?** Go to the
> [Agent Processing Ledger](https://github.com/can-pekdemir/agent-processing-ledger#in-plain-words) (a logbook of what your AI assistant processed) or the
> [Sensitivity Policy Enforcer](https://github.com/can-pekdemir/sensitivity-policy-enforcer#in-plain-words) (a guard that stops risky actions).
> Each has a short explainer in English, Nederlands and Türkçe.

The shared library behind two Claude Code plugins:

- [**Agent Processing Ledger**](https://github.com/can-pekdemir/agent-processing-ledger) records what an agent's tool calls processed.
- [**Sensitivity Policy Enforcer**](https://github.com/can-pekdemir/sensitivity-policy-enforcer) decides which data flows are allowed.

Both use the same detectors, labels and registry from this package, so the policy that blocks a flow and the ledger that records it speak the same language. The designs behind them are described in Pekventures Working Papers [No. 2026-01](https://pekventures.com/research/monotone-sensitivity-labels/) and [No. 2026-02](https://pekventures.com/research/evidence-over-declaration/) on the [Pekventures Research website](https://pekventures.com/research/).

> **Status: experimental (v0.1.0).** Pure Python standard library; Python 3.10+.

## Contents

| Module | What it does |
| --- | --- |
| `detect` | Personal-data detectors: e-mail, phone, IBAN (mod-97), payment card (Luhn), Dutch BSN (eleven-test), Turkish T.C. identity number (checksum), IPv4, Dutch postcode. National ID numbers count only with a context keyword nearby (configurable). Optional keyword lists for GDPR special categories. Optional Presidio NER for names and places. |
| `labels` | The label lattice `(level ∈ {none, low, medium, high}, private, untrusted)` with `join`. Maps SEP-1913-style server hints (`sensitiveHint`, `privateHint`, `sensitive`, `untrusted`) to labels. |
| `registry` | The connector registry: processor, region, DPA, minimum label and tool attributes (`open_world`, `sends_external`, `writes`) per MCP server, with regex patterns per tool. Several matching patterns are joined, never overridden. |
| `hookio` | Reading Claude Code hook input and writing output; a shape-preserving `map_strings`. |
| `canon` | Canonical JSON (RFC 8785-compatible for the value types the records use; floats are rejected). |
| `config` | JSON loading (YAML if PyYAML is installed); locating `<project>/.mcp-privacy/`. |

## Use

```bash
pip install git+https://github.com/can-pekdemir/mcp-privacy-core
```

```python
from mcp_privacy_core import classify, Label, Registry

c = classify({"content": [{"type": "text", "text": "Mail jan@example.nl, IBAN NL91ABNA0417164300"}]})
c.counts          # {'contact': 1, 'financial': 1}
c.label()         # Label(level=2, private=True, untrusted=False)
```

The two plugins carry a **vendored copy** of this package in `src/mcp_privacy_core/`, so that they run without installing anything. This repository is the source of truth; the copies note the version they were taken from in a `VENDORED` file.

## Detection quality

Detection is best effort. It misses things (names are not detected without Presidio) and it has false positives (for example `1999 AB` matches the Dutch postcode pattern). Do not rely on it as the only safeguard.

## Tests

```bash
PYTHONPATH=src python3 -m pytest -q
```

## Licence

[Apache License 2.0](LICENSE). Documentation: [CC BY 4.0](LICENSE-docs). Copyright 2026 Pekventures B.V.

## Use of AI tools

The code, tests and documentation were written with the help of an AI assistant (Claude, by Anthropic). The author reviewed them and is responsible for them.
