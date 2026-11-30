"""Phone-style "swipe to close" for full-panel shell sheets (the quick menu,
the app grid), and replaying their open animation on every open.

A vertical drag that starts anywhere on the sheet closes it, like a phone's
notification shade (swipe up) or app drawer (swipe down), but only once the
sheet's list cannot scroll further that way: until then the finger scrolls
the list as before. Sideways drags (notification cards, sliders) and taps are
never taken. The sheet moves with the finger (a snapshot translation of a
SheetBox: the layout does not change) and fades a little. Letting go past
CLOSE_TRAVEL_PX, or flicking at FLICK_PX_PER_MS or faster, closes it; short
of that it eases back to its place in SETTLE_MS.

The pure rules (decide, closes, fade, settle_offset) are kept free of GTK.
"""

from gi.repository import GLib, Graphene, Gtk

DECIDE_PX = 12.0  # how far a finger moves before its direction counts
CLOSE_TRAVEL_PX = 80.0  # a release this far along the closing direction closes
FLICK_PX_PER_MS = 0.8  # a release this fast in the closing direction closes
FLICK_MIN_PX = 24.0  # ... once the finger has moved at least this far
FADE_TRAVEL_PX = 600.0  # the travel at which the fade reaches its floor
FADE_FLOOR = 0.6  # the sheet's opacity at the end of the fade
SETTLE_MS = 160  # the ease back to rest after a swipe that did not close
EDGE_SLACK_PX = 1.0  # rounding slack when asking "is the list at its end"
US_PER_MS = 1000.0

UP = -1  # the finger moves up to close (the quick menu)
DOWN = 1  # the finger moves down to close (the app grid)


def decide(dx, dy, direction, at_edge):
    """None (not yet), 'claim' (a closing swipe) or 'deny' (leave it alone)."""
    if (dx * dx + dy * dy) ** 0.5 < DECIDE_PX:
        return None
    if abs(dy) <= abs(dx) or dy * direction <= 0:
        return "deny"
    return "claim" if at_edge else "deny"


def travel(dy, direction):
    """The distance moved in the closing direction (never negative)."""
    return max(0.0, dy * direction)


def closes(dy, direction, speed=0.0):
    """speed: px/ms, positive in the closing direction."""
    moved = travel(dy, direction)
    return moved >= CLOSE_TRAVEL_PX or (moved >= FLICK_MIN_PX and speed >= FLICK_PX_PER_MS)


def fade(dy, direction):
    t = min(1.0, travel(dy, direction) / FADE_TRAVEL_PX)
    return 1.0 - (1.0 - FADE_FLOOR) * t


def settle_offset(start, elapsed_ms):
    """The offset `elapsed_ms` into the ease back from `start` to 0 (a cubic
    ease-out: fast at first, like a released sheet)."""
    t = min(1.0, max(0.0, elapsed_ms / SETTLE_MS))
    return start * (1.0 - t) ** 3


def scroll_at_edge(scroll, direction):
    """True when `scroll` (a Gtk.ScrolledWindow, or None) cannot move its
    content any further the way a closing swipe would push it: the bottom
    for a swipe up, the top for a swipe down."""
    if scroll is None:
        return True
    adj = scroll.get_vadjustment()
    if direction == UP:
        return adj.get_value() >= adj.get_upper() - adj.get_page_size() - EDGE_SLACK_PX
    return adj.get_value() <= adj.get_lower() + EDGE_SLACK_PX


class SheetBox(Gtk.Box):
    """A Gtk.Box whose picture can be moved vertically (`set_offset`)
    without a relayout, the way widgets.Swipeable moves a card."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.offset = 0.0
        self._settle = None

    def set_offset(self, offset):
        self.offset = offset
        self.queue_draw()

    def reset(self):
        """Back to rest at once (the sheet was closed or reopened)."""
        self._stop_settle()
        self.set_opacity(1.0)
        self.set_offset(0.0)

    def settle(self):
        """Eases the picture back to rest (a swipe that did not close)."""
        self._stop_settle()
        start, t0 = self.offset, GLib.get_monotonic_time()

        def tick(_widget, _clock):
            elapsed = (GLib.get_monotonic_time() - t0) / US_PER_MS
            self.set_offset(settle_offset(start, elapsed))
            self.set_opacity(1.0 - (1.0 - self.get_opacity()) * 0.5)
            if elapsed >= SETTLE_MS:
                self._settle = None
                self.set_opacity(1.0)
                return GLib.SOURCE_REMOVE
            return GLib.SOURCE_CONTINUE

        self._settle = self.add_tick_callback(tick)

    def _stop_settle(self):
        if self._settle is not None:
            self.remove_tick_callback(self._settle)
            self._settle = None

    def do_snapshot(self, snapshot):
        if self.offset:
            snapshot.save()
            snapshot.translate(Graphene.Point().init(0.0, self.offset))
            Gtk.Box.do_snapshot(self, snapshot)
            snapshot.restore()
        else:
            Gtk.Box.do_snapshot(self, snapshot)


def install(sheet, direction, scroll_for, on_close):
    """Swipe-to-close on `sheet` (a SheetBox). scroll_for(): the list now
    shown (or None); on_close(): closes the sheet (its own exit animation
    then runs from where the finger left the picture)."""
    drag = Gtk.GestureDrag()
    drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    state = {"decision": None, "edge": True, "last": (0, 0.0), "speed": 0.0}

    def begin(_gesture, _x, _y):
        state.update(decision=None, speed=0.0, last=(GLib.get_monotonic_time(), 0.0))
        state["edge"] = scroll_at_edge(scroll_for(), direction)

    def update(gesture, dx, dy):
        if state["decision"] is None:
            state["decision"] = decide(dx, dy, direction, state["edge"])
            if state["decision"] == "claim":
                gesture.set_state(Gtk.EventSequenceState.CLAIMED)
            elif state["decision"] == "deny":
                gesture.set_state(Gtk.EventSequenceState.DENIED)
        if state["decision"] != "claim":
            return
        now = GLib.get_monotonic_time()
        t_last, dy_last = state["last"]
        elapsed_ms = (now - t_last) / US_PER_MS
        if elapsed_ms > 0:
            state["speed"] = (dy - dy_last) * direction / elapsed_ms
        state["last"] = (now, dy)
        sheet.set_offset(travel(dy, direction) * direction)
        sheet.set_opacity(fade(dy, direction))

    def end(_gesture, _dx, dy):
        claimed, state["decision"] = state["decision"] == "claim", None
        if not claimed:
            return
        if closes(dy, direction, state["speed"]):
            on_close()
        else:
            sheet.settle()

    def cancel(_gesture, _sequence):
        if state["decision"] == "claim":
            sheet.settle()
        state["decision"] = None

    drag.connect("drag-begin", begin)
    drag.connect("drag-update", update)
    drag.connect("drag-end", end)
    drag.connect("cancel", cancel)
    sheet.add_controller(drag)
    return drag


def replay_animation(widget, css_class, duration_ms):
    """Plays the CSS animation bound to `css_class` again: GTK does not
    restart an animation when a hidden layer surface is shown again, so the
    class goes on just before the window is presented (the animation starts
    with its first frame) and comes off once it has run, ready for the next
    open."""
    widget.set_opacity(1.0)
    widget.add_css_class(css_class)

    def off():
        widget.remove_css_class(css_class)
        return False

    GLib.timeout_add(duration_ms, off)
