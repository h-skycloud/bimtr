# Arkitra

Open-source process manager and checker for building projects, from first sketch to permit set and
construction site. AI agents prepare the work, a second agent or person reviews it, and
**only an architect or engineer can approve it.** The main documentation is in [Turkish](README.md).

> **Status: 0.1, early development.** The process, IFC checking and site-record core works. The desktop
> panel, generating a model from a sketch and producing building-services design are planned, not built. Do not use it for a
> real permit application. Arkitra is not an official product of any authority.

## What works today

- **Stage gates.** Eight stages from sketch to permit set. Each needs its deliverables, a rule check for
  IFC models, an independent review and approval by the named professional roles.
- **Separation of duties.** Agents connect over [MCP](https://modelcontextprotocol.io). The server has no
  approval tool, and whoever prepared a stage cannot review it.
- **Approvals tied to content.** An approval covers the SHA-256 fingerprint of the files and of every
  upstream stage. If any of them changes, the approval lapses.
- **Sourced rules.** IFC models are checked against Türkiye's 2026 regulation on digital building projects
  (Official Gazette no. 33331). Every finding cites its table and page.
- **Office and site link.** Site questions and non-conformities attach to an IFC element. One that needs a
  design change cannot be closed until the revised stage is approved.
- **Tamper-evident log.** All events are hash-chained.

## Limits

The rule pack covers 19 IFC classes. An AI read the rows from page images, and no professional has signed
them off yet. Zero errors does not mean a model complies. Approval records are not electronic signatures,
and they do not protect against someone with full control of the computer.

## Try it

```sh
git clone https://github.com/hgbulut/arkitra
cd arkitra
pip install -e .
python ornekler/uctan_uca.py
```

Requires Python 3.11 or later. Licensed under [Apache-2.0](LICENSE).
