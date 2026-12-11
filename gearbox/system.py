"""What Gearbox asks of the system: the root helper (through pkexec), systemd unit state, the keyboard backlight and
Wi-Fi (over D-Bus)."""
import os

import gi

gi.require_version("Gio", "2.0")
gi.require_version("NM", "1.0")
from gi.repository import Gio, GLib, NM  # noqa: E402

from .i18n import _  # noqa: E402

HELPER = "/usr/local/libexec/gearbox-helper"
PKEXEC = "/usr/bin/pkexec"
# pkexec's own exit codes: the password prompt was dismissed, or authorization failed.
CANCELLED = 126
NOT_AUTHORIZED = 127

NO_HELPER = _("Gearbox's helper isn't installed yet, so this can't be changed.")


def helper_installed():
    return os.access(HELPER, os.X_OK)


def problem(status, message):
    """What to tell the user after a helper run, or None: nothing went wrong, or the password prompt was dismissed."""
    if status == NOT_AUTHORIZED:
        return _("Not changed: the password wasn't accepted.")
    if status not in (0, CANCELLED):
        return _("Couldn't change it: {error}").format(error=message or status)
    return None


def run_helper(args, on_done):
    """Runs the root helper through pkexec, which asks for the password (polkit remembers it for a few minutes).
    Calls on_done(exit_status, message) when it ends; message is the helper's explanation when it refused."""
    try:
        process = Gio.Subprocess.new([PKEXEC, HELPER, *args],
                                     Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_PIPE)
    except GLib.Error as error:
        on_done(-1, error.message)
        return

    def finished(proc, result):
        try:
            _ok, _out, err = proc.communicate_utf8_finish(result)
        except GLib.Error as error:
            on_done(-1, error.message)
            return
        on_done(proc.get_exit_status(), (err or "").strip())

    process.communicate_utf8_async(None, None, finished)


def _escape(name):
    # systemd's object path escaping: every character outside [A-Za-z0-9] becomes _xx (hex).
    return "".join(c if c.isascii() and c.isalnum() else f"_{ord(c):02x}" for c in name)


def unit_active(name):
    """True or False for a systemd unit's state, None when systemd can't be asked."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        reply = bus.call_sync(
            "org.freedesktop.systemd1", "/org/freedesktop/systemd1/unit/" + _escape(name),
            "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", ("org.freedesktop.systemd1.Unit", "ActiveState")),
            GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 1000, None)
    except GLib.Error:
        return None
    return reply.unpack()[0] == "active"


class Backlight:
    """The keyboard backlight through UPower, which needs no root."""

    def __init__(self):
        self._proxy = Gio.DBusProxy.new_for_bus_sync(
            Gio.BusType.SYSTEM,
            Gio.DBusProxyFlags.DO_NOT_LOAD_PROPERTIES | Gio.DBusProxyFlags.DO_NOT_CONNECT_SIGNALS,
            None, "org.freedesktop.UPower", "/org/freedesktop/UPower/KbdBacklight",
            "org.freedesktop.UPower.KbdBacklight", None)

    def set(self, level, on_error):
        def done(proxy, result):
            try:
                proxy.call_finish(result)
            except GLib.Error as error:
                on_error(error.message)

        self._proxy.call("SetBrightness", GLib.Variant("(i)", (level,)), Gio.DBusCallFlags.NONE, -1, None, done)


class Wifi:
    """Saved NetworkManager connections: which are up, and switching to one. NetworkManager lets the logged-in
    user bring up saved connections, so this needs no root."""

    def __init__(self):
        self._client = NM.Client.new(None)

    def saved(self, name):
        return self._client.get_connection_by_id(name) is not None

    def active(self):
        return {connection.get_id() for connection in self._client.get_active_connections()}

    def bring_up(self, name, on_done):
        """Calls on_done(error) once the connection is up (error None) or has failed (error text)."""
        def started(client, result):
            try:
                active = client.activate_connection_finish(result)
            except GLib.Error as error:
                on_done(error.message)
                return
            self._wait(active, on_done)

        self._client.activate_connection_async(
            self._client.get_connection_by_id(name), None, None, None, started)

    @staticmethod
    def _wait(active, on_done):
        # Activation only starts here; like `nmcli connection up`, report when it has finished either way.
        def check(*_args):
            state = active.get_state()
            if state == NM.ActiveConnectionState.ACTIVATED:
                active.disconnect(handler)
                on_done(None)
            elif state == NM.ActiveConnectionState.DEACTIVATED:
                active.disconnect(handler)
                on_done(active.get_state_reason().value_nick)

        handler = active.connect("state-changed", check)
        check()
