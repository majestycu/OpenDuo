"""The launch splash: instant feedback when an app is started from the home
screen, the app grid or the dock, as on a phone. The app's icon grows on a
plain sheet the moment it is tapped, and the sheet fades away as soon as
duo-wc reports a window in front on that panel (`window_front`: the new
window, or a running app that came forward). An app that never shows a
window there is covered for at most TIMEOUT_MS; a tap on the sheet takes it
away at once.

A wlr-layer-shell surface on the top layer of one panel, below the status
bar (it keeps the bar's exclusive zone), taking no keyboard.
"""

from gi.repository import Gio, GLib, Gtk
from gi.repository import Gtk4LayerShell as LayerShell

from . import swipeclose

ICON_PX = 112
OPEN_MS = 220  # style.css .duo-splash.opening
CLOSE_MS = 140  # style.css .duo-splash.closing
TIMEOUT_MS = 8000  # longest a window may take before the sheet gives up
DESKTOP_SUFFIX = ".desktop"


def app_icon(desktop_id):
    """The Gio.Icon of a desktop id ("org.gnome.Calculator" or with its
    ".desktop"), or None when there is no such app or it has no icon."""
    if not desktop_id:
        return None
    name = desktop_id if desktop_id.endswith(DESKTOP_SUFFIX) else desktop_id + DESKTOP_SUFFIX
    try:
        info = Gio.DesktopAppInfo.new(name)
    except TypeError:
        info = None
    return info.get_icon() if info is not None else None


class LaunchSplash(Gtk.Window):
    def __init__(self, application, monitor):
        super().__init__(application=application)
        self.monitor = monitor
        self.add_css_class("duo-splash")
        self.set_decorated(False)
        LayerShell.init_for_window(self)
        LayerShell.set_namespace(self, "duo-splash")
        LayerShell.set_layer(self, LayerShell.Layer.TOP)
        LayerShell.set_monitor(self, monitor)
        for edge in (
            LayerShell.Edge.TOP,
            LayerShell.Edge.BOTTOM,
            LayerShell.Edge.LEFT,
            LayerShell.Edge.RIGHT,
        ):
            LayerShell.set_anchor(self, edge, True)
        LayerShell.set_keyboard_mode(self, LayerShell.KeyboardMode.NONE)

        self.image = Gtk.Image()
        self.image.set_pixel_size(ICON_PX)
        self.image.add_css_class("splash-icon")
        self.image.set_halign(Gtk.Align.CENTER)
        self.image.set_valign(Gtk.Align.CENTER)
        self.image.set_vexpand(True)
        self.set_child(self.image)

        tap = Gtk.GestureClick()
        tap.connect("released", lambda *_a: self.dismiss())
        self.add_controller(tap)
        self._timeout = None
        self._closing = None

    def show_for(self, icon):
        """Covers the panel with `icon` growing in; replaces a splash still up."""
        self._cancel_timers()
        self.remove_css_class("closing")
        self.image.set_from_gicon(icon)
        swipeclose.replay_animation(self, "opening", OPEN_MS)
        self.present()
        self._timeout = GLib.timeout_add(TIMEOUT_MS, self._timed_out)

    def dismiss(self):
        """Fades away (CSS), then goes; nothing when it is not shown."""
        if not self.get_visible() or self._closing is not None:
            return
        self._cancel_timers()
        self.add_css_class("closing")
        self._closing = GLib.timeout_add(CLOSE_MS, self._closed)

    def _timed_out(self):
        self._timeout = None
        self.dismiss()
        return False

    def _closed(self):
        self._closing = None
        self.remove_css_class("closing")
        self.set_visible(False)
        return False

    def _cancel_timers(self):
        for attr in ("_timeout", "_closing"):
            source = getattr(self, attr)
            if source is not None:
                GLib.source_remove(source)
                setattr(self, attr, None)
