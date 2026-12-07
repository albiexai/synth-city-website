# Albiex Synth City Website

Website and public documentation for **Albiex Synth City**, a self-hosted control centre above your coding-agent CLIs to plan, build, review, and merge GitHub issues while you stay in charge.

## Live Site

- Website: https://albiex.org
- Documentation: https://albiex.org/docs/

Old `claudedeck.org` addresses redirect to `albiex.org`.

## Development

The site is built with Astro (static output). All fonts and media are self-hosted under `public/fonts/` and `public/assets/`; the built site and `/docs/` make no external font or asset requests.

```bash
npm ci
npm run dev      # local dev server
npm run build    # astro build, then copies docs/ verbatim into dist/docs/
npm run check    # build, then scripts/check-pages.py on the built pages
npm test         # negative and positive tests for scripts/check-pages.py
```

The build output is `dist/`. The generated VitePress documentation under `docs/` is copied unchanged into `dist/docs/` by `scripts/copy-docs.mjs`.

## Preview and deployment

- **Checks on PRs:** `.github/workflows/check-pages.yml` builds the site, runs `scripts/check-pages.py dist`, and executes `scripts/test-check-pages.py`.
- **Production deployment:** `.github/workflows/deploy.yml` builds, checks, and deploys `dist/` to Cloudflare Pages on pushes to `master` when `CLOUDFLARE_PAGES_PRODUCTION_PROJECT` is configured. Merge to `master` only after review and Director approval.
- **Preview locally:** run `npm run build` and serve `dist/` (for example `python3 -m http.server -d dist`) to verify both `/` and `/docs/` together.
- **Rollback:** revert the merge commit on `master` (`git revert -m 1 <merge-sha>`) after release-owner approval so the deploy workflow publishes the restored state.

## Documentation and roadmap source

