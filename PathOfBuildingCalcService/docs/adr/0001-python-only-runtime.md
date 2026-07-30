# ADR 0001: Python-Only Runtime

Status: accepted

## Context

The original Path of Building calculator is a Lua desktop application. This project exposes a calculation service and must operate as one backend with predictable deployment, resource limits, and JSON contracts.

## Decision

Production calculation runs entirely in Python.

- Do not embed Lua, invoke LuaJIT, launch Path of Building, or delegate to a second calculator process.
- Convert supported upstream data into deterministic packaged JSON during development.
- Parse upstream Lua only as restricted data when generating artifacts or reading fixture output tables.
- Implement formulas and exceptional handlers as typed Python modules.
- Keep unsupported mechanics explicit until their semantics are ported and tested.

## Consequences

- Runtime deployment has one process and one language toolchain.
- Upstream executable behavior cannot be reused directly; conversion requires typed rules and Python implementations.
- The sibling upstream checkout is a development dependency, not a production dependency.
- Full parity is incremental, so the response remains explicitly partial and warning-bearing during conversion.