"""Hand date and time fields over to djadmin's own picker.

Django's admin decorates every ``.vDateField`` / ``.vTimeField`` with
``calendar.js`` and ``DateTimeShortcuts.js``: a "Today" link, a "Now" link, two
icon buttons, a timezone note, and a popup calendar — roughly 250px of vertical
space for one datetime.  djadmin renders the same field as a single row with one
popover, so those two scripts are removed from the widgets' media and
``djadmin/js/datepicker.js`` (loaded on every admin page) takes over.

Set ``DJADMIN = {"DATE_PICKER": False}`` to keep Django's calendar instead.
"""

from django.forms.widgets import Media

#: Admin widget classes whose ``Media`` pulls in Django's calendar scripts.
#: The list spans Django 4.2 → 6.1: the ``Base*`` classes only exist from 6.0,
#: and before that the media lived on ``AdminDateWidget`` / ``AdminTimeWidget``.
WIDGET_NAMES = (
    "BaseAdminDateWidget",
    "AdminDateWidget",
    "BaseAdminTimeWidget",
    "AdminTimeWidget",
    "AdminSplitDateTime",
)

_EMPTY = Media()


def _empty_media(self):
    return _EMPTY


def patch_admin_widgets():
    """Strip Django's calendar scripts from the admin date/time widgets.

    ``media`` is a property installed by ``MediaDefiningClass`` on *every*
    widget class, so each subclass has to be patched by name — inheriting from
    a patched base is not enough.
    """
    from django.contrib.admin import widgets

    for name in WIDGET_NAMES:
        widget = getattr(widgets, name, None)
        if widget is not None:
            widget.media = property(_empty_media)
