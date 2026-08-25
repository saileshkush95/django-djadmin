"""Template tags used by the djadmin templates.

Everything here degrades gracefully: the templates work against a plain
``django.contrib.admin.AdminSite`` too, they just lose the dashboard stats and
the command palette's object search.
"""

import os
from datetime import timedelta

from django import template
from django.db import models
from django.http import QueryDict
from django.templatetags.static import static
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _

from .. import __version__
from ..conf import get_config
from ..icons import icon_for_app, icon_for_model

register = template.Library()


@register.simple_tag(takes_context=True)
def djadmin_conf(context):
    """The resolved ``DJADMIN`` settings, with branding filled in."""
    config = dict(get_config())
    brand = config.get("BRAND") or context.get("site_header") or "Admin"
    config["BRAND"] = brand
    config["BRAND_SHORT"] = config.get("BRAND_SHORT") or str(brand)[:1].upper()
    return config


@register.simple_tag
def dj_icon(name, css_class="dj-icon", size=None):
    """Render one icon from the sprite."""
    attrs = format_html(' width="{0}" height="{0}"', size) if size else mark_safe("")
    return format_html(
        '<svg class="{}" aria-hidden="true" focusable="false"{}><use href="#dji-{}"></use></svg>',
        css_class,
        attrs,
        name,
    )


@register.simple_tag(takes_context=True)
def djadmin_palette_url(context):
    """URL of the command-palette endpoint, or "" on a stock AdminSite."""
    request = context.get("request")
    namespace = getattr(getattr(request, "resolver_match", None), "namespace", None) or "admin"
    try:
        return reverse(f"{namespace}:djadmin_search")
    except NoReverseMatch:
        return ""


@register.simple_tag(takes_context=True)
def djadmin_nav(context):
    """Sidebar navigation built from the admin site's ``available_apps``.

    Returns a list of app dicts, each with an ``icon``, an ``active`` flag and
    its models (also with icons and active flags).
    """
    request = context.get("request")
    path = getattr(request, "path", "") or ""
    hidden = set(get_config()["HIDE_APPS"])
    apps = context.get("available_apps") or context.get("app_list") or []

    nav = []
    for app in apps:
        app_label = app.get("app_label", "")
        if app_label in hidden or _hidden_from_nav(app_label):
            continue
        models = []
        app_active = False
        for entry in app.get("models", []):
            url = entry.get("admin_url") or ""
            active = bool(url) and path.startswith(url)
            app_active = app_active or active
            model = entry.get("model")
            models.append(
                {
                    "label": entry.get("name"),
                    "url": url,
                    "add_url": entry.get("add_url") or "",
                    "active": active,
                    "icon": icon_for_model(model, _admin_for(context, model)),
                    "view_only": entry.get("view_only", False),
                }
            )
        app_url = app.get("app_url") or ""
        nav.append(
            {
                "label": app.get("name"),
                "app_label": app_label,
                "url": app_url,
                "icon": icon_for_app(app_label),
                "active": app_active or (bool(app_url) and path == app_url),
                "models": models,
            }
        )
    return nav


def _hidden_from_nav(app_label):
    """Apps can keep themselves out of the sidebar with ``hide_from_nav``.

    Useful for apps whose tables are an implementation detail with a dedicated
    page of their own — djadmin's own analytics tables, for instance.
    """
    from django.apps import apps as django_apps

    try:
        return bool(getattr(django_apps.get_app_config(app_label), "hide_from_nav", False))
    except LookupError:
        return False


def _admin_for(context, model):
    request = context.get("request")
    site = getattr(getattr(request, "resolver_match", None), "func", None)
    registry = getattr(getattr(site, "admin_site", None), "_registry", None)
    if registry is None:
        from django.contrib import admin

        registry = admin.site._registry
    return registry.get(model)


@register.filter
def dj_initials(value):
    """"Ada Lovelace" -> "AL"."""
    parts = str(value or "").split()
    return "".join(part[0] for part in parts[:2]).upper() or "?"


@register.filter
def dj_startswith(value, prefix):
    return str(value or "").startswith(str(prefix))


