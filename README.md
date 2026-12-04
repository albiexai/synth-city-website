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

## Documentation source

The pages under `docs/` are generated. Do not edit them by hand.

- **Source repository:** [albiexai/synth-city](https://github.com/albiexai/synth-city), directory `docs/` (Markdown and VitePress configuration)
- **Last synced commit:** `de42cf4885136aa92fccfd1126fcf5755fe9b11d` (`master`, after Blue-Hour theme PR `#1974`)
- **Build method:** run `npm ci && npm run check:changelog && npm run build` in the Synth City `docs/` directory (or run `scripts/deploy-docs.sh` from Synth City `master`), then replace this repository's `docs/` directory with `docs/.vitepress/dist`.
- **Self-hosted docs fonts:** `Newsreader`, `Hanken Grotesk`, and `JetBrains Mono` (SIL OFL 1.1) are bundled with `LICENSE-OFL.txt` under `docs/fonts/`.
- **Excluded from the public build:** `docs/plans/`, `docs/superpowers/`, and `docs/deploy/`.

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
