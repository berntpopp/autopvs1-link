# Changelog

All notable changes to autopvs1-link are documented in this file. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [4.3.6] - 2026-12-23

### Security

- Removed the `orjson` dependency (known advisory, no fixed release). JSON logs now use the standard library encoder and are valid JSON lines (they were written as `b'...'`).
- `/metrics` labels requests with the route template. The raw path put queried variants into the metrics and let any caller create unlimited time series.

### Fixed

- The documented delay between AutoPVS1 requests (`AUTOPVS1_LINK_API_RATE_LIMIT_DELAY`) is now applied to every request and retry. The path used by the tools and routes skipped it, so bulk calls hit the upstream without a pause; uncached bulk calls are slower as a result.
- One rsID or HGVS item in a bulk call no longer aborts the whole call when the Ensembl resolver is not allowlisted; that item reports `external_egress_disabled`.
- An Ensembl 401, 403 or 408 is reported as resolver unavailable, not as an unknown variant.
- Logs and the `mcp` command banner go to stderr, so they no longer corrupt the stdio MCP protocol.
- `max_retries=0` makes one attempt instead of failing with an internal error.

### Changed

- Refreshed the dependency lock and the pinned CodeQL action.

## [4.3.5] - 2026-12-07

### Changed

- Release workflow passes a logged waiver for the deployed Compose overlay gate (Deploy Contract v1 migration pending). v4.3.4 was tagged but not published: the release workflow stopped at that gate.

## [4.3.4] - 2026-12-07

### Fixed