@register.simple_tag
def djadmin_active_filter_count(cl):
    """How many filters are currently applied on a changelist."""
    if cl is None:
        return 0
    ignored = {"p", "o", "q", "_popup", "_to_field", "_facets"}
    return len([key for key in getattr(cl, "params", {}) if key not in ignored])


@register.simple_tag(takes_context=True)
def dj_url(context, name, *args):
    """Reverse an admin URL in the *current* site's namespace.

    ``{% dj_url 'logout' as logout_url %}`` works on a custom AdminSite where a
    hardcoded ``{% url 'admin:logout' %}`` would not resolve.  Returns "" when
    the URL does not exist, so callers can simply test the result.
    """
    request = context.get("request")
    namespace = getattr(getattr(request, "resolver_match", None), "namespace", None) or "admin"
    for candidate in (namespace, "admin"):
        try:
            return reverse(f"{candidate}:{name}", args=args)
        except NoReverseMatch:
            continue
    return ""


@register.filter
def dj_number(value):
    """1234567 -> "1,234,567"."""
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return value


@register.simple_tag
def djadmin_active_filters(cl):
    """The filters currently applied, as removable chips.

    Each entry is ``{"title", "display", "remove_url"}``.
    """
    if cl is None:
        return []
    chips = []
    params = getattr(cl, "params", {}) or {}
    for spec in getattr(cl, "filter_specs", []):
        expected = [str(p) for p in spec.expected_parameters()]
        if not any(p in params for p in expected):
            continue
        try:
            choices = list(spec.choices(cl))
        except Exception:
            choices = []
        # Index 0 is always the filter's "All" choice, which is selected while
        # the filter is idle — skip it and keep whatever else is selected.
        labels = [str(c["display"]) for i, c in enumerate(choices) if c.get("selected") and i]
        if not labels:
            labels = [_flatten(params[p]) for p in expected if p in params]
        chips.append(
            {
                "title": str(getattr(spec, "title", "")),
                "display": ", ".join(label for label in labels if label),
                "remove_url": cl.get_query_string(remove=expected),
            }
        )
    return chips


def _flatten(value):
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value)
    return str(value)


@register.filter(is_safe=True)
def dj_object_list(value, max_items=None):
    """Render nested deletion trees, truncated when the admin asks for it.

    Django 6.1 introduced ``truncated_unordered_list`` (and the
    ``delete_confirmation_max_display`` setting behind it). On older versions
    this falls back to the built-in ``unordered_list``, which renders the whole
    tree — the same behaviour those versions always had.
    """
    try:
        max_items = int(max_items)
    except (TypeError, ValueError):
        max_items = None  # the setting does not exist on this Django version
    try:
        from django.contrib.admin.templatetags.admin_filters import truncated_unordered_list
    except ImportError:
        from django.template.defaultfilters import unordered_list

        return unordered_list(value)
    return truncated_unordered_list(value, max_items)


@register.filter
def dj_ago(value):
    """Like ``timesince``, but says "just now" instead of "0 minutes"."""
    from django.utils.timesince import timesince
    from django.utils.translation import gettext

    if not value:
        return ""
    try:
        rendered = timesince(value)
    except (TypeError, ValueError):
        return ""
    if rendered.startswith("0 "):
        return gettext("just now")
    return gettext("%(age)s ago") % {"age": rendered}


@register.simple_tag(takes_context=True)
def dj_query(context, **kwargs):
    """Current query string with some parameters replaced.

    ``{% dj_query metric="sessions" %}`` keeps the selected date range while
    switching one value. Passing None drops a parameter.
    """
    request = context.get("request")
    params = request.GET.copy() if request is not None else QueryDict(mutable=True)
    for key, value in kwargs.items():
        if value is None:
            params.pop(key, None)
        else:
            params[key] = value
    encoded = params.urlencode()
    return f"?{encoded}" if encoded else ""


@register.filter
def dj_duration(value):
    """90 -> "1m 30s"; 3700 -> "1h 1m"; 0 -> "0s"."""
    try:
        seconds = int(value or 0)
    except (TypeError, ValueError):
        return value
    if seconds <= 0:
        return "0s"
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


