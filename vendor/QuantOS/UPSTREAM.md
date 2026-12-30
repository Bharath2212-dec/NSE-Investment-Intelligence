# QuantOS upstream implementation snapshot

Copied from https://github.com/purysho/QuantOS at commit 57f508cf15cbd6599d873d2cecf7b1b838bff066.

The selected upstream research-engine modules are copied unchanged under src/quantos, with the original Apache-2.0 LICENSE, NOTICE and THIRD_PARTY_NOTICES preserved here. Upstream modules retain their original package-relative imports.

**Integration status:** vendored source, not yet wired into the production NSE pipeline. The next step is to adapt the provider/universe interfaces to NSE securities, NSE annual-report facts, corporate actions and EOD history, then run the upstream regression tests plus NSE-specific tests. SEC/FRED provider assumptions are not enabled as NSE data sources.
