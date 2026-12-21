#!/usr/bin/env python3
"""
Captures full-page screenshots of the running NEXORA site with WebKitGTK (used because Chromium
cannot be downloaded in the build sandbox). Usage (inside xvfb):  xvfb-run -a python3 screenshot.py jobs.json
jobs.json: [{"url": "...", "out": "x.png", "width": 1280, "cookie": "<nexora_session value>|null", "wait": 1500}]
"""
import sys, json, gi
gi.require_version("Gtk", "3.0"); gi.require_version("WebKit2", "4.1"); gi.require_version("Soup", "3.0")
from gi.repository import Gtk, GLib, WebKit2, Soup

jobs = json.load(open(sys.argv[1]))

def run_job(i):
    if i >= len(jobs):
        Gtk.main_quit(); return
    j = jobs[i]
    win = Gtk.OffscreenWindow(); win.set_default_size(j.get("width", 1280), 900)
    ctx = WebKit2.WebContext.new_ephemeral(); cm = ctx.get_cookie_manager()   # fresh cookie jar per shot
    view = WebKit2.WebView.new_with_context(ctx)
    settings = view.get_settings(); settings.set_enable_javascript(True); settings.set_property("enable-write-console-messages-to-stdout", False)
    win.add(view); win.show_all(); win.set_size_request(j.get("width", 1280), 900)

    def start_load():
        view.load_uri(j["url"])
    def after_cookie(*_):
        start_load()
    if j.get("cookie"):
        host = j["url"].split("/")[2].split(":")[0]
        c = Soup.Cookie.new("nexora_session", j["cookie"], host, "/", 3600)
        c.set_http_only(True)
        cm.add_cookie(c, None, lambda m, r: start_load())
    else:
        start_load()

    def snap():
        def done(v, res):
            try:
                surf = v.get_snapshot_finish(res); surf.write_to_png(j["out"]); print("saved", j["out"], surf.get_width(), "x", surf.get_height(), flush=True)
            except Exception as e:
                print("FAILED", j["out"], e, flush=True)
            win.destroy(); GLib.idle_add(run_job, i + 1)
        view.get_snapshot(WebKit2.SnapshotRegion.FULL_DOCUMENT, WebKit2.SnapshotOptions.NONE, None, done)
        return False

    def on_load(v, ev):
        if ev == WebKit2.LoadEvent.FINISHED:
            # lazy images below the fold are never "scrolled into view" off-screen: load them eagerly
            v.run_javascript("document.querySelectorAll('img[loading=lazy]').forEach(i=>{i.loading='eager'; i.src=i.src;})", None, None)
            GLib.timeout_add(j.get("wait", 1500) + 800, snap)
    view.connect("load-changed", on_load)
    return False

GLib.idle_add(run_job, 0)
Gtk.main()