@register.filter
def dj_percent(value):
    try:
        return f"{round(float(value))}%"
    except (TypeError, ValueError):
        return value


@register.simple_tag(takes_context=True)
def dj_change_form_actions(context):
    """Admin actions on a change form — a Django 6.1 feature.

    Renders Django's own template when it exists, and nothing at all on older
    versions, so one change_form.html serves every supported release.
    """
    if not context.get("action_form"):
        return ""
    from django.template import TemplateDoesNotExist
    from django.template.loader import render_to_string

    try:
        return mark_safe(render_to_string("admin/change_form_actions.html", context.flatten()))
    except TemplateDoesNotExist:
        return ""


# -- Date picker ---------------------------------------------------------


@register.simple_tag
def dj_static(path):
    """``{% static %}`` with a cache-busting stamp.

    djadmin ships its own CSS and JS, and browsers hold onto them hard. After
    an upgrade the templates are new on the very first request while the
    stylesheet can still be the old one, which shows up as a half-styled page
    — new markup, old rules — and looks like the release simply did not work.

    The stamp is the package version in production, and the file's modification
    time under ``DEBUG`` so an edit shows up on the next reload.
    """
    url = static(path)
    return "%s%sv=%s" % (url, "&" if "?" in url else "?", _asset_stamp(path))


def _asset_stamp(path):
    from django.conf import settings

    if settings.DEBUG:
        try:
            from django.contrib.staticfiles import finders

            found = finders.find(path)
            if found:
                return str(int(os.path.getmtime(found)))
        except Exception:
            pass
    return __version__


@register.simple_tag
def dj_first_day_of_week():
    """0 = Sunday … 6 = Saturday, matching Django's ``FIRST_DAY_OF_WEEK``.

    The picker needs it in the template because the JS has no access to the
    active locale's formats.
    """
    configured = get_config()["FIRST_DAY_OF_WEEK"]
    if configured is not None:
        return int(configured)
    from django.utils.formats import get_format

    try:
        return int(get_format("FIRST_DAY_OF_WEEK"))
    except (TypeError, ValueError):
        return 0


def _month_start(day):
    return day.replace(day=1)


def _next_month(day):
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1)


@register.simple_tag
def dj_date_filter(spec, choices):
    """Range shortcuts for a ``DateFieldListFilter``, or None for other filters.

    Django renders a date filter as five fixed links stacked down the sidebar
    (Any date / Today / Past 7 days / This month / This year).  djadmin renders
    the same filter as shortcut chips plus a real from/to range, so this returns
    query strings rather than markup: every chip stays a plain link and the
    common ranges keep working with JavaScript switched off.

    ``admin_list_filter`` renders this template with only ``title``, ``choices``
    and ``spec`` in context — no changelist — so the base URL is taken from the
    "Any date" choice, which is exactly the current query with every
    ``field__*`` parameter dropped.

    ``__gte`` / ``__lt`` are the two parameters ``DateFieldListFilter``
    expects; anything else raises ``IncorrectLookupParameters``.
    """
    from django.contrib.admin.filters import DateFieldListFilter

    if not isinstance(spec, DateFieldListFilter):
        return None
    choices = list(choices or [])
    if not choices:
        return None

    field = spec.field_path
    gte_param, lt_param = spec.lookup_kwarg_since, spec.lookup_kwarg_until
    base = choices[0]["query_string"] or "?"
    today = timezone.localdate()
    month = _month_start(today)
    prev_month = _month_start(month - timedelta(days=1))
    ranges = [
        (_("Today"), today, today + timedelta(days=1)),
        (_("Yesterday"), today - timedelta(days=1), today),
        (_("Last 7 days"), today - timedelta(days=6), today + timedelta(days=1)),
        (_("Last 30 days"), today - timedelta(days=29), today + timedelta(days=1)),
        (_("This month"), month, _next_month(month)),
        (_("Last month"), prev_month, month),
        (
            _("This year"),
            today.replace(month=1, day=1),
            today.replace(year=today.year + 1, month=1, day=1),
        ),
    ]

    current = dict(getattr(spec, "date_params", {}) or {})
    since = current.get(gte_param, "")
    until = current.get(lt_param, "")

    # A bare "2026-06-05" against a DateTimeField is a naive datetime, which
    # Django warns about and resolves in the wrong zone. Stamping the server's
    # offset on the bound keeps the boundary where the user drew it. JavaScript
    # builds the same string for the custom range from data-tz-offset below.
    offset = _utc_offset() if isinstance(spec.field, models.DateTimeField) else ""

    shortcuts = []
    for label, start, stop in ranges:
        params = {gte_param: _bound(start, offset), lt_param: _bound(stop, offset)}
        shortcuts.append(
            {
                "label": label,
                "url": _extend(base, params),
                "selected": current == params,
            }
        )
    # A nullable date field also gets Django's "No date" / "Has date" links,
    # which are the last two choices and have nothing to do with a range.
    if getattr(spec.field, "null", False) and len(choices) >= 2:
        shortcuts.extend(
            {"label": choice["display"], "url": choice["query_string"], "selected": choice["selected"]}
            for choice in choices[-2:]
        )

    return {
        "field": field,
        "gte_param": gte_param,
        "lt_param": lt_param,
        "tz_offset": offset,
        "since": since[:10],
        # ``__lt`` is exclusive. The visible field shows the last day the user
        # picked; the hidden one carries the bound the queryset actually wants.
        "until": _inclusive(until),
        "until_raw": until,
        "active": bool(current),
        "shortcuts": shortcuts,
        "reset_url": base,
        # Everything the base URL already carries, so the custom-range form can
        # rebuild it without dropping the other filters.
        "carry": _query_pairs(base),
    }


