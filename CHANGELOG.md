# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] — 2026-08-25

### Added
- A date picker that replaces Django's calendar and clock popups. A `DateField`
  opens a month calendar, a `DateTimeField` opens that calendar next to a
  column of times, a `TimeField` opens the times alone. One datetime now costs
  one row instead of two rows, four shortcut controls and a timezone
  paragraph. Turn it off with `DATE_PICKER = False`.
- Date filters on a changelist are shortcut chips (Today, Yesterday, Last 7
  days, Last 30 days, This month, Last month, This year) plus a real from/to
  range, in place of Django's five fixed links. The chips are plain links, so
  they work without JavaScript.
- `FIRST_DAY_OF_WEEK` to override the day the calendar starts on.
- `TOAST_POSITION` to pin toasts to any of the six corners. The default moved
  from the bottom right to the top right, clear of the sticky topbar.
- An object's change history now renders in a rail beside the change form,
  filling the empty column a form leaves on a wide screen. `HISTORY_PANEL`
  sets how many entries it holds, or `0` to hide it.

### Changed
- The change page's History button is gone: its content is on the page. The
  `…/history/` URL is unchanged and the rail links to it when there are more
  entries than it shows.

### Fixed
- A warning raised through `window.djadminToast()` now shows the alert icon
  instead of the success tick.
- djadmin's own CSS and JS now carry a version stamp, so an upgrade cannot
  leave a browser rendering new markup with the previous release's stylesheet.
  Under `DEBUG` the stamp is the file's modification time.
- A wide tabular inline no longer stretches the page sideways on a phone; the
  fieldset around it kept a `min-content` floor of its own.

## [0.1.0] — 2026-08-21

First release.

### The shell
- Sidebar navigation grouped by app, with per-model icons; collapses to an icon
  rail or closes entirely (`SIDEBAR_TOGGLE`), with an animated transition.
- Command palette (`⌘K`) that searches registered models and their records.
- Light / dark / system theme applied before first paint.
- Keyboard shortcuts: `/` search, `c` add, `f` filters, `[` sidebar, `t` theme,
  `⌘S` save, `?` help.
- Toast messages, sticky save bar, responsive layout, RTL stylesheet.

### Dashboard
- Per-model stat cards with a 14-day sparkline and week-over-week delta.
- Admin activity chart for the last 30 days, as server-rendered inline SVG.
- Recent-actions timeline.

### Changelist
- Sticky-header tables, a filter panel that remembers its state, removable
  filter chips and a floating bulk-action bar that appears on selection.
- `badge()`, `money()`, `progress()` and `avatar()` helpers for `list_display`.

### Forms
- Card fieldsets, collapsible sections, restyled inlines, related-object
  widgets, calendar and clock popups, `filter_horizontal` and select2.
- Delete confirmations in a dialog, fetched from Django's own confirmation
  view so permissions and the deletion tree stay server-side; falls back to the
  full page without JavaScript.
- Unsaved-changes guard on change forms.

### Authentication
- TOTP two-factor authentication (RFC 6238) implemented on the standard
  library, with QR enrolment when `segno` is installed.
- Single-use recovery codes stored as keyed hashes.
- Replay protection, attempt throttling with lockout, expiring challenges.
- A per-account security page and an optional site-wide MFA requirement.
- Styled password change and password reset flows.

[0.2.0]: https://github.com/saileshkush95/django-djadmin/releases/tag/v0.2.0
[0.1.0]: https://github.com/saileshkush95/django-djadmin/releases/tag/v0.1.0
