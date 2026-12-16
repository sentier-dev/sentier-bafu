# Working on sentier-bafu

Read `CONTEXT.md` before changing domain language, and flag any conflict with
an ADR explicitly. For consolidation or review
features, read `docs/plans/bafu-community/README.md` and the relevant `docs/adr/`.

## Migration invariants

These follow ADR 0001, which is still proposed. The pinned community-fixes implementation wins conflicting implementation
choices. Preserve its history, interfaces, patch IDs, provenance and tests.
Record disagreements and superseded interpretations; preserve C001/C002 and
the original finding identifiers. Public site inputs are reviewed metadata.
Full XML, private correspondence and local run reports stay outside Pages.

Use `uv`. Keep package tests and the documentation build independently runnable.
Recheck the source revisions before beginning a migration ticket.

## The site frame is shared

Every Sentier site is built from the files listed in `site/shared-sets.json`, among them
`site/style.css` and `scripts/sitebuild/`. This repository is their source; other sites
hold copies. So a change here reaches every Sentier site.

- Change these files only in a pull request, never by a push to `main`. Ask the maintainer
  of the site to review it.
- A design-system pass over them, for example with the DdS skill `dds-design-apply`, may
  align the tokens (palette colours, type, spacing, radii). It must keep the frame, which
  is deliberate: the index colour, the three status signals, the one-row masthead with the
  logo at 120 px, the run stage and the footer. The reasons are in `site/README.md`, under
  "Why the frame is as it is". Section 10 of the DdS design system lists it (proposed in
  Depart-de-Sentier/dds-design#1). Every site is light only: no dark page.
- `scripts/check_frame.py _site` checks the frame on the built site and runs in CI. If it
  fails, the frame was lost: put it back. Never loosen the check to make a change pass.
