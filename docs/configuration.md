# Configuration

Everything is optional. Put what you want in a `DJADMIN` dict:

```python
DJADMIN = {
    "BRAND": "Northwind",
    "ACCENT": "#5b5bd6",
    "MFA": {"REQUIRED": "superusers"},
}
```

Nested dicts merge key by key, so setting one `MFA` option keeps the defaults
for the rest.

## Branding

| Setting | Default | Meaning |
|---|---|---|
| `BRAND` | the admin site header | Name shown in the sidebar and on the login card |
| `BRAND_SHORT` | first letter of `BRAND` | The square letter mark |
| `LOGO_URL` | `None` | An image URL rendered instead of the letter mark |
| `FOOTER` | `None` | A line of text at the bottom of the sidebar |

## Appearance

| Setting | Default | Meaning |
|---|---|---|
| `ACCENT` | `"#4f46e5"` | Accent colour; everything else derives from it |
| `ACCENT_FG` | `"#ffffff"` | Text colour on top of the accent |
| `THEME` | `"auto"` | `auto` \| `light` \| `dark` — the default before a user chooses |
| `DENSITY` | `"comfortable"` | `comfortable` \| `compact` — table and form row height |

A user's own theme choice is stored in `localStorage` and applied before first
paint, so there is no flash of the wrong palette.

## Navigation

| Setting | Default | Meaning |
|---|---|---|
| `SIDEBAR` | `"expanded"` | Initial state: `expanded` \| `mini` \| `hidden` |
| `SIDEBAR_TOGGLE` | `"mini"` | What the toggle collapses *to*: `mini` (icon rail) or `hidden` |
| `NAV_ACCORDION` | `False` | `True` keeps only one app group open at a time |
| `APP_ICONS` | `{}` | `{"shop": "cart"}` |
| `MODEL_ICONS` | `{}` | `{"shop.order": "cart"}` |
| `HIDE_APPS` | `[]` | App labels to keep out of the sidebar |

An app can also keep itself out of the sidebar without any project setting:

```python
class MyAppConfig(AppConfig):
    hide_from_nav = True
```

Icons are guessed from model names when you do not set them — a model called
`Order` gets a cart, `Customer` gets people. See
[Customising](customising.md#icons) for the full list.

## Features

| Setting | Default | Meaning |
|---|---|---|
| `COMMAND_PALETTE` | `True` | The ⌘K palette |
| `DASHBOARD_STATS` | `True` | Per-model stat cards on the dashboard |
| `DASHBOARD_ANALYTICS` | `True` | Sparklines and the admin-activity chart |
| `ANALYTICS_DAYS` | `30` | Days covered by the activity chart |
| `TOASTS` | `True` | Messages as toasts rather than a banner |
| `TOAST_POSITION` | `"top-right"` | Corner the toasts stack in — see below |
| `CONFIRM_MODAL` | `True` | Delete confirmations in a dialog |
| `STICKY_SUBMIT` | `True` | The save bar follows you down long forms |
| `DATE_PICKER` | `True` | djadmin's compact picker instead of Django's calendar popups |
| `FIRST_DAY_OF_WEEK` | `None` | `0` = Sunday … `6` = Saturday. `None` follows the active locale |
| `HISTORY_PANEL` | `25` | Change entries shown beside a change form. `0` hides the rail |

## Toasts

`TOAST_POSITION` takes `top-right` (the default), `top-left`, `top-center`,
`bottom-right`, `bottom-left` or `bottom-center`. Top positions sit clear of
the sticky topbar, and the enter animation slides in from whichever edge the
stack is pinned to. On a phone the stack is always one full-width column at
the position's end of the screen. An unrecognised value falls back to
`top-right`.

## Dates and times

`DATE_PICKER` swaps Django's `admin/js/calendar.js` and
`admin/js/admin/DateTimeShortcuts.js` out of the admin date and time widgets'
media and lets `djadmin/js/datepicker.js` handle them instead. One datetime
then costs one row rather than the two rows, four shortcut controls and
timezone paragraph Django renders:

| Field | What opens |
|---|---|
| `DateField` | a month calendar |
| `DateTimeField` | a month calendar next to a column of times |
| `TimeField` | the times on their own |
| A `DateFieldListFilter` on a changelist | shortcut chips plus a from/to range |

Dates are read and written with the project's own `DATE_INPUT_FORMATS`, via
the `strftime` / `strptime` helpers Django's `core.js` already puts on the
page, so a non-ISO locale keeps working.

Set `DATE_PICKER` to `False` to restore Django's calendar exactly as it was.

## Change history

A change page renders the object's `LogEntry` rows in a rail to the right of
the form, where a change form otherwise leaves a column of empty space. There
is no History button: the content it led to is already on the page. The
`…/history/` URL still exists and still works, and the rail links to it once
there are more entries than `HISTORY_PANEL` allows.

Set `HISTORY_PANEL` to `0` to drop the rail. The button does not come back.

## Command palette

| Setting | Default | Meaning |
|---|---|---|
| `SEARCH_MODEL_LIMIT` | `6` | Models queried for records per keystroke |
| `SEARCH_OBJECT_LIMIT` | `5` | Records returned per model |

These bound the work one keystroke can cause. A model only takes part if its
`ModelAdmin` defines `search_fields`; see
[`palette_search`](modeladmin.md#palette_search) to exclude one.

## Two-factor authentication

```python
DJADMIN = {
    "MFA": {
        "ENABLED": True,
        "REQUIRED": False,          # False | True | "staff" | "superusers"
        "ISSUER": None,             # authenticator app label; defaults to BRAND
        "CHALLENGE_TIMEOUT": 300,   # seconds to finish the second step
        "MAX_ATTEMPTS": 5,          # wrong codes before a lockout
        "LOCKOUT_SECONDS": 300,
        "RECOVERY_CODES": 10,
    },
}
```

See [Authentication](authentication.md).
