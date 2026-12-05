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

Run the **Sync docs from Synth City** workflow (`.github/workflows/sync-docs.yml`) after each `synth-city` release (or whenever `ROADMAP.md` updates on `master`):

1. In GitHub, open **Actions → Sync docs from Synth City → Run workflow** (or run `gh workflow run sync-docs.yml -f ref=master` or `-f ref=v4.5.0`).
2. Supply one `ref` input: **`master` (default)**, a **release tag** (for example `v4.5.0`), or a **full 40-character commit SHA** that is on `albiexai/synth-city`'s `master` branch. Any other ref (other branch names, short SHAs, missing tags, or off-`master` commits) is refused before any `npm` step runs.
3. The **`build` job** (`permissions: contents: read`, `persist-credentials: false`) checks out `albiexai/synth-city` read-only at that ref, copies `ROADMAP.md` to `src/data/ROADMAP.md`, installs locked docs dependencies (`npm ci`), runs `npm run check:changelog` (when present) and `npm run build`, verifies the result with `npm run check` (including `/roadmap/` heading checks), `npm test`, and `python3 scripts/audit-docs.py dist` (zero external requests on `/docs/`, every internal link and asset resolves, and custom fonts load from `/docs/fonts/` with `LICENSE-OFL.txt`), and uploads `docs/` and `ROADMAP.md` as an artifact.
4. The **`publish` job** (`needs: build`, `permissions: contents: write`, running no `npm` or build scripts) downloads the artifact and checks whether `docs/` (`scripts/docs-changed.py`) or `src/data/ROADMAP.md` changed. If either changed, it pushes a new `docs/sync-*` (or `roadmap/sync-*` when only `ROADMAP.md` changed) branch and writes the compare link, proposed title, and PR description to the job summary. If neither changed (or only the four VitePress shell/search chunks differed), it finishes without pushing a branch.
5. Open the pull request from the compare link in the job summary so `check-pages.yml` runs on it. The workflow never opens PRs, never pushes to `master`, and never deploys; production deployment happens through the existing deploy workflow only after review and Director merge.

To run the same sync and checks locally without pushing a branch:

```bash
scripts/sync-docs.sh [master|tag|full-master-sha]
npm run check
npm test
npm run audit:docs
```

> **Repository setting note:** the Director is leaving **Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests** off. A PR opened with `GITHUB_TOKEN` would not trigger `check-pages.yml`, and the setting would also allow Actions to approve PRs; opening the PR manually from the job summary's compare link keeps both protections intact.

## Product screenshots

All product screenshots show Albiex Synth City in the Blue-Hour Control Room theme at `1440×900` (`16:10`), captured from a disposable seeded `scripts/e2e-instance.sh` instance built from `albiexai/synth-city` `master` (`de42cf4885136aa92fccfd1126fcf5755fe9b11d`) with `SYNTH_CITY_INSTANCE_NAME="This machine"` and synthetic `Release crew` / `example/sample-app` data (never from the production factory, and containing no real host names, IP addresses, provider credentials, or live team data).

| File | SHA-256 |
|---|---|
| `public/assets/tour/overview.png` | `0f82498849a36b09fe1c7ce64373c80454f4569098b48857c850e18a884e1530` |
| `public/assets/work-active.png` | `f83006ee4463af9377041ed23fe0ce7aaa0e462ebb40a07a4a7fe57da66eec85` |
| `public/assets/tour/teams.png` | `542003461234d06b68b3ee16ad9bdde17fa678ce7f64d6fb7f6e947319a9369d` |
| `public/assets/tour/agent-mail.png` | `cb11ca7b28a5d07db41e7489ccd4325c567c4ab9b20714af9ce3aa0a14c21540` |
| `public/assets/tour/agent-bridge.png` | `029d5afd43f6dab3ce049df1cc6037819b78dc4b1d13c6c092f7dee4bf56651d` |

## Tech stack

- Astro (static output in `dist/`)
- Generated VitePress documentation copied verbatim into `dist/docs/`
- Self-hosted fonts under `public/fonts/`: Newsreader, Hanken Grotesk, JetBrains Mono, Chakra Petch (SIL Open Font License 1.1)

## License

MIT