The pages under `docs/` and `src/data/ROADMAP.md` are generated/synced from [albiexai/synth-city](https://github.com/albiexai/synth-city). Do not edit them by hand.

- **Source repository:** [albiexai/synth-city](https://github.com/albiexai/synth-city), directories `docs/` (Markdown and VitePress configuration) and `ROADMAP.md` (rendered at `/roadmap/`)
- **Last synced commit:** see the latest `docs: sync from synth-city` or `roadmap: sync from synth-city` commit on `master`
- **Self-hosted docs fonts:** `Newsreader`, `Hanken Grotesk`, and `JetBrains Mono` (SIL OFL 1.1) are bundled with `LICENSE-OFL.txt` under `docs/fonts/`.
- **Excluded from the public build:** `docs/plans/`, `docs/superpowers/`, and `docs/deploy/`.

### Syncing `/docs/` and `/roadmap/`

`/docs/` and `/roadmap/` use separate refs so a roadmap refresh from `master` never rebuilds or publishes unreleased documentation.

Run the **Sync docs and roadmap from Synth City** workflow (`.github/workflows/sync-docs.yml`) after each `synth-city` release or whenever `ROADMAP.md` updates on `master`:

1. In GitHub, open **Actions → Sync docs and roadmap from Synth City → Run workflow**, or run via `gh`:
   - **Roadmap only** (default — skips VitePress and leaves `docs/` untouched): `gh workflow run sync-docs.yml` (or `-f roadmap_ref=master`)
   - **Docs only** from a release tag or full 40-character `master` SHA: `gh workflow run sync-docs.yml -f docs_ref=v4.5.0 -f roadmap_ref=`
   - **Both** (docs from a release tag + roadmap from `master`): `gh workflow run sync-docs.yml -f docs_ref=v4.5.0 -f roadmap_ref=master`
2. Ref validation rules (enforced before any `npm` step runs):
   - **`docs_ref`** (optional, no default): must be an existing release tag (for example `v4.5.0`) or a full 40-character commit SHA on `albiexai/synth-city`'s `master` branch. `master` is refused for docs so unreleased documentation cannot be published by accident.
   - **`roadmap_ref`** (optional, default `master`): accepts `master`, an existing release tag, or a full 40-character commit SHA on `master`.
   - At least one of `docs_ref` or `roadmap_ref` must be set; any other ref (branch names, short SHAs, missing tags, or off-`master` commits) is refused with exit code `2`.
3. The **`build` job** (`permissions: contents: read`, `persist-credentials: false`) runs `scripts/sync-docs.sh` (only when `docs_ref` is set) and/or `scripts/sync-roadmap.sh` (only when `roadmap_ref` is set — no VitePress build and no synth-city `npm` step), verifies the result with `npm run check` (including `/roadmap/` heading checks), `npm test`, and `python3 scripts/audit-docs.py dist`, and uploads only the requested output (`docs/` and/or `ROADMAP.md`) as an artifact.
4. The **`publish` job** (`needs: build`, `permissions: contents: write`, running no `npm` or build scripts) downloads the artifact and checks only the requested file(s): `docs/` via `scripts/docs-changed.py` (when `docs_ref` was set) and `src/data/ROADMAP.md` via `cmp -s` (when `roadmap_ref` was set). If anything changed, it pushes a new `docs/sync-*` branch (when `docs/` changed, alone or together with `ROADMAP.md`) or `roadmap/sync-*` branch (when only `ROADMAP.md` changed) and writes the compare link, proposed title, and PR description to the job summary. If nothing changed (or only the four VitePress shell/search chunks differed), it finishes without pushing a branch.
5. Open the pull request from the compare link in the job summary so `check-pages.yml` runs on it. The workflow never opens PRs, never pushes to `master`, and never deploys; production deployment happens through the existing deploy workflow only after review and Director merge.

To run the same sync and checks locally without pushing a branch:

```bash
scripts/sync-roadmap.sh [master|tag|full-master-sha]   # roadmap only (no VitePress / npm; leaves docs/ untouched)
scripts/sync-docs.sh <tag|full-master-sha>             # docs only ('master' is refused)
npm run check
npm test
npm run audit:docs
```

> **Repository setting note:** the Director is leaving **Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests** off. A PR opened with `GITHUB_TOKEN` would not trigger `check-pages.yml`, and the setting would also allow Actions to approve PRs; opening the PR manually from the job summary's compare link keeps both protections intact.

## Product screenshots

All product screenshots show Albiex Synth City v4.4.4 in the Blue-Hour Control Room theme at `1440×900` (`16:10`), captured from a disposable seeded `scripts/e2e-instance.sh` instance built from `albiexai/synth-city` `master` (`62bccc24a9bc9cd19f502a8710a6f8cd333ab689`) with `SYNTH_CITY_INSTANCE_NAME="This machine"` and synthetic `Release crew` / `example/sample-app` data (never from the production factory, and containing no real host names, IP addresses, provider credentials, or live team data).

| File | SHA-256 |
|---|---|
| `public/assets/tour/overview.png` | `e786b6afbd3331a805a32775e40bb08ec31a6bc648921cc1031451aaed0997c3` |
| `public/assets/work-active.png` | `033a9a15442f964de01a95ed4ef2cda455e97a72b3a860355ff824095944ac84` |
| `public/assets/tour/teams.png` | `6e8a3b3fab0ec013a6cb1114f6a11fb3b1bf8c602cc81955ab9f7992714eedb6` |
| `public/assets/tour/agent-mail.png` | `b8a5a1746eb199837b0c53db1afb117755cac0afc4065c8da09e71c7e423b76f` |
| `public/assets/tour/agent-bridge.png` | `1ea0a654b64cd59bd6abbc88e94eeddc2fe8abec8f9b58bb91b6ec3746d7b945` |

## Tech stack

- Astro (static output in `dist/`)
- Generated VitePress documentation copied verbatim into `dist/docs/`
- Self-hosted fonts under `public/fonts/`: Newsreader, Hanken Grotesk, JetBrains Mono, Chakra Petch (SIL Open Font License 1.1)

## License

MIT
