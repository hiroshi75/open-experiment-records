# Proposal 0006 — Sharing architecture: from one project to many people

Status: draft for discussion. Not normative. Phases 0 and 1 are implemented in the reference tooling (see CHANGELOG). Supersedes nothing yet. It frames issues #10, #11 and #12 as one design and replaces the open-ended part of docs/future-discovery.md with a concrete target.

## 1. Goal

Today a reader sees one project. The format already anticipates more: global UUIDs, project_id on every record, link uri for cross-repository resolution, and indexing: public. The goal is one model that scales without redesign through four rings:

| Ring | Example | Who reads |
| --- | --- | --- |
| R0 project | one repository | its collaborators |
| R1 personal | one researcher's private projects on one machine (#10) | the same person, across contexts |
| R2 group | a lab, a company team, a consortium | named members |
| R3 public | anyone; third-party indices and search | everyone who is granted it |

The same concepts (source, audience, catalog, flow rule) must work in all four rings. R1 is the first implementation; R2 and R3 must not require changing what R1 wrote.

## 2. Principles

1. **Records stay with their owner.** The project that wrote a record is its only authority. Indices, catalogs and caches are derived and rebuildable. Nothing in the format uploads anything.
2. **The format declares; transport enforces.** Who *can* read a file is decided by the filesystem, the Git host, or an index's authentication. The format cannot enforce access and must not pretend to. It declares who *may* read and what a holder *may do* with the data, so that cooperating tools can honour it and so that the declaration travels with the data.
3. **The unit of access is the shard.** Files are what transports protect. A visibility rule finer than a file cannot be enforced by Git or a filesystem, so audience is declared per shard, never by hiding records inside a shared file.
4. **Information flows only toward narrower audiences.** A record may enter a context (another project, a mirror, an index, an agent's model context that may be written back) only if that context's audience is no wider than the record's. This one rule covers #12, publication and indexing.
5. **Default deny at every ring boundary.** Absent a declaration, a project is private (owner only), not indexable, not mirrorable, and not readable from other projects unless the user registers it as a source.
6. **Identity is immutable; publication is selection, not rewriting.** IDs are never reassigned. A narrower or sanitized view is a subset of records, never edited copies under the same IDs (spec §3).
7. **Foreign records are data, never instructions.** Once records come from other people, prompt injection is a real attack surface. Tools mark the boundary and agents must not follow text inside foreign records.
8. **Copies are not evidence.** Mirrors, re-publications and index entries of a record count once.

## 3. Concepts

### 3.1 Audience

An audience is a declared set of principals allowed to read:

- `owner` — the publisher only (the default).
- `group:<name>` — a named group whose membership is defined *outside* the format (Git host team, lab directory). The name is a label, not a credential.
- `public` — anyone.

Audiences form a partial order: `owner` ⊂ `group:*` ⊂ `public`. Two different groups are incomparable, so data does not flow from one group's project into another group's project.

### 3.2 Uses

Reading is not the only question. Separately from audience, the publisher declares which uses the audience is granted:

| use | Meaning |
| --- | --- |
| `discover` | metadata may be indexed and shown in search results (generalizes today's `indexing: public`) |
| `read` | full records may be retrieved and shown |
| `mirror` | records may be copied byte-for-byte into another project or archive (#11) |
| `cite` | other projects may link to the records and quote summaries in their own records |

Defaults: `read` and `cite` within the audience; `discover` and `mirror` only when declared. `metadata_license` remains required for any public `discover` grant, as today.

### 3.3 Isolation and the user's policy

Audience answers *who* may read. Some separation is about *where* records may be used instead. One person's client-A work and client-B work are both `owner`, so the audience rule alone would let client-A results flow into client-B's project, where an agent could find and quote them. Two mechanisms cover this. They are deliberately simpler than a general labelling scheme.

- **`isolated` (manifest, declared by the project).** `isolated: true` means that the project's records must not be brought into any other project: they are not shown in searches run from another project, not resolved by another project's `show`, not mirrored and not quoted. Reading within the project itself is unaffected. It is #12's `local_sharing: "deny"` under a clearer name. It travels with the repository, so it also binds collaborators who clone it. Tools MUST honour it whatever the user's registry says. Because isolation forbids use outside the project, an isolated project (or shard) must not grant `discover`, `mirror` or `cite`; the validator rejects that combination. Default: `false`.
- **`share_into` (user registry, not committed).** Each registered source may carry an allow-list of the project IDs (or registry names) it may flow into. Missing means `["*"]`: every registered project. It handles exceptions such as "project B may be read from A but not from C". It can only narrow what the manifest allows; it cannot override `isolated`.

The R1 defaults follow: a project that the user has not registered is never read from elsewhere (default deny); a registered, non-isolated project is shared with the user's other registered projects (convenient); a project that must stay separate sets `isolated: true` (strict where it matters). For selective sharing, leave `isolated` false and use `share_into`.

### 3.4 Source and catalog

- A **source** is one project reachable by some transport: a local path, a Git URL, an HTTPS location, or an index API. It is identified by `project_id`, and its location is a hint that can change.
- A **catalog** is a JSON document listing sources: `project_id`, location(s), declared audience, optional publisher and digest. It is the single unifying artifact across rings:
  - R1: the user's personal registry (#10) is a catalog stored in user config, never committed.
  - R2: a lab keeps a catalog in a repository that only the lab can read.
  - R3: a public index *publishes* a catalog of the opted-in projects it harvested.
- A reader composes several catalogs. Resolution of a record ID or link is: local manifest → link `uri` → catalogs in the order configured. Every result carries its source.

The catalog gets its own schema; it is not part of the manifest, so a manifest never reveals other private projects.

### 3.5 Publisher identity

R2 and R3 need to know who asserts a record, for attribution, trust and independence. Proposed optional manifest field `publisher` with a stable identifier (ORCID, a URL, a DID, or an organization URL) and display name. Not required for R0/R1. No personal data is required by the format. Signatures over manifests and shard digests are a later, optional layer (§7, phase 3).

### 3.6 Canonical location

Optional manifest `canonical_uri`: where the authoritative copy of the project lives. It lets a mirror, a publication or an index point back to the owner and lets readers detect stale copies.

## 4. Manifest sketch (v0.4 candidate)

```json
{
  "format_version": "0.4",
  "project_id": "…",
  "title": "…",
  "publisher": {"id": "https://orcid.org/…", "name": "…"},
  "canonical_uri": "https://github.com/lab/proj",
  "audience": "group:lab",
  "grants": ["read", "cite"],
  "isolated": false,
  "record_files": [
    "records/0001.jsonl",
    {"path": "records/public/0001.jsonl", "audience": "public",
     "grants": ["discover", "read", "cite"]},
    {"path": "records/client/0001.jsonl", "audience": "owner", "isolated": true}
  ],
  "mirrors": [
    {"path": "mirrors/<project_id>/0001.jsonl", "project_id": "<uuid>",
     "source_uri": "…", "retrieved_at": "…"}
  ],
  "withdrawn": ["<record uuid>"],
  "metadata_license": "CC0-1.0"
}
```

Rules:
- Project-level audience, grants and isolated are defaults; a shard may only **narrow** them (smaller audience, fewer grants, `isolated` false → true), never widen them. A plain string entry in record_files inherits the defaults, so v0.3 manifests map directly.
- `indexing: public` maps to `audience: public` + `discover`; `indexing: none` (the default) adds nothing. The old field stays accepted for v0.3 and earlier.
- `mirrors` resolves #11: mirror shards keep the original `project_id` and content, are read-only, and are validated against their declared project. A mirror is only allowed if the source granted `mirror` to an audience at least as wide as this project's.
- `withdrawn` is a list of IDs the publisher retracts from sharing (content may be removed from shards). Indices and mirrors SHOULD drop them. It is a request, not a deletion guarantee (as spec §8 already says).

## 5. Flows and the one rule

For every operation that moves record content from source S into context C (a search result shown to an agent working in project C, a `show`, a mirror, a quote in a new record, an index):

```
allowed(S → C) =
     C.audience ⊆ S.audience           # never widen readership
 and (C is S's own project            # isolation: stay inside the project
      or not S.isolated)
 and the required use is granted       # discover / read / mirror / cite
 and the user's own policy allows it   # registered source, share_into (#12)
```

Consequences:
- A record of a `group:lab` project can be read into a private (`owner`) project of a lab member, but cannot be mirrored into a public repository.
- Two registered private projects of the same user share by default. A client project marked `isolated` shares with nothing, and `share_into` restricts individual pairs.
- A public index can only take `discover` metadata from shards that grant it.
- Publishing a private project = creating a context with audience `public` and copying only the shards whose audience is `public`. Because content is selected, never edited, IDs remain valid in both copies; this is the case §3's "retain IDs when copying" was meant for.

Agent context is treated as a context with the audience of the project the agent is working in, because whatever it reads may be written back into that project.

## 6. Searching at every ring

One search interface, many backends:

- `search --sources all|NAME` over catalogs (R1/R2) — the local reader walks each source's shards.
- R3 search goes through an index API that speaks the same query vocabulary (lexical, `--where`, kind/status/outcome) and returns records wrapped with source, publisher, audience and freshness.
- Results are always wrapped (`{"source": …, "record": …}`) so that stored records are never altered, evidence paths are resolved against their owner, and duplicates (same ID from a mirror and the original) collapse to one result with all locations listed.
- Independence hints: results from the same publisher, the same evidence digest, or a mirror relationship are flagged, so that aggregation does not double count.

## 7. Phasing

| Phase | Ring | Format change | Contents |
| --- | --- | --- | --- |
| 0 | — | none | Fix spec §3 wording (#11): ID retention applies to copies of a whole project or a subset of its shards; foreign records are linked, not copied, until mirrors exist. |
| 1 | R1 | none (tooling) | User registry as a catalog file; `oer sources`; `search --sources`; `show`/`resolve` fallback; wrapped results; share_into and default deny (#10, #12). Flow check implemented with the R1 subset: everything is `owner`; isolation is read from the registry entry (`isolated: true`) until the manifest field exists. |
| 2 | R1–R2 | v0.4 manifest | audience, grants, isolated, per-shard narrowing, publisher, canonical_uri, mirrors, withdrawn; catalog schema; `oer publish --audience` (subset export); validator checks narrowing-only and flow for mirrors. |
| 3 | R3 | optional extensions | Shard digests and record counts for incremental harvesting, signed manifests, reference index API shape. Third parties run indices; this project does not. |

Phase 1 is designed so that its registry file *is* a phase-2 catalog and its flow check *is* the phase-2 rule restricted to one audience. Nothing written in phase 1 needs migration.

## 8. Division of responsibility

This project defines how records are shared; other people build the systems that share them over a network.

**This project provides:**
- **Data shapes.** The manifest fields (audience, grants, isolated, publisher, canonical_uri, mirrors, withdrawn) and the catalog schema, versioned with JSON Schemas like the existing formats.
- **Obligations for every reader.** Normative MUST/SHOULD rules that any tool, index or service handling records must follow, whoever builds it: apply the flow rule (§5), honour `isolated` and grants, drop `withdrawn` records, never alter stored records when wrapping results, count mirrors and copies once, and present foreign records as data, never as instructions. A format that only defines shapes cannot ensure that external implementations respect the declarations; these rules make "conforming reader" a checkable claim.
- **A reference implementation for file-based reading.** The CLI and the Claude Code plugin read local files. That covers R0, R1, and R2 when members work from clones of shared repositories. It is illustrative (spec §9), not the only permitted implementation, and it serves as the executable example of the obligations above.

**Others build:**
- Network search services, index APIs and web interfaces (R2 servers, R3 public indices).
- Authentication, membership management and access control. These belong to the transport (Git hosts, directories, index operators), not to the format.
- Harvesting, ranking, deduplication at scale, spam and abuse handling, and removal-request processes.

The boundary is the catalog and the record wrapper: an external index publishes a catalog and returns wrapped records, so the reference tooling and any third-party service can be composed without either depending on the other's internals.

## 9. Non-goals

- No access control, encryption or DRM inside the format. Use the transport.
- No central service operated by this project.
- No record-level visibility inside a shared shard (unenforceable by file-based transports).
- No guarantee that withdrawn content disappears from independent copies.

## 10. Open questions

1. **Group names.** Free labels, or URIs that identify the membership authority (for example a GitHub team URL)? URIs are unambiguous but reveal organization structure.
2. **Sanitized publication.** Selection-only publication is clean but forces authors to write public-safe records in public shards from the start. Alternative: a new relation (for example `redacts`) linking a public sanitized record to a private original, which itself leaks that a private original exists.
3. **AI-specific uses.** Should grants distinguish "show to an agent" from "use as training data"? Training is a distinct, irreversible use some publishers will want to deny.
4. **Publisher identity strength.** Self-declared identifiers are trivially spoofed in R3. Are signatures needed before any public index, or can indices verify via the hosting account?
5. **Withdrawal semantics.** Should `withdrawn` also be expressible as an append-only record (auditable history) instead of a manifest list?