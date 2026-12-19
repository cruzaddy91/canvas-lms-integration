# Security

## What this tool touches

- **Canvas**, with a personal access token (`CANVAS_TOKEN`) that can read whatever its owner can. Keep it in a local `.env`, which is gitignored, and revoke it in Canvas under Account, Settings if it is ever exposed.
- **GitHub**, through the `gh` command line tool's own credential store. No GitHub token is kept in a file.
- **Course sites**, with an identifying user agent and a delay between requests. An address that answers 403 is remembered and not retried. The tool does not try to get around access restrictions.

## Course material stays private

Archives are written to private repositories only, which `infra/main.tf` enforces. Submissions, grades, rosters, announcements and discussions are not collected. This repository contains no course material. Everything the demo serves is invented.

## Reporting a problem

Open a private report through GitHub Security Advisories on this repository.
