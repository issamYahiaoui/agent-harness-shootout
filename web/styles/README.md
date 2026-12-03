# Styles

`ink.css`, `fonts/` and `../public/ink.js` are the shared black and white design system of this
project's sites. They are vendored unchanged: do not edit them here. Run
`bash scripts/sync-ink.sh` from the repository root to download the current versions.

- `app/globals.css` imports `ink.css`, maps the shadcn/ui tokens onto its variables, and holds
  the few rules specific to this project.
- `ink.js` is loaded in `<head>`, before the body exists, so its on-load pass finds nothing to
  change and never touches markup React owns. The components in `components/blocks/` render
  the same markup and classes and call `window.ink.tokens` and `window.ink.compare` themselves;
  the theme switch hands its button to `window.ink.theme`.

The fonts (Outfit, DM Sans, JetBrains Mono) are under the SIL Open Font License; see
`fonts/OFL.txt`.