def _bound(day, offset):
    return f"{day.isoformat()}T00:00:00{offset}" if offset else day.isoformat()


def _utc_offset():
    """The active timezone's offset as "+05:45", or "" when USE_TZ is off."""
    now = timezone.localtime() if timezone.is_aware(timezone.now()) else None
    return now.isoformat()[-6:] if now else ""


def _extend(base, params):
    """Append parameters to a query string that may or may not have any yet."""
    query = QueryDict(base.lstrip("?"), mutable=True)
    for key, value in params.items():
        query[key] = value
    return "?" + query.urlencode()


def _query_pairs(base):
    query = QueryDict(base.lstrip("?"))
    return [{"name": key, "value": value} for key in query for value in query.getlist(key)]


def _inclusive(value):
    """Turn an exclusive ``__lt`` bound back into the day the user picked."""
    from django.utils.dateparse import parse_date

    day = parse_date(value[:10]) if value else None
    return (day - timedelta(days=1)).isoformat() if day else ""


# -- Change history ------------------------------------------------------


@register.simple_tag(takes_context=True)
def dj_object_history(context, limit=None):
    """This object's ``LogEntry`` rows, for the change page's history rail.

    Returns None when there is nothing to show — no object (an add form), the
    panel switched off, or a project running without ``django.contrib.admin``'s
    log table.  The separate history page is untouched either way.
    """
    obj = context.get("original")
    if obj is None or getattr(obj, "pk", None) is None:
        return None
    limit = get_config()["HISTORY_PANEL"] if limit is None else limit
    if not limit:
        return None

    try:
        from django.contrib.admin.models import LogEntry
        from django.contrib.contenttypes.models import ContentType

        content_type = ContentType.objects.get_for_model(obj, for_concrete_model=False)
        entries = LogEntry.objects.filter(
            object_id=str(obj.pk), content_type=content_type
        ).select_related("user")
        # One extra row answers "is there more?" without a second COUNT query.
        rows = list(entries.order_by("-action_time")[: limit + 1])
    except Exception:  # unmigrated, swapped-out or absent log table
        return None

    return {
        "entries": [
            {
                "message": row.get_change_message(),
                "user": row.user,
                "time": row.action_time,
                "kind": "added" if row.is_addition() else ("deleted" if row.is_deletion() else "changed"),
            }
            for row in rows[:limit]
        ],
        "has_more": len(rows) > limit,
        "limit": limit,
    }
