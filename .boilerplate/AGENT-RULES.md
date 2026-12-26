<!-- managed by boilerplate sha256=3f57a27e2446d4f0659c82bab54aeb99d8ff655bba9466a61ff152e3b30d8772 -->
# Agent rules

Managed by boilerplate; do not edit by hand.

- **Limits.** A file holds at most 250 code lines (blank and comment-only lines do not count).
  A function has at most 5 parameters, 10 branches, 40 statements and complexity 10.
- **Plan before code.** List the modules, each one's layer and single job, and its expected size.
- **One job per module.** Keep I/O, logic and formatting in separate modules. No grab-bag modules.
- **Layers.** Keep I/O at the edges: logic modules never import I/O modules (the layer rules arrive with `[architecture]`).
- **Interfaces** (Protocol, `interface`, trait) only where a second implementation or a test double exists.
- **Branching.** More than 3 cases on a kind that will grow become a table or a strategy.
- **Deep modules.** A small interface with real behaviour behind it. No single-use wrappers or pass-through layers.
- **When a check fails, restructure.** Restructure the code; never suppress a finding and never delete comments to fit.
- **Temp folders.** Tests make their folders in the system temp folder, and never copy a program or other large file there.
- **Checks.** A commit on a branch runs only the safety checks. Before you open a pull request into `main`, run both `pre-commit run --all-files --hook-stage manual` and `pre-commit run --all-files --hook-stage pre-push`.

## Release script

A project with something to release has a script for it (`[release]` in `boilerplate.toml`). The script:

1. Refuses uncommitted changes, also with `--dry-run`.
2. Installs from lockfiles and takes the version from one place.
3. With `--dry-run`, builds fully on any branch, needs no secrets, and never tags, uploads or deploys. A released version is reported, not an error.
4. Without it, runs only on `main` and refuses a released version.
5. Tags the released commit and records each artifact's SHA-256.
6. Can be run again after a failure.
7. Has its use and its rollback steps in the README.

If `[release] required` is missing from `boilerplate.toml`, ask the user whether this project needs a release script.
