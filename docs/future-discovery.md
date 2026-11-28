# Future idea: decentralized experiment discovery

This document is exploratory, not part of v0.1 conformance and not a committed service roadmap.

If many independent projects adopt the format, third parties could build discovery tools. The source records and artifacts remain in the projects that own them. A search provider could index explicitly opted-in, licensed metadata without copying raw datasets, model weights or full logs.

Potential design:
- Discover manifests using a shared GitHub topic, opt-in URLs and links between records. Avoid relying on exhaustive GitHub code search.
- Fetch changed shards using content hashes, ETags, and batched update notifications. Reconcile withdrawals, removed records and supersession.
- Index experiments and findings first; resolve individual runs on demand. Use lexical search and structured filters before selective semantic indexing and reranking.
- Keep immutable record IDs and original versioned source references. Identify duplicates and mirrors without treating them as independent evidence.
- Expose results as an optional API, MCP server or web interface. Verify evidence and context on demand.
- Consider a lightweight future manifest extension for shard digests and record counts if real publishers need incremental harvesting.

Any index needs a policy for security, abuse, license compliance, privacy, spam, stale links and removal requests. Public indexing must be explicit. A source's withdrawal cannot guarantee deletion from all independent copies.

Local search already provides standalone value. The purpose of the current project is to make interoperable records useful and widely adoptable, not to own a universal scientific index.
