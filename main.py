#!/usr/bin/env python3
"""Tungsm Tool - desktop GUI for phone servicing.

Modes:
  * MTP      - read device info over Windows Portable Devices (Windows only)
  * ADB      - read device info over Android Debug Bridge
  * Fastboot - read device info in bootloader/fastboot mode
  * FRP      - erase Factory Reset Protection in ADB mode

adb/fastboot are taken from a bundled ./platform-tools folder when present,
otherwise from PATH.
"""
import datetime
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

from tungsm import __version__
from tungsm import adbmode, fastbootmode, mtpmode

_DONE = object()  # sentinel pushed to the queue when a worker finishes


class TungsmApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Tungsm Tool v%s" % __version__)
        self.geometry("820x560")
        self.minsize(720, 480)
        self._q = queue.Queue()
        self._busy = False
        self._build_ui()
        self.after(100, self._drain_queue)

    # --- UI --------------------------------------------------------------
    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.configure("Danger.TButton", foreground="#b00020")
        except Exception:
            pass

        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="Tungsm Tool",
                  font=("Segoe UI", 15, "bold")).pack(side="left")
        ttk.Label(top, text="MTP / ADB / Fastboot / FRP",
                  foreground="#666").pack(side="left", padx=12)

        self._buttons = []
        btns = ttk.Frame(self, padding=(10, 0))
        btns.pack(fill="x")
        self._mk_btn(btns, "Read Info (MTP)", self.on_mtp)
        self._mk_btn(btns, "Read Info (ADB)", self.on_adb)
        self._mk_btn(btns, "Read Info (Fastboot)", self.on_fastboot)
        self._mk_btn(btns, "Erase FRP (ADB)", self.on_frp,
                     style="Danger.TButton")

        util = ttk.Frame(self, padding=(10, 6))
        util.pack(fill="x")
        self._mk_btn(util, "Check Devices", self.on_check)
        self._mk_btn(util, "Clear Log", self.on_clear)

        body = ttk.Frame(self, padding=10)
        body.pack(fill="both", expand=True)
        self.log = scrolledtext.ScrolledText(body, wrap="word",
                                              font=("Consolas", 10))
        self.log.pack(fill="both", expand=True)
        self.log.configure(state="disabled")

        self.status = tk.StringVar(value="Ready.")
        bar = ttk.Frame(self, padding=(10, 4))
        bar.pack(fill="x")
        ttk.Label(bar, textvariable=self.status).pack(side="left")
        self.pb = ttk.Progressbar(bar, mode="indeterminate", length=140)
        self.pb.pack(side="right")

        self._println("Tungsm Tool v%s ready." % __version__)
        self._println("adb:      %s" % _safe(adbmode.adb_path))
        self._println("fastboot: %s" % _safe(fastbootmode.fastboot_path))
        self._println("")

    def _mk_btn(self, parent, text, cmd, style=None):
        kw = {"text": text, "command": cmd}
        if style:
            kw["style"] = style
        b = ttk.Button(parent, **kw)
        b.pack(side="left", padx=4, pady=4)
        self._buttons.append(b)
        return b

    # --- logging / queue -------------------------------------------------
    def _println(self, text=""):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        lines = str(text).splitlines() or [""]
        for line in lines:
            self.log.insert("end", "[%s] %s\n" % (ts, line) if line else "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _emit(self, text):
        self._q.put(text)

    def _drain_queue(self):
        try:
            while True:
                item = self._q.get_nowait()
                if item is _DONE:
                    self._finish()
                elif callable(item):
                    item()
                else:
                    self._println(item)
        except queue.Empty:
            pass
        self.after(100, self._drain_queue)

    # --- task runner -----------------------------------------------------
    def _run(self, label, fn):
        if self._busy:
            messagebox.showinfo("Busy", "Another operation is running.")
            return
        self._busy = True
        self._set_buttons(False)
        self.status.set(label + "...")
        self.pb.start(12)

        def worker():
            try:
                fn()
            except Exception as exc:
                self._q.put("ERROR: %s" % exc)
            finally:
                self._q.put(_DONE)

        threading.Thread(target=worker, daemon=True).start()

    def _finish(self):
        self._busy = False
        self._set_buttons(True)
        self.pb.stop()
        self.status.set("Ready.")

    def _set_buttons(self, enabled):
        state = "normal" if enabled else "disabled"
        for b in self._buttons:
            b.configure(state=state)

    # --- actions ---------------------------------------------------------
    def on_clear(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def on_check(self):
        def task():
            adb_devs = adbmode.list_devices()
            fb_devs = fastbootmode.list_devices()
            self._emit("ADB devices:")
            self._emit("  " + ("\n  ".join("%s (%s)" % d for d in adb_devs)
                               if adb_devs else "(none)"))
            self._emit("Fastboot devices:")
            self._emit("  " + ("\n  ".join(fb_devs) if fb_devs else "(none)"))
            self._emit("")
        self._run("Checking devices", task)

    def on_mtp(self):
        self._run("Reading MTP info",
                  lambda: (self._emit(mtpmode.read_info()), self._emit("")))

    def on_adb(self):
        self._run("Reading ADB info",
                  lambda: (self._emit(adbmode.read_info()), self._emit("")))

    def on_fastboot(self):
        self._run("Reading Fastboot info",
                  lambda: (self._emit(fastbootmode.read_info()),
                           self._emit("")))

    def on_frp(self):
        if self._busy:
            messagebox.showinfo("Busy", "Another operation is running.")
            return
        self._busy = True
        self._set_buttons(False)
        self.status.set("Checking devices...")
        self.pb.start(12)

        def discover():
            try:
                authorized = [s for s, st in adbmode.list_devices()
                              if st == "device"]
                self._q.put(lambda: self._frp_confirm(authorized))
            except Exception as exc:
                self._q.put(lambda e=exc: self._frp_confirm(e))

        threading.Thread(target=discover, daemon=True).start()

    def _frp_confirm(self, authorized):
        # Runs on the Tk main thread (via the queue), after discovery finished
        # off-thread so the window never froze during `adb devices`.
        self._finish()
        if isinstance(authorized, Exception):
            messagebox.showerror(
                "Erase FRP (ADB mode)",
                "Could not list ADB devices:\n%s" % authorized)
            return
        if not authorized:
            messagebox.showwarning(
                "Erase FRP (ADB mode)",
                "No authorized ADB device.\nEnable USB debugging and accept "
                "the prompt on the phone, then try again.")
            return
        if len(authorized) > 1:
            messagebox.showwarning(
                "Erase FRP (ADB mode)",
                "Multiple ADB devices are connected:\n\n  %s\n\nConnect "
                "only the phone you want to erase, then try again."
                % "\n  ".join(authorized))
            return
        serial = authorized[0]
        if not messagebox.askyesno(
            "Erase FRP (ADB mode)",
            "This removes Factory Reset Protection state on this device:\n\n"
            "  %s\n\nUSB debugging must be enabled and authorized.\nOnly "
            "use on devices you own or are authorized to service.\n\n"
            "Continue?" % serial,
        ):
            return
        self._run("Erasing FRP (ADB)",
                  lambda: (adbmode.erase_frp(serial=serial, log=self._emit),
                           self._emit("")))

def _safe(fn):
    try:
        return fn()
    except Exception as exc:
        return "? (%s)" % exc


def main():
    TungsmApp().mainloop()


if __name__ == "__main__":
    main()