- Fail fast while AutoPVS1 is unreachable (#202): after a call fails to connect (retries spent) or a `get_server_health(check_upstream=true)` probe cannot connect, calls skip the upstream for 60 s and return `upstream_unavailable` (retryable) at once. Any successful response or probe clears the mark.
- Cap the upstream connect timeout at 5 s (read timeout stays `request_timeout`), so a dead route costs about 18 s over three attempts (5 + 1 + 5 + 2 + 5) instead of 93 s.

## [4.3.3] - 2026-12-03

### Fixed

- Offload synchronous BeautifulSoup/lxml HTML parsing in `AutoPVS1Client` to worker threads via `asyncio.to_thread` so parsing no longer blocks the event loop.
- Serialize concurrent callers in `ClientManager._rate_limit` using an `asyncio.Lock` and monotonic slot reservation.
- Reuse a bounded `httpx.AsyncClient` (`follow_redirects=False`) in `VariantRecoderClient` and close it in `shutdown_clients()`; reuse the managed HTTP client for `get_server_health` upstream probes.

### Changed

- Refresh the pinned `python:3.14-slim` base image digest in `docker/Dockerfile`.
- Re-vendor fleet conformance gates (`behaviour.py` validates `untrusted_text` UTC-Z `retrieved_at`; `conformance.py` checks foreign `Origin` rejection on POST/OPTIONS).
- Remove legacy `docker.yml` and `release.yml` workflows, add `make lint-all`, split CI into static checks + single coverage test run, pin/cache `uv` in `conformance.yml`, and set timeouts in `security.yml`.

## [4.3.2] - 2026-11-26

### Fixed

- `get_variant_pvs1_data` lists `hg19` as the first `genome_build` example, and the bulk
  example uses `hg19`, so the first examples describe one variant: `X-82763936-A-T` is an
  hg19 coordinate and returns a PVS1 verdict there (#194).
- `search_variants` answers an HGNC id, Ensembl gene id or NCBI Gene id with `invalid_input`
  (`field`, `allowed_values` and `hgnc_resolve_symbol` in `_meta.next_commands`) instead of an
  empty success; AutoPVS1 search matches gene symbols only. Upstream is not called.
- `search_variants` `_meta.pagination` also carries `next_cursor`, as Response-Envelope
  Standard v1 §5 asks.

## [4.3.1] - 2026-11-26

### Fixed

- `python server.py` (and so `make dev`) passes its command-line arguments on to the `server`
  command. `--transport`, `--host` and `--port` were dropped before, so `make dev` bound
  `0.0.0.0:8000` instead of the `127.0.0.1` it names. Without arguments the behaviour is
  unchanged.

## [4.3.0] - 2026-11-26

### Added

- Response-Envelope v1.2 provenance: every successful data result carries `_meta.source`
  (`autopvs1`), `_meta.data_version` (`live`; AutoPVS1 publishes no release identifier) and
  `_meta.retrieved_at` (UTC). The fetch time is cached with the value, so a cache hit reports
  the time of the fetch that filled the entry; a bulk call reports its oldest fetch.
- `_meta.elapsed_ms` is on every envelope, including errors and tools that make no upstream
  call, where it is the call's own wall-clock (Response-Envelope v1, section 4).

### Tests

- Every data tool result is validated against the published envelope JSON Schema v1.2.0,
  vendored with a pinned SHA-256 (`tests/conformance/envelope-v1.2.schema.json`).
- Re-vendored the behaviour gate, which now checks the provenance rule.

## [4.2.3] - 2026-11-21

### Fixed

- `get_variant_pvs1_data` (and the bulk/CNV paths through the same parser) parses AutoPVS1's
  gene-specific-criteria page, which replaces the flowchart tree for CDH1 (canonical splice sites,
  `Strong`) and PTEN (truncations 5' of c.1121, `VeryStrong`). These variants, e.g. hg38
  `16-68821999-A-C` (CDH1 c.1712-2A>C), failed with `parse_error`. The rule text is returned as the
  single `decision_tree` step and `preliminary_decision_path` is the gene (#185).
- `parse_error` now canonicalises to `error_code: internal` instead of `upstream_unavailable`: the
  page was delivered, so it is a parser gap, not an outage. Its message and recovery guidance no
  longer suggest a retry (#185).

## [4.2.2] - 2026-11-19

### Fixed

- `genome_build` accepts `GRCh38` / `GRCh37` (case-insensitive) as aliases for `hg38` / `hg19`,
  the names other fleet tools use; they were rejected as `invalid_genome_build`. An unknown build's
  error names the field and the supported values (#183).
- An argument-validation error now names the offending argument when it is a declared parameter
  (e.g. a missing `genome_build`), and the `tool argument validation failed` log line carries the
  tool and those field names. Unknown argument names are still never echoed or logged (#183).

## [4.2.1] - 2026-11-18

### Security

- SDK 2 echoed an unknown JSON-RPC method name verbatim in the METHOD_NOT_FOUND error
  `data` (both protocol eras); a low-level middleware now strips it (fixed
  `-32601 Method not found`), and the log scrub covers the SDK 2 runner/dispatcher lines
  (`mcp.server.runner`) that echo the method.
- The resource/prompt protocol backstop raises `MCPError(INVALID_PARAMS)` instead of a plain
  exception (which SDK 2 sent as JSON-RPC code `0`), so callers get `-32602` again.

## [4.2.0] - 2026-11-18

### Changed

- Upgrade FastMCP 3.4 → 4.2.2 and MCP SDK 1.x → 2.x; supports the 2026-07-28
  sessionless protocol era alongside the legacy handshake.
- Not-found reflection guard Layer 3 (protocol backstop) ported to the SDK v2
  `get_request_handler`/`add_request_handler` API; `mcp.types` usages moved to
  snake_case fields; `httpx2`/`httpcore2` loggers added to third-party suppression.
- New test drives `server/discover` → `tools/list` → `tools/call` over the modern era.

## [4.1.14] - 2026-11-13

### Changed

- CI: re-pin the reusable container CI/release workflows to genefoundry-router v0.10.17 (`2cd86e3`), picking up the release recovery-path (v0.10.14), validate-config evidence-predicate (v0.10.16), and recovery attestation / GHCR tag-race / partial-rerun fixes (v0.10.17).

## [4.1.13] - 2026-11-11

### Fixed

- Fleet dependency and security sweep: joserfc 1.7.6, fastmcp 3.4.10 (fastmcp-slim),
  filelock 4.2.1, virtualenv >=21.14.9 (all open Dependabot advisories); GitHub
  Actions SHA bumps (setup-python 7.1.0, setup-uv 10.3.3, codeql-action 4.39.1).

## [4.1.12] - 2026-10-28

### Fixed

- Re-release of 4.1.11: pin the router reusable workflows to genefoundry-router v0.10.10, whose
  refreshed control ledger lets the container release pass "Enforce fleet release controls" (4.1.11 was
  tagged but never published).

## [4.1.11] - 2026-10-28

### Security

- Authlib 1.9.1 (CVE-2026-96760 critical, CVE-2026-114615/114616 high) and dnspython 2.9.0
  (CVE-2026-114605 high); both transitive, lock-only bump.

## [4.1.10] - 2026-10-20

### Security

- certifi 2026.10.19: drops emSign root CAs whose intermediate CA keys were compromised (critical).

### Changed

- Unify on Python 3.14 (requires-python, tooling, CI single-version matrix, router reusable workflows v0.10.5); cancel superseded PR runs; Dependabot no longer proposes Python minor jumps.

## [4.1.9] - 2026-10-20

- Security: upgrade `mcp` to 1.30.0 to fix the unbounded session accumulation in the StreamableHTTP transport (Dependabot alert).
- Changed: bump `fastapi` to 0.143.0, `pydantic` to 2.14.0, `mypy` to 2.4.0, `pytest-mock` to 3.16.0, `ruff` to 0.16.10.
- Changed: bump `actions/upload-artifact` to v7.0.2 and `astral-sh/setup-uv` to v10.3.0; pin the reusable container workflows to `genefoundry-router` v0.10.4.

## [4.1.8] - 2026-10-03

- Update PyJWT to 2.15.0 and virtualenv to 21.7.13; preserve the open bot targets for AnyIO, soupsieve, orjson, Typer, and Ruff.
- Refresh the pinned Python 3.14 base image, GitHub Actions, and reusable container workflows.


## [4.1.7] - 2026-09-18

- Consolidated dependency updates: bumped `gunicorn` to 26.2.0, `pydantic` to 2.13.5, `lxml` to 6.1.3, `ruff` to 0.16.8, `mypy` to 2.3.1.
- Updated reusable container workflows to `genefoundry-router` v0.9.1 and `setup-uv` to v10.1.0.
- Applied Debian security upgrades in base container image.
- Configured Dependabot grouping for `uv` and `github-actions`.

## [4.1.6] - 2026-09-02

- Deploy: declare the image's numeric uid:gid in docker/docker-compose.npm.yml so the fleet
  controller can deploy the service; a guard test keeps `user` out of the release Compose files.

## [4.1.5] - 2026-08-31

- Re-pinned the Python base image and all CI workflow dependencies to reviewed immutable revisions.

## [4.1.4] - 2026-08-10

Consolidated Dependabot maintenance release. No REST or MCP behaviour change.

### Security

- Updated locked `cryptography` to 50.0.0, closing CVE-2026-69247 without
  weakening the container's fail-closed HIGH/CRITICAL vulnerability policy.

### Changed

- Updated Uvicorn to 0.52.1, Typer to 0.27.1, FastMCP to 3.4.6 and Ruff to
  the current 0.16.x release.
- Re-pinned the container CI and release reusable workflows to the reviewed
  `genefoundry-router` v0.7.4 commit.

## [4.1.3] - 2026-07-30

CI now tests the interpreter the container actually ships. No runtime
behaviour change.

### Changed

- The CI `quality` job runs as a matrix over Python `3.12` and `3.14`. `3.12`
  is the declared `requires-python` floor and stays tested so the floor is not
  a false claim; `3.14` is what `docker/Dockerfile` ships. Previously the unit
  and integration suites only ever ran on 3.12, so a 3.14-only stdlib or typing
  regression could reach the published image uncaught. The coverage gate still
  runs once, on the 3.14 leg, so the matrix does not double CI time.
- Removed the repo-root `.python-version` pin (`3.12`). uv resolves the project
  interpreter from `.python-version` **in preference to** the one on `PATH`, so
  with the file present both matrix legs would have silently run on 3.12 and the
  matrix would have been decorative. Interpreter selection now comes from
  `requires-python` plus whatever `actions/setup-python` puts on `PATH`, which is
  how the rest of the fleet already works.

### Unchanged

- `requires-python`, ruff `target-version` and mypy `python_version` all stay at
  `3.12`. The floor is deliberate; only the *tested* range widened.

## [4.1.2] - 2026-07-30

Consolidated Dependabot sweep. No runtime behaviour change.

### Changed

- Re-vendored the behaviour conformance gate from genefoundry-router `56db958`
  (`docs/conformance/behaviour.py` blob `c69801687`) so live MCP contract checks
  treat not-found example probes as inconclusive and keep empty auxiliary objects from hiding counted rows.
- Dependencies: `fastapi` 0.139.0 → 0.141.1, `prometheus-client` 0.25.0 →
  0.26.0, `typer` 0.26.8 → 0.27.0, `ruff` 0.15.21 → 0.16.0, `pre-commit`
  4.6.0 → 4.6.1.
- Ruff's lint rule set is now declared with `select` instead of
  `extend-select`. ruff 0.16.0 grew its *default* rule set from 59 to 413
  rules; `extend-select` would have silently adopted all of them. The listed
  rules are a superset of the pre-0.16 default, so the effective rule set is
  unchanged.
- Pinned GitHub Actions: `actions/checkout` 7.0.0 → 7.0.1,
  `actions/setup-python` v6 → 7.0.0, `astral-sh/setup-uv` 8.3.2 → 9.0.0.
- Container base image `python:3.14-slim` re-pinned from digest `b877e50` to
  `cea0e60`.

## [4.1.1] - 2026-07-16

### Fixed

- Disease-mechanism `clinical_validity` now preserves only the selected
  AutoPVS1 option rather than concatenating every HTML select option.
  `"not_available"` explicitly represents a blank static cell or a select
  without exactly one selected, non-empty value (zero, multiple, or empty
  selected options); it is not a clinical conclusion.

## [4.1.0] - 2026-07-15

Tool-surface budget + MCP contract hardening (genefoundry-router#75). MINOR: the
optional `outputSchema` wire field is removed and `error_code` is canonicalised to
the closed six-value enum, with the previous granular value preserved as the new
optional `error_subcode`. No tool, parameter, or runtime `_meta` field is removed.

### Changed

- **Tool surface cut from ~30,322 to ~3,739 tokens (−88%).** Every tool is now
  registered with `@mcp.tool(output_schema=None)` and the server is built with
  `FastMCP(dereference_schemas=False)`. `outputSchema` was 88% of this server's
  surface and is optional in MCP; `structuredContent` is unchanged — the full
  `_meta` (citation, capabilities_version, cost hints, pagination) still ships on
  every dict-returning tool. All 7 tools are now well under the 1,200-token cap and
  the server under 10,000 tokens (Tool-Surface Budget Standard v1, `#73`).
- **`error_code` is now the closed six-value enum** `invalid_input | not_found |
  ambiguous_query | upstream_unavailable | rate_limited | internal`
  (Response-Envelope Standard v1). The specific reason (`invalid_variant_id`,
  `upstream_timeout`, `requires_disambiguation`, …) is preserved on the wire as the
  optional `error_subcode`. Canonicalisation happens once at the `error_envelope`
  chokepoint, with an `internal` backstop, so a future subcode cannot leak a
  non-enum `error_code`.
- **`search_variants` `response_mode='summary'`** now retains the stable
  identifiers (`variant_id` + re-fetch `url`) per row instead of dropping all rows —
  a zero-row `success:true` while pagination reported matches was a silent-empty
  anti-pattern the Behaviour gate forbids.

### Added

- **`examples` on every required and array parameter** (`genome_build`,
  `variant_id`, `cnv_id`, bulk `items`, `query`) so the Behaviour Conformance gate
  can construct a valid call for every tool — 0 UNGATED (Tool-Schema Documentation
  Standard v1, S2/S3).
- **`_meta.pagination`** (`total_count` + `has_more`) on `search_variants` so a
  partial page is distinguishable from an exhaustive one.
- **Arg-validation errors now name the valid parameters** via `allowed_values` (the
  offending caller-supplied argument name is still never echoed) so a model can
  self-correct (MCP 2025-11-25 SEP-1303).
- **Behaviour Conformance v1 gate** vendored into `tests/conformance/`
  (`behaviour.py` + `test_behaviour_v1.py`, byte-identical from the router) and
  wired into `conformance.yml`; a `test_tool_surface_budget` regression guards the
  server's own surface against the budget offline.

## [4.0.5] - 2026-07-14

### Fixed

- **The NPM deployment would have lost its public hostname on the next deploy.**
  `docker-compose.prod.yml` sets `container_name: !reset null`, which is right for the
  standalone production stack it targets. But the deployed chain is
  `docker-compose.yml -f docker-compose.prod.yml -f docker-compose.npm.yml`, and Nginx
  Proxy Manager forwards to a **container name** on the shared network — the live proxy
  host emits `proxy_pass http://autopvs1_link_server:8000;`. With the name reset and
  nothing restoring it, Compose would have named the container
  `autopvs1-link-npm-autopvs1-link-1`, NPM could not have resolved it, and
  `autopvs1-link.genefoundry.org` would have started returning 502 the moment the server
  pulled this compose. `docker-compose.npm.yml` now restores
  `container_name: autopvs1_link_server`. `docker-compose.prod.yml` is untouched.

### Added

- `AUTOPVS1_LINK_IMAGE` in `.env.docker.example`. The prod overlay has always required it
  (it fails closed without it), but it was documented nowhere an operator would copy.

## [4.0.4] - 2026-07-13

### Fixed

- Re-pin the reusable container CI and container release workflows to the
  corrected GeneFoundry container release standard revision
  (`58d011d9c72efe90337244342fdec703f2b5b4b9`). The previously pinned revision
  carried latent release-pipeline defects that were fixed centrally, including
  GHCR authentication before the version alias push. Research use only.

## [4.0.3] - 2026-07-13

### Build

- Adopt the GeneFoundry container-release standard: add SHA-pinned central
  container CI/release callers, typed `container-release.json`, digest-only
  production Compose, complete OCI image labels, and normalized Docker context
  exclusions. Research use only; not for clinical decision support.

## [4.0.2] - 2026-07-11

### Security

Guard the FastMCP-core not-found reflection surface. FastMCP core reflected the
caller's OWN requested tool name, resource URI, or prompt name (with any
control/zero-width/bidi/NUL code points) back to the caller and to logs BEFORE
backend middleware ran. A new `autopvs1_link/mcp/notfound_guard.py` closes it
with fixed, input-free messages built from constants only: a tool-name registry
preflight (`on_call_tool` -> fixed `not_found` envelope, no `_meta.tool` echo), a
URI-free `on_read_resource` boundary, an outermost protocol-handler backstop for
the unknown-tool return path and the unknown-resource/prompt dispatch errors, and
a validation-log scrub filter over the FastMCP-core and MCP-SDK request logs.
Caller self-reflection surface; defense in depth; research use only.

## [4.0.1] - 2026-07-11

### Security

Defense in depth: caller-visible error messages/details are fixed/validated and
sanitized of control/zero-width/bidi/NUL code points; the upstream Variant
Recoder body, raw/instruction-shaped variant input, and hostile argument names
are no longer echoed into MCP messages, details, bulk rows, or next_commands.
Research use only.

## [4.0.0] - 2026-07-11

### Security

**BREAKING.** All AutoPVS1 scraped free-text surfaces on `get_variant_pvs1_data`
and `get_cnv_pvs1_data` (and the bulk variants of both) now ship as the
Response-Envelope v1.1 typed `untrusted_text` object (`kind`/`text`/
`provenance`/`raw_sha256`) instead of a bare string, so a downstream MCP
client can never mistake AutoPVS1-sourced HTML for first-party instructions.
Defense in depth; research use only.

- New `autopvs1_link/mcp/untrusted_content.py`: the fleet's structural fence
  primitive (`fence_untrusted_text`, `UntrustedText`), copied verbatim from
  the released PubTator reference, plus the Decision-D7 size/object-count
  limits helper (`enforce_untrusted_text_limits`, `UntrustedTextLimitError`).
- Fenced surfaces on `pvs1_flowchart`: `decision_tree[*].code` (the PVS1
  criterion description itself), `decision_tree[*].note_text`,
  `terminal_note` (summary mode, ambiguous verdicts), and `path_gloss`
  (summary mode only — see no-duplication below).
- Fenced surface found during the fleet-wide "hunt for missed surfaces"
  sweep: `disease_mechanisms[*].disease` (the scraped ClinGen disease
  name) — not in the original tracking-issue surface list. `gene`,
  `inheritance`, `clinical_validity`, `consideration`, and
  `adjusted_strength` stay bare strings; they are short controlled
  vocabulary (HGNC symbol, ClinGen categories), not free prose.
- **No-duplication (Response-Envelope v1.1):** each scraped prose is emitted
  exactly once. `decision_tree` is the single canonical carrier of every
  `code` + hoisted `note_text`, so the old `notes` legend dict and the
  `decision_tree_raw` audit copy — which re-shipped the same prose — were
  **removed** from the output schema. `path_gloss` embeds the branch `code`
  text, so it now rides ONLY in `summary` mode (where `decision_tree` is
  absent and it is the sole carrier); standard/full modes drop it because
  `decision_tree` already carries those codes.
- Limit enforcement runs over every `untrusted_text` object a response emits,
  aggregated (not per-record): `get_variant_pvs1_data` / `get_cnv_pvs1_data`
  check flowchart prose + all `disease_mechanisms` rows in one call, and the
  bulk tools (`get_variants_pvs1_data_bulk` / `get_cnvs_pvs1_data_bulk`) run a
  single **response-wide** `enforce_untrusted_text_limits` across every item
  so an aggregate over the 10-item batch cannot silently exceed the
  128-object / 8 MiB ceiling. A breach maps to the new typed
  `untrusted_text_limit_exceeded` error code (registered in
  `KNOWN_ERROR_CODES`), never the generic `parse_error`/`internal_error`.
- `record_id` provenance: AutoPVS1's own cHGVS notation
  (`NM_000307.5:c.604A>T`, i.e. already `{transcript}:{variant}`) when the
  page exposed one, else `{genome_build}:{variant_id}`
  (`{genome_build}:{cnv_id}` for CNVs); disease-mechanism rows append
  `#disease:{index}`.

## [3.1.0] - 2026-07-11

### Security

- Re-enabled FastMCP 3.4.4 strict Host/Origin protection with configurable
  allowlists (default-deny). The v3.0.0 release had left FastMCP's DNS-rebinding
  guard disabled as an emergency workaround; this restores it properly on
  FastMCP >=3.4.4 with explicit `allowed_hosts`/`allowed_origins` and an
  outermost strict host/origin middleware covering `/health`, `/api/...`,
  `/metrics`, and the mounted `/mcp` sub-app.
- New env configuration: `AUTOPVS1_LINK_SERVER_ALLOWED_HOSTS` and
  `AUTOPVS1_LINK_SERVER_ALLOWED_ORIGINS` (JSON arrays; wildcards rejected).
  Defaults are loopback-only, so operators must add the proxied public host in
  production or router federation will return 421.

## 3.0.0

**BREAKING.** Outbound variant transfer is now disabled by default. Deployments
that intentionally use the public AutoPVS1 and Ensembl services must set
`AUTOPVS1_LINK_API_EGRESS_MODE=allowlist` and provide the approved bare HTTPS
origins in `AUTOPVS1_LINK_API_ALLOWED_UPSTREAM_ORIGINS`. The production Compose
profile includes the current public-research origins; patient-data deployments
must keep egress disabled or substitute operator-approved self-hosted services.

### Security

- Enforce a default-deny, exact-origin HTTPS policy before every outbound
  request and redirect hop, with URL parsing matched to HTTPX and an absolute
  five-redirect ceiling.
- Remove client IP addresses and query parameters from the production logging
  profile and identify outbound requests with an honest project user agent.
- Fail closed when upstream result strength or response shape drifts, returning
  stable deployment-policy and upstream-format error envelopes without leaking
  submitted variants.
- Declare the public-research AutoPVS1 and build-specific Ensembl origins in
  production Compose and document the separate network-layer egress control
  required for regulated deployments.

## 2.0.3

### Changed

- Merge the consolidated Dependabot dependency sweep (#58 — fastapi, uvicorn,
  typer, mcp, fastmcp) with the security-remediation release (docker loopback
  bind + variant/query log redaction, finding M2). No behaviour change beyond
  the merged dependency bumps and security fixes.

## 2.0.2

### Security

- Loopback-bind (`127.0.0.1`) the base `docker-compose.yml` host port so
  copying it to a server never publishes the unauthenticated backend on the
  public IP; production reaches it only via the router / reverse proxy.
- Stop logging variant coordinates, CNV ids, HGVS, and free-text queries via
  a field-name log redactor (GDPR Art. 9, finding M2).
- Close the exception-string log leak: an `httpx.HTTPStatusError` stringifies
  to `... for url '<variant-url>' ...`, so `error=str(exc)` on the upstream
  fetch paths smuggled the patient variant past the field-name scrub. The
  redactor now scrubs `error`/`exception`/`exc` values, and the upstream
  failure log sites emit `error_type` (the exception class) instead.

## 2.0.1

### Security

- Harden AutoPVS1 upstream-provenance test assertion to exact source match
  (clears CodeQL `py/incomplete-url-substring-sanitization`).

## 2.0.0

**BREAKING.** Adopts the [GeneFoundry Response-Envelope Standard v1](https://github.com/berntpopp/genefoundry-router/blob/main/docs/RESPONSE-ENVELOPE-STANDARD-v1.md)
flat banner. Every MCP tool's `structuredContent` shape changed; there is no
compatibility shim (pre-alpha fleet standard). Migration: replace `ok` reads
with `success`; replace `data` reads with `result` (single-item tools:
`get_variant_pvs1_data`, `get_cnv_pvs1_data`, `get_server_health`,
`get_server_capabilities`, `clear_cache`) or `results` plus sibling
top-level keys (collection tools: `search_variants` — `pagination`,
`total_count`, etc. move to the top level; the bulk tools — `total`,
`attempted`, `succeeded`, `failed` move to the top level, and the aggregate
list is renamed `items` -> `results`); replace `error.code` /
`error.message` / `error.retryable` / `error.suggestions` /
`error.details` reads with the flat top-level `error_code`, `message`,
`retryable`, `suggestions`, `details`, plus a new `recovery_action` hint;
replace `meta` reads with `_meta` (`meta.research_use_only` is now
`_meta.unsafe_for_clinical_use`; `_meta` gains `tool` and
`capabilities_version`). Per-item bulk envelopes (`results[i]` ->
`{ok, input, data, error, meta}`) are unchanged — the standard governs the
outer MCP result frame only.

### Security

Closes issue #41 — PII / GDPR Art. 9 hardening.

- **Variant IDs never appear in logs.** `_request_log_context` now applies
  `_sanitize_path` before binding the `path` field: `/variant/{genome}/{id}`
  and `/cnv/{genome}/{id}` paths are logged as `/variant/<genome>/<redacted>`
  and `/cnv/<genome>/<redacted>`.  Covers both the INFO (incoming request) and
  ERROR (request failed) branches.  `error=str(e)` is also omitted from the
  error event — exception messages can echo patient-derived identifiers;
  `error_type` + `exc_info=True` provide equivalent debugging signal.
- **`query_params` never logged** (variant IDs can appear in query strings);
  `client_ip` and `user_agent` logged only when `log_client_ip=True` opt-in is
  set (controlled by `settings.debug`; off in production).
- **`AUTOPVS1_LINK_ENVIRONMENT=production`** set in `docker/docker-compose.prod.yml`
  so the production logging profile (JSON format, WARNING level) activates
  without manual override.
- **Honest `User-Agent`** — the HTTP client no longer spoofs a browser string;
  outbound requests now identify themselves as `autopvs1-link/<version>`.
- **`upstream_format_unrecognized` warning code** registered for scraped
  PVS1 strength values that don't match the known set, plus provenance note
  on scrape-tier envelopes so callers can assess data freshness.

### Fixed
- MCP Streamable-HTTP endpoint now serves `POST /mcp` directly (200) instead of
  issuing a 307 redirect to `/mcp/`. The MCP route is now baked into the ASGI
  sub-app (`http_app(path="/mcp")`) and the sub-app is mounted at root (`/`),
  matching the rest of the GeneFoundry `-link` fleet. FastAPI routes
  (`/health`, `/api/...`) still take precedence over the catch-all mount.

### Changed
- `serverInfo.name` standardized from `AutoPVS1 Link` to **`autopvs1-link`**
  (lowercase, hyphenated, matching the `autopvs1` namespace token), per
  Tool-Naming Standard v1 Rule 5.

## 1.3.1

Adopts the GeneFoundry Container & Deployment Hardening Standard v1. Security/chore
release, no API changes.

### Security
- Digest-pinned the `python:3.14-slim` base image (build now byte-reproducible).
- Wired the previously dead `cors_origins` setting into the FastAPI app via
  `CORSMiddleware`, and made it never pair wildcard origins with
  `allow_credentials=True`.
- Dev compose no longer runs as `root`: it now builds the production stage and
  runs as the non-root `app` user (no stage runs as root).
- `container-security` CI workflow now **fails on fixable HIGH/CRITICAL** Trivy
  findings (in addition to the existing report + CycloneDX SBOM artifact).
- Prod overlay log rotation raised to 50m x 5.

## 1.3.0

Adopts the [GeneFoundry Tool-Naming & Normalization Standard v1](https://github.com/berntpopp/autopvs1-link/issues/24)
(closes #24). **No tool renames** — every tool name was already unprefixed,
`verb_noun` snake_case, canonical-verb, and ≤ 50 chars, so this is a
non-breaking MINOR release.

### Added
- Domain `tags` on every MCP tool (`variant`, `cnv`/`copy-number`,
  `classification`, `discovery`, `bulk`, `meta`, `health`, `admin`) so the
  `genefoundry-router` gateway can filter and curate the surfaced toolset.
- `tests/unit/mcp/test_tool_names.py`: CI guard asserting every registered
  tool name matches `^[a-z0-9_]{1,50}$`, starts with a canonical verb
  (`get`/`search`/`list`/`resolve`/`find`/`compare`/`compute`), and never
  self-prefixes the `autopvs1` namespace token. The gated, off-by-default
  `clear_cache` (`clear` verb) is encoded as a documented exception.

### Documentation
- README now documents the canonical gateway **namespace token `autopvs1`**
  (tools surface as `autopvs1_<tool>`) and the stable `serverInfo.name`
  (`AutoPVS1 Link`), per Tool-Naming Standard v1 Rule 5.

### Notes
- `clear_cache` keeps the non-canonical `clear` verb as an approved
  gated-destructive exception (off by default; never on the standard surface).
- The `response_mode` enum (`ids_only|summary|standard|full`) and the
  deprecated `genome_version` alias on `search_variants` are unchanged; both
  are deferred to a future fleet-level decision / breaking release per #24.

## 1.2.0

### Changed (BREAKING)
- Default `meta_mode` is now `compact` (was `full`) on every MCP tool.
  Responses that omit `meta_mode` now carry `recommended_citation` as
  `{doi, pmid}` only. Request `meta_mode=full` for the verbatim citation
  `text` + `url`. Rationale: the full metadata block out-weighed the data
  payload by default; trimming follows Anthropic ("return only high-signal
  information") and Google ("trim ceremony, never trim grounding data").

### Added
- `pvs1_flowchart.path_gloss`: a deterministic one-line rationale (the
  traversed decision-tree branch + terminal strength) on every PVS1
  verdict in summary/standard/full modes — closes the bare-code
  groundedness gap without widening to standard.
- `meta.next_commands`: machine-executable `{tool, arguments, reason}`
  next steps on variant/cnv/search/bulk success envelopes and on
  `requires_disambiguation` errors.
- `meta.expected_cold_latency_ms`: per-response cold-call latency hint on
  cold scrape-tier envelopes.

### Documentation
- Cursor contract corrected: `next_cursor` is a base64url-encoded offset
  (not opaque, not authenticated), documented honestly.

## [Unreleased]

### Breaking

- **MCP default `response_mode` flipped to LLM-first sizing
  (v1.1.0).** `get_variant_pvs1_data`, `get_cnv_pvs1_data`, and both
  bulk variants now default to `"summary"` (verdict + final strength,
  ~1.5 KB); `search_variants` defaults to `"ids_only"` (variant_id +
  url per row). Anthropic's Tool Search docs and the Pydantic /
  Codilime "ruthless brevity" engineering write-ups (research
  2026-05-30) put consensus behind smaller-by-default for
  LLM-consumed MCPs; the prior `"standard"` default shipped the full
  decision tree on every first-turn call, wasting ~70% of the typical
  token budget when the caller only needed the verdict. Pass
  `response_mode="standard"` to opt back into the decision tree or
  `"full"` for the audit-trail `*_raw` fields. `capabilities_version`
  invalidates automatically (the `_TOOL_SUMMARIES` purpose strings
  carry the new defaults and were edited) and `SERVER_VERSION` ticks
  1.0.0 → 1.1.0 so cache-aware clients pick the change up.

### Added

- **`meta.cost_tier` + `meta.rate_limit_floor_ms` +
  `meta.next_call_earliest_at` on every envelope.** Scrape-tier tools
  advertise `"expensive_cold_cheap_warm"` and the configured upstream
  floor in milliseconds (default 1000); cheap tools advertise
  `"cheap"` and omit the floor. `next_call_earliest_at` is an
  ISO-8601 UTC instant populated only when the call drove an upstream
  request (`cache_status in {"miss", "coalesced"}`) so LLM clients
  know exactly when the rate-limit clock will release. The new
  `autopvs1_link/mcp/cost_tiers.py` registry is the single source of
  truth shared by the wire and the detailed capabilities resource so
  the two cannot drift; a unit test enforces lockstep.
- **`meta.retry_after_ms` on transient errors.** Defaulted to the
  rate-limit floor for `upstream_timeout`, `upstream_unavailable`,
  and `external_resolver_unavailable` so an LLM retrying immediately
  does not just block on the floor; callers can override (e.g. from
  an upstream `Retry-After` header).
- **`meta.next_actions[]` recovery hints on every error envelope.**
  Sourced from a new `ERROR_NEXT_ACTIONS` registry alongside
  `KNOWN_ERROR_CODES` in `autopvs1_link/mcp/registries.py`. Every
  documented code carries a 1-2 item list of specific recovery
  actions so a failing LLM dispatcher can pick the next move without
  paying a ToolSearch round-trip to re-discover the surface. Pinned
  tests assert every code has hints, every hint is non-empty, and no
  orphaned hints exist for deleted codes.
- **Rewritten server `instructions=` string.** Trimmed to ~1725 bytes
  / ~431 tokens (under the 2 KB Claude Code truncation cliff) and
  restructured into a five-block template (purpose → canonical
  workflow arrows → deferred-tool fallback list → error-code legend
  → safety language). Names all six core entry-point tools verbatim
  (`get_variant_pvs1_data`, `get_cnv_pvs1_data`, `search_variants`,
  `get_variants_pvs1_data_bulk`, `get_cnvs_pvs1_data_bulk`,
  `get_server_capabilities`) so cold-start clients can skip the
  deferred-tool ToolSearch round-trip — Anthropic Tool Search docs
  cite 27-40% first-turn cost for that hop. Snapshot byte-length and
  tool-coverage tests guard the string against future drift.
- **`ToolSummaryMCP.default_response_mode`** on the compact
  capabilities tool so cached discovery clients can plan bandwidth
  without parsing the per-tool description.
- **`error_envelope.meta_recovery_hints`** description on the
  detailed capabilities resource explaining the new
  `meta.next_actions[]` and `meta.retry_after_ms` shapes.

### Fixed

- **`ClientManager._request_delay` now reads from
  `settings.api.rate_limit_delay`.** Previously hard-coded to `1.0`
  while the env var `AUTOPVS1_LINK_API_RATE_LIMIT_DELAY` silently
  diverged when tuned — latent bug flagged in the v9.7 codebase
  audit. The MCP envelope now reads the SAME settings value for
  `meta.rate_limit_floor_ms`, so the wire hint and the applied
  behaviour stay in lockstep.
- **Hard-coded cache TTL mirror in
  `presenters/capabilities.py`** replaced with
  `settings.cache.ttl_seconds`, so an env-tuned cache TTL
  (`AUTOPVS1_LINK_CACHE_TTL_HOURS`) auto-propagates to the
  capabilities resource without further edits.

### Changed

- **`SERVER_VERSION` ticked 1.0.0 → 1.1.0** (also
  `autopvs1_link/__init__.py:__version__`, `pyproject.toml`, and the
  `MCPConfig` / `Settings` defaults). MCP-spec-compliant clients
  caching `serverInfo` see the bump; `capabilities_version`
  invalidates via the hash.

### Added

- **Real rsID / HGVS auto-resolution via Ensembl Variant Recoder REST**
  in `get_variant_pvs1_data`. The previous implementation tried to
  resolve non-canonical inputs by calling AutoPVS1's own search box,
  but AutoPVS1 does not index dbSNP rsIDs and only partially handles
  HGVS via redirect, so the documented examples (`rs80357906`,
  `NM_007294.4:c.5266dup`) returned `not_found`. The new resolver
  delegates to Ensembl's authoritative recoder (build-scoped:
  `rest.ensembl.org` for hg38, `grch37.rest.ensembl.org` for hg19) and
  uses the returned `vcf_string` (already in `CHROM-POS-REF-ALT`
  format) as the canonical id sent to AutoPVS1 for PVS1 scoring.
  Recoder results are cached with the same `enhanced_cache` wrapper
  used for AutoPVS1 calls. Live verification: `rs80357906` resolves
  to `17-43057065-G-GG` (BRCA1 c.5266dup on hg38) and scores cleanly.
  Multi-allelic inputs (e.g. `rs56116432`) surface every allele key
  in `details.candidates` (with `id`, `spdi`, `allele_key`,
  `synonym_ids`, `genome_build`, `resource_uri`) and force the caller
  to disambiguate — never silently best-guess. Recoder timeout / 5xx
  / rate-limit returns the new error code `external_resolver_unavailable`
  (retryable=true), distinguishing transient upstream failure from
  permanent `not_found`.
- **Honest `cache_status="coalesced"`** for concurrent same-key
  callers. The previous wrapper used `cache_info().hits` deltas as
  the hit/miss signal, but `async_lru` increments hits synchronously
  for every waiter that joins an in-flight populator's future — so
  the populator AND every coalesced waiter both observed
  `cache_info_after.hits > cache_info_before.hits` and were labelled
  `hit`, even though one drove the upstream call and the others
  waited multi-seconds. The wrapper now maintains a per-method
  in-flight key set and uses miss-delta detection: the originator
  reports `miss` (true upstream work), latecomers report `coalesced`
  (waited on someone else's miss), and post-population callers
  report `hit` (genuine instant cache return). `bypass` is unchanged.
  Documented on the detailed capabilities resource under
  `cache_statistics.wire_cache_status_values`.
- **`get_server_health(check_upstream: bool = False)`** opt-in HEAD
  probe against the AutoPVS1 base URL. Default `False` preserves the
  sub-millisecond cheap-tool contract; explicit `True` returns
  `data.upstream_reachable` + `data.upstream_status` ∈
  `{reachable, unreachable}` so an LLM agent can confirm AutoPVS1 is
  up before scheduling a cold scoring call. Network failures degrade
  to `unreachable` rather than raising.
- **Auto-resolution of non-canonical `variant_id` inputs** in
  `get_variant_pvs1_data` was originally added in this release with a
  search-based fallback; that path has now been superseded by the
  Variant Recoder integration above. The sniffer (`classify_variant_input`)
  and the surface contract (`auto_resolved` warning,
  `requires_disambiguation` on multi-hit, canonical-bypass) are
  retained; only the resolver backend changed. Documented on the
  detailed capabilities resource under `auto_resolution`.
- **`meta.elapsed_ms` and `meta.cache_status`** echoed on every ok
  envelope when an upstream call ran. The cache wrapper records into
  a task-local `ContextVar`; the envelope reads it when assembling
  meta. `cache_status` is one of `hit | miss | bypass`. Both fields
  default `None` and drop from the wire for cheap tools
  (`get_server_health`, `get_server_capabilities`) so LLM consumers
  don't read misleading 0 ms readings.

### Fixed

- **`search_variants` was completely broken on page 1.** The new
  `exclude_none=True` wire-compaction pass stripped `pagination.previous_cursor`
  on the first page, but `SearchPaginationMCP.previous_cursor: str | None` had
  no default — the published JSON schema marked it required and the MCP client
  rejected every call with `Output validation error: 'previous_cursor' is a
  required property`. Adds `= None` defaults to `previous_cursor` and
  `next_cursor` so the schema marks them non-required (consistent with the
  wire strip). Adds a meta-test that calls every tool through `mcp.call_tool`
  and validates the resulting `structured_content` against the tool's own
  published `output_schema` using `jsonschema` — this seam was missing.
- **`capabilities_version` was a stale hash.** It covered only the static
  registries (`KNOWN_ERROR_CODES`, `KNOWN_WARNING_CODES`, `PAYLOAD_MODES`,
  `SERVER_VERSION`) so edits to `tool_summaries` purpose strings or examples
  slipped past the hash; cache-aware clients keyed on it never saw the
  change. Refactors `capabilities.py` to expose the surface as module-level
  plain-dict constants and extends `capabilities_version()` to lazy-import
  and blend `_TOOL_SUMMARIES`, `_CANONICAL_PARAMETERS`, `_COMPACT_WORKFLOW`,
  and `_PERFORMANCE_BLOCK` into the sha256 input.
- **`summary` mode emitted a warning about a suppressed field.** The
  `invalid_external_link` warning rode along even after the wire stripped
  `external_links` from `variant_info`, leaving callers staring at a code
  pointing at a field they could not see. Drops the warning in summary mode.
- **PVS1 flowchart notes parser** now captures the full legend prose for each
  `#N` marker. The previous implementation read only the immediately
  neighbouring tag via `find_next_sibling()`, so `notes['#1']` collapsed to
  the next inline `<b>` token ("2") and `notes['#2']` to an empty `<br>`.
  Fixture-driven assertions now require the full text, so the regression
  cannot reappear silently.

### Changed

- **Breaking (LLM consumers):** every successful wire payload now strips null
  leaves from the inner `data` dump (`exclude_none=True` everywhere, not just
  in summary/ids_only modes). The standard-mode wire no longer ships
  `decision_tree_raw: null`, `external_links_raw: null`, per-step
  `description: null`, or per-step `note_text: null`; per-item bulk envelopes
  drop `error: null` on success and `data: null` on failure; the search
  pagination block drops `previous_cursor` on page one. The outer
  `ok`/`data`/`error`/`meta` shape is unchanged so the documented
  `required_fields` contract still holds; intentional inner nulls inside
  `external_links` (an upstream link we nulled and warned about) stay on the
  wire. Token-efficiency wins ~15-25% on a typical standard-mode call.
- The duplicative `notes` legend dict is dropped from `pvs1_flowchart` in
  summary and standard modes; each `decision_tree` step already carries the
  hoisted `note_text`. Full mode retains the dict for audit-trail use.
- Tool docstrings and the `response_mode` field descriptions now recommend
  `summary` (or `ids_only` for search) as the LLM-first response mode. The
  default response mode stays `standard` so existing callers are unaffected.

### Added

- `meta.effective_chars` on every ok envelope: the byte length of the compact
  JSON `data` dump. Lets clients calibrate against the advertised
  `payload_modes[mode].char_budget` after one call instead of relying on the
  theoretical budget alone.
- Per-tool `performance` block on the detailed capabilities resource, with
  `cost_tier` (`cheap` | `moderate` | `expensive_cold_cheap_warm`),
  `cold_call_seconds`, `warm_call_seconds`, and `cache_ttl_seconds`. Surfaces
  the HTML-scrape upstream's structural cold/warm differential so LLM clients
  can plan first-contact batching and re-call freely once cached.
- `response_mode='ids_only'` tier on every detail tool (`get_variant_pvs1_data`,
  `get_cnv_pvs1_data`, `search_variants`, plus the two bulk variants) for
  lowest-bandwidth lookup. Emits only the upstream identifier, `genome_build`,
  and `source_url` (search keeps `variant_id` + `url` per row). Documented on
  the capabilities resource via the `payload_modes.ids_only` block; clients
  can size requests off the published `char_budget`. Contract widenings
  (`VariantInfoMCP.variant_type`, `VariantInfoMCP.gene_symbol`,
  `CNVInfoMCP.cnv_type`, `CNVInfoMCP.gene_symbol`, `CNVInfoMCP.coordinates`,
  `VariantMCPData.pvs1_flowchart`, `CNVMCPData.pvs1_flowchart`, and the
  descriptive fields on `SearchResultMCP`) are purely additive — existing
  summary/standard/full payloads are unchanged.

### Changed

- **Breaking:** `search_variants` cursor is now an opaque base64url-encoded
  token instead of an integer-offset string; callers persisting offsets
  must round-trip through the returned `data.pagination.next_cursor`.
  `SearchMCPData` replaces its top-level `next_cursor` field with a
  `pagination` block exposing `previous_cursor`, `next_cursor`, `has_more`,
  `offset`, and `total_count_kind` ("upstream_page" by default). Stale
  integer-offset cursors are rejected with `error.code=invalid_search_cursor`.
- Python floor raised to 3.12.
- Build backend migrated from setuptools to hatchling; project managed with
  uv; `uv.lock` is committed.
- Formatter consolidated to ruff (Black removed); ruff config widened to
  include N, UP, B, C4, S, T20, SIM, RUF rule sets.
- CLI ported from click to typer.
- MCP stack bumped to fastmcp 3.2+ and mcp 1.27+; MCP layer refactored into
  `autopvs1_link/mcp/` subpackage; Streamable HTTP transport (SSE retired).
- Environment variable prefix renamed from `AUTOPVS1_*` to `AUTOPVS1_LINK_*`
  with one-cycle dual-read backward-compat shim.
- Observability stack: structlog plus asgi-correlation-id plus prometheus-client.
- `get_cache_statistics` is now an MCP resource. `clear_cache` is gated
  behind `AUTOPVS1_LINK_ENABLE_DESTRUCTIVE_TOOLS=true` (default off).
- HTML/XML parsing hardened with defusedxml.

### Added

- Multi-stage Dockerfile (python:3.14-slim) plus four Compose stacks (base,
  dev, prod, NPM).
- Gunicorn production CMD with uvicorn workers.
- Five GitHub Actions workflows: ci, docker, release, security,
  container-security.
- Dependabot for uv, github-actions, docker, docker-compose.
- `AGENTS.md` (canonical) plus thin `CLAUDE.md` pointer.
- `docs/` split: `architecture.md`, `configuration.md`, `api.md`,
  `MCP_CONNECTION_GUIDE.md`, generated `mcp-tool-catalog.md`.
- pre-commit configuration.
- `/metrics` endpoint (Prometheus) toggleable via `AUTOPVS1_LINK_METRICS_ENABLED`.

### Removed

- `tenacity` dependency (inline retry).
- Black dependency.
- Click dependency.
- Checked-in `coverage.xml`, `*.egg-info/`, `htmlcov/`, `__pycache__/`,
  `.mypy_cache/`, `.ruff_cache/`, `.pytest_cache/`.
- Legacy `server.py` deprecation messages (entry kept as thin Typer-routed
  shim).
