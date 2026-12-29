"""macOS menu bar UI (NSStatusItem + NSPopover + WKWebView)."""

from __future__ import annotations

import sys
import threading
from contextlib import suppress
from datetime import UTC, datetime
from typing import Any

import objc
from AppKit import (
    NSURL,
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
    NSVariableStatusItemLength,
    NSViewController,
    NSWorkspace,
)
from Foundation import NSObject, NSOperationQueue, NSTimer
from WebKit import WKWebView, WKWebViewConfiguration

from .api import Bundle, collect
from .config import Settings, normalize_plan
from .i18n import normalize_language, t, t_lang
from .render import render_html, render_loading_html, render_settings_html
from .usage import RANGE_KEYS, render_status_title

POPOVER_WIDTH = 440
POPOVER_HEIGHT = 680


class ScriptMessageHandler(NSObject):
    """Bridge receiving JavaScript messages from the popover WKWebView."""

    def initWithController_(self, controller: Any) -> Any:
        """Initialize the handler bound to *controller*.

        Returns:
            The initialized handler or ``None``.
        """
        self = objc.super(ScriptMessageHandler, self).init()
        if self is None:
            return None
        self._controller = controller
        return self

    def userContentController_didReceiveScriptMessage_(
        self, controller: Any, message: Any
    ) -> None:
        """Forward a WKWebView message to the controller."""
        with suppress(Exception):
            body = message.body()
            if body is not None and hasattr(body, "items"):
                self._controller.handle_message({str(k): v for k, v in body.items()})


