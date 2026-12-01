# Visual Design

The redesign pairs the reference's warm ivory and burgundy with Gjakova’s Old Bazaar. See the [redesign plan](STACKNOVA_UI_REDESIGN_PLAN.md) for the staged changes.

## Tokens (`frontend/src/assets/main.css`)

| Semantic token | Hex | Compatibility utility | Used for |
|---|---|---|---|
| `--sn-page` | `#FAF7F3` | `limestone` | Page background |
| `--sn-subtle` | `#F3EBE4` | `limestone-deep` | Secondary surfaces |
| `--sn-ink` | `#30231F` | `walnut` | Primary text and staff navigation |
| `--sn-muted` | `#71625B` | `walnut-soft` | Secondary text |
| `--sn-brand` | `#82252B` | `erenik` | Primary actions and current navigation |
| `--sn-brand-hover` | `#651B23` | `erenik-dark` | Strong hover and brand text |
| `--sn-border` | `#E5D9D0` | `stone` | Decorative dividers |
| `--sn-control-border` | `#998275` | `stone-dark` | Input and interactive outlines |

White on burgundy has 9.34:1 contrast. Muted text on ivory has 5.46:1, and the control outline on white has 3.62:1. The focus ring changes from dark amber on light surfaces to light amber on inverse surfaces.

## Type

- **Alegreya** (serif, 500/700) for headings: a literary, slightly calligraphic face that fits a heritage town.
- **Alegreya Sans** (400/500/700) for interface and body text. Same superfamily, clearly distinct.
- Self-hosted through `@fontsource` (SIL OFL), latin + latin-ext subsets only (`ë`, `ç`), so the Content-Security-Policy can stay `font-src 'self'`.
- The body retains a 17px base. Headings scale fluidly and editorial descriptions use a readable line length.

## Layout principles

1. **Visitor editorial surfaces:** the home and Events introductions share an image header, legible overlay and visible credit.
2. **Shared spacing:** the content shell uses fluid gutters, and work panels use one radius, border and shadow system.
3. **Mobile first:** the five visitor sections remain in safe-area-aware bottom navigation through tablet widths. They move into the header at 1024 pixels.
4. **Task-oriented workspaces:** owners have a warm white task bar. Staff use an espresso rail from 1024 pixels and a disclosure menu at narrower widths.
5. **Accessibility floor:** a skip link on every layout; one strong focus style; 44px minimum touch targets; `aria-current` for active navigation; `<html lang>` follows the language; reduced motion respected; form fields have labels, hints and errors wired with `aria-describedby`.

## Imagery

The homepage and Events introduction use a credited, locally hosted Old Bazaar panorama by Shkëlzen Rexha. The [image license and provenance](../frontend/public/editorial/LICENSE.md) apply to those editorial renditions. Place and event listings continue using approved media from their existing APIs.

## Copy

- The interface speaks plainly, in sentence case, with no all-caps labels. Errors say what happened and what to do; they never apologise.
- **Albanian strings were written by the development team and need review by a native speaker at the Municipality before launch** (`frontend/src/i18n/locales/sq.json`).
