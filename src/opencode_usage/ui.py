"""macOS menu bar UI (NSStatusItem + NSPopover + WKWebView)."""
from __future__ import annotations

import sys
import threading
from datetime import datetime, timezone

from .api import Bundle, collect
from .config import Config, normalize_plan, save_config
from .render import render_html, render_loading_html, render_settings_html
from .usage import RANGE_KEYS, render_status_title

POPOVER_WIDTH = 440
POPOVER_HEIGHT = 680


def run_gui(cfg: Config) -> int:
    import objc
    from AppKit import (
        NSApplication,
        NSApplicationActivationPolicyAccessory,
        NSAttributedString,
        NSFont,
        NSFontAttributeName,
        NSMakeRect,
        NSMakeSize,
        NSMinYEdge,
        NSPopover,
        NSPopoverBehaviorTransient,
        NSStatusBar,
        NSURL,
        NSVariableStatusItemLength,
        NSViewController,
        NSWorkspace,
    )
    from Foundation import NSObject, NSOperationQueue, NSTimer
    from WebKit import WKWebView, WKWebViewConfiguration

    class ScriptMessageHandler(NSObject):
        def initWithController_(self, controller):
            self = objc.super(ScriptMessageHandler, self).init()
            if self is None:
                return None
            self._controller = controller
            return self

        def userContentController_didReceiveScriptMessage_(self, controller, message):
            try:
                body = message.body()
                if body is not None and hasattr(body, "items"):
                    self._controller.handle_message({str(k): v for k, v in body.items()})
            except Exception:
                pass

    class AppController(NSObject):
        def initWithConfig_(self, config):
            self = objc.super(AppController, self).init()
            if self is None:
                return None
            self._cfg = config
            self._bundle: Bundle | None = None
            self._range_key = "today"
            self._view = "main"
            self._settings_error = ""
            self._fetching = False
            self._epoch = 0
            self._timer = None
            self._handler = ScriptMessageHandler.alloc().initWithController_(self)
            self._setup_status_item()
            self._setup_popover()
            self._schedule_timer()
            self._set_title("Usage ⚠" if not config.api_key else "Usage …")
            self.refresh_async()
            return self

        def _setup_status_item(self):
            self._status_item = NSStatusBar.systemStatusBar().statusItemWithLength_(
                NSVariableStatusItemLength
            )
            button = self._status_item.button()
            button.setTitle_("Usage …")
            button.setToolTip_("OpenCode usage")
            button.setTarget_(self)
            button.setAction_(objc.selector(self.togglePopover_, signature=b"v@:@"))
            self._button = button

        def _setup_popover(self):
            popover = NSPopover.alloc().init()
            popover.setBehavior_(NSPopoverBehaviorTransient)
            config = WKWebViewConfiguration.alloc().init()
            config.userContentController().addScriptMessageHandler_name_(self._handler, "app")
            webview = WKWebView.alloc().initWithFrame_configuration_(
                NSMakeRect(0, 0, POPOVER_WIDTH, POPOVER_HEIGHT), config
            )
            view_controller = NSViewController.alloc().init()
            view_controller.setView_(webview)
            popover.setContentViewController_(view_controller)
            popover.setContentSize_(NSMakeSize(POPOVER_WIDTH, POPOVER_HEIGHT))
            self._popover = popover
            self._webview = webview

        def _schedule_timer(self):
            if self._timer is not None:
                try:
                    self._timer.invalidate()
                except Exception:
                    pass
            self._timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                float(self._cfg.refresh_seconds),
                self,
                objc.selector(self.timerFired_, signature=b"v@:@"),
                None,
                True,
            )

        def _set_title(self, text: str):
            try:
                attrs = {NSFontAttributeName: NSFont.menuBarFontOfSize_(0.0)}
                attributed = NSAttributedString.alloc().initWithString_attributes_(text, attrs)
                self._button.setAttributedTitle_(attributed)
            except Exception:
                self._button.setTitle_(text)

        def _load_html(self):
            if self._view == "settings" or (not self._cfg.api_key and self._view == "main"):
                markup = render_settings_html(self._cfg, self._settings_error)
            elif self._bundle is None:
                markup = render_loading_html()
            else:
                markup = render_html(self._bundle, self._range_key)
            self._webview.loadHTMLString_baseURL_(markup, None)

        def togglePopover_(self, sender):
            try:
                if self._popover.isShown():
                    self._popover.performClose_(None)
                    return
                self._load_html()
                button = self._button
                self._popover.showRelativeToRect_ofView_preferredEdge_(
                    button.bounds(), button, NSMinYEdge
                )
            except Exception as exc:
                print(f"popover error: {exc}", file=sys.stderr)

        def timerFired_(self, timer):
            self.refresh_async()

        def handle_message(self, message):
            action = message.get("action")
            if action == "range":
                value = str(message.get("value") or "")
                if value in RANGE_KEYS:
                    self._range_key = value
                    if self._bundle is not None and self._popover.isShown():
                        self._load_html()
            elif action == "view":
                value = str(message.get("value") or "")
                if value in ("main", "settings"):
                    self._view = value
                    self._settings_error = ""
                    if self._popover.isShown():
                        self._load_html()
            elif action == "save_settings":
                self._save_settings(message)
            elif action == "refresh":
                self.refresh_async()
            elif action == "open":
                url = str(message.get("url") or "")
                if url.startswith("https://opencode.ai/"):
                    NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(url))
            elif action == "quit":
                NSApplication.sharedApplication().terminate_(None)

        def _save_settings(self, message):
            raw_key = str(message.get("api_key") or "").strip()
            key = raw_key or self._cfg.api_key
            if not key:
                self._settings_error = "API key is required."
                self._view = "settings"
                if self._popover.isShown():
                    self._load_html()
                return
            plan = normalize_plan(str(message.get("plan") or ""), self._cfg.plan) or self._cfg.plan
            try:
                refresh = int(float(str(message.get("refresh_seconds") or "").strip() or "60"))
            except (TypeError, ValueError):
                self._settings_error = "Refresh interval must be a number of seconds (minimum 15)."
                self._view = "settings"
                if self._popover.isShown():
                    self._load_html()
                return
            refresh = max(15, refresh)
            new_cfg = Config(
                api_key=key,
                plan=plan,
                refresh_seconds=refresh,
                config_path=self._cfg.config_path,
            )
            try:
                save_config(new_cfg)
            except OSError as exc:
                self._settings_error = f"Could not save settings: {exc}"
                self._view = "settings"
                if self._popover.isShown():
                    self._load_html()
                return
            self._cfg = new_cfg
            self._settings_error = ""
            self._view = "main"
            self._bundle = None
            self._epoch += 1  # invalidate any in-flight fetch
            self._fetching = False
            self._schedule_timer()
            if self._popover.isShown():
                self._load_html()
            self.refresh_async()

        def refresh_async(self):
            if self._fetching:
                return
            self._fetching = True
            self._epoch += 1
            epoch = self._epoch
            cfg = self._cfg
            threading.Thread(target=self._fetch_worker, args=(cfg, epoch), daemon=True).start()

        def _fetch_worker(self, cfg: Config, epoch: int):
            try:
                bundle = collect(cfg)
            except Exception as exc:  # keep the menu bar item alive on unexpected errors
                bundle = Bundle(
                    fetched_at=datetime.now(timezone.utc),
                    errors={"app": str(exc)},
                    plan=cfg.plan,
                )
            NSOperationQueue.mainQueue().addOperationWithBlock_(
                lambda b=bundle, e=epoch: self._apply_bundle(b, e)
            )

        def _apply_bundle(self, bundle: Bundle, epoch: int):
            if epoch != self._epoch:
                return
            self._fetching = False
            self._bundle = bundle
            self._set_title(render_status_title(bundle))
            if self._popover.isShown():
                self._load_html()

    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    controller = AppController.alloc().initWithConfig_(cfg)
    app.run()
    del controller
    return 0
