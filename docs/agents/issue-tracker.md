# Local Markdown Issue Tracker

Issues and specs for this repo live as Markdown files in `.scratch/`. The v1 spec and its tickets are in `.scratch/v1/`.

## Conventions

- Use one directory per feature at `.scratch/<feature>/`.
- Keep the spec at `.scratch/<feature>/spec.md`.
- Keep one implementation ticket per file at `.scratch/<feature>/<NN>-<slug>.md`, starting at `01`.
- Record triage state in a `Status:` line near the top of the ticket. Use the strings in `triage-labels.md`.
- Record dependencies on a `Blocked by: NN, NN` line near the top. A ticket is unblocked when every listed dependency is `resolved`.
- Append comments and conversation history under `## Comments` at the end of the file.

## When a skill says "publish to the issue tracker"

Create the spec or ticket file in `.scratch/<feature>/`. Create the feature directory if needed.

## When a skill says "fetch the relevant ticket"

Read the referenced file. If given a ticket number, find the file with that numeric prefix in the relevant feature directory.