class AppController(NSObject):
    """Owns the status item, popover, refresh timer and settings bridge."""

    def init(self) -> Any:
        """Initialize the menu bar status item, popover and refresh timer.

        Returns:
            The initialized controller or ``None``.
        """
        self = objc.super(AppController, self).init()
        if self is None:
            return None
        self._bundle: Bundle | None = None
        self._range_key = "today"
        self._view = "main"
        self._settings_error = ""
        self._fetching = False
        self._epoch = 0
        self._timer: Any = None
        self._handler: Any = None
        self._status_item: Any = None
        self._button: Any = None
        self._popover: Any = None
        self._webview: Any = None
        self._handler = ScriptMessageHandler.alloc().initWithController_(self)
        self._setup_status_item()
        self._setup_popover()
        self._schedule_timer()
        self._set_title(
            t("title_warning" if not Settings.instance().api_key else "title_loading")
        )
        self.refresh_async()
        return self

    def _setup_status_item(self) -> None:
        self._status_item = NSStatusBar.systemStatusBar().statusItemWithLength_(
            NSVariableStatusItemLength
        )
        button = self._status_item.button()
        button.setTitle_("Usage …")
        button.setToolTip_("OpenCode usage")
        button.setTarget_(self)
        button.setAction_(objc.selector(self.togglePopover_, signature=b"v@:@"))
        self._button = button

    def _setup_popover(self) -> None:
        popover = NSPopover.alloc().init()
        popover.setBehavior_(NSPopoverBehaviorTransient)
        config = WKWebViewConfiguration.alloc().init()
        config.userContentController().addScriptMessageHandler_name_(
            self._handler, "app"
        )
        webview = WKWebView.alloc().initWithFrame_configuration_(
            NSMakeRect(0, 0, POPOVER_WIDTH, POPOVER_HEIGHT), config
        )
        view_controller = NSViewController.alloc().init()
        view_controller.setView_(webview)
        popover.setContentViewController_(view_controller)
        popover.setContentSize_(NSMakeSize(POPOVER_WIDTH, POPOVER_HEIGHT))
        self._popover = popover
        self._webview = webview

    def _schedule_timer(self) -> None:
        if self._timer is not None:
            with suppress(Exception):
                self._timer.invalidate()
        self._timer = (
            NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                float(Settings.instance().refresh_seconds),
                self,
                objc.selector(self.timerFired_, signature=b"v@:@"),
                None,
                True,
            )
        )

    def _set_title(self, text: str) -> None:
        try:
            attrs = {NSFontAttributeName: NSFont.menuBarFontOfSize_(0.0)}
            attributed = NSAttributedString.alloc().initWithString_attributes_(
                text, attrs
            )
            self._button.setAttributedTitle_(attributed)
        except Exception:
            self._button.setTitle_(text)

    def _load_html(self) -> None:
        if self._view == "settings" or (
            not Settings.instance().api_key and self._view == "main"
        ):
            markup = render_settings_html(self._settings_error)
        elif self._bundle is None:
            markup = render_loading_html()
        else:
            markup = render_html(self._bundle, self._range_key)
        self._webview.loadHTMLString_baseURL_(markup, None)

    def togglePopover_(self, sender: Any) -> None:
        """Show or hide the popover relative to the status item."""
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

    def timerFired_(self, timer: Any) -> None:
        """Handle the periodic refresh timer."""
        self.refresh_async()

    def handle_message(self, message: dict[str, Any]) -> None:
        """Dispatch an action posted from the popover JavaScript bridge."""
        action = message.get("action")
        if action == "range":
            value = str(message.get("value") or "")
            if value in RANGE_KEYS:
                self._range_key = value
                if self._bundle is not None and self._popover.isShown():
                    self._load_html()
        elif action == "view":
            value = str(message.get("value") or "")
            if value in {"main", "settings"}:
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

    def _show_settings_error(self, message: str) -> None:
        self._settings_error = message
        self._view = "settings"
        if self._popover.isShown():
            self._load_html()

    def _save_settings(self, message: dict[str, Any]) -> None:
        settings = Settings.instance()
        language = normalize_language(
            str(message.get("language") or ""), settings.language
        )
        raw_key = str(message.get("api_key") or "").strip()
        key = raw_key or settings.api_key
        if not key:
            self._show_settings_error(t_lang(language, "err_api_key_required"))
            return
        plan = (
            normalize_plan(str(message.get("plan") or ""), settings.plan)
            or settings.plan
        )
        try:
            refresh = int(
                float(str(message.get("refresh_seconds") or "").strip() or "60")
            )
        except TypeError, ValueError:
            self._show_settings_error(t_lang(language, "err_refresh_numeric"))
            return
        try:
            settings.update(
                api_key=key,
                plan=plan,
                refresh_seconds=max(15, refresh),
                language=language,
                save=True,
            )
        except OSError as exc:
            self._show_settings_error(t_lang(language, "err_save_failed", error=exc))
            return
        self._settings_error = ""
        self._view = "main"
        self._bundle = None
        self._epoch += 1  # invalidate any in-flight fetch
        self._fetching = False
        self._schedule_timer()
        self._set_title(t("title_loading"))
        if self._popover.isShown():
            self._load_html()
        self.refresh_async()

    def refresh_async(self) -> None:
        """Kick off a background usage fetch unless one is already running."""
        if self._fetching:
            return
        self._fetching = True
        self._epoch += 1
        epoch = self._epoch
        threading.Thread(target=self._fetch_worker, args=(epoch,), daemon=True).start()

    def _fetch_worker(self, epoch: int) -> None:
        try:
            bundle = collect()
        except Exception as exc:  # keep the menu bar item alive on unexpected errors
            bundle = Bundle(
                fetched_at=datetime.now(UTC),
                errors={"app": str(exc)},
            )
        NSOperationQueue.mainQueue().addOperationWithBlock_(
            lambda b=bundle, e=epoch: self._apply_bundle(b, e)
        )

    def _apply_bundle(self, bundle: Bundle, epoch: int) -> None:
        if epoch != self._epoch:
            return
        self._fetching = False
        self._bundle = bundle
        self._set_title(render_status_title(bundle))
        if self._popover.isShown():
            self._load_html()


def run_gui() -> int:
    """Start the macOS menu bar application event loop.

    Returns:
        Process exit code.
    """
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    controller = AppController.alloc().init()
    app.run()
    del controller
    return 0
