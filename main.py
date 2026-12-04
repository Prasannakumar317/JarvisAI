import argparse
from pathlib import Path
import sys

from PySide6.QtCore import QStandardPaths, QTimer, QUrl
from PySide6.QtGui import QAction, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from shiboken6 import delete
from app.services.hotkeys import Hotkeys
from app.ui.bridge import Bridge

ROOT = Path(__file__).resolve().parent / "app"


def main():
    parser = argparse.ArgumentParser(description="J.A.R.V.I.S. desktop assistant")
    parser.add_argument("--data-dir", type=Path, help="Override the local application data directory")
    parser.add_argument("--smoke", action="store_true", help="Validate QML startup and sample system metrics")
    args = parser.parse_args()
    app = QApplication([sys.argv[0]])
    app.setApplicationName("Jarvis")
    app.setOrganizationName("JarvisAI")
    icon = QIcon(str(ROOT / "assets" / "jarvis.svg"))
    app.setWindowIcon(icon)
    path = args.data_dir or Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    bridge = Bridge(path)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", bridge)
    tray_available = QSystemTrayIcon.isSystemTrayAvailable()
    engine.rootContext().setContextProperty("trayAvailable", tray_available)
    engine.load(QUrl.fromLocalFile(str(ROOT / "ui" / "Main.qml")))
    if not engine.rootObjects():
        bridge.close()
        return 1

    hotkeys = Hotkeys(bridge.showWidget.emit, bridge.stop)
    app.installNativeEventFilter(hotkeys)

    def update_hotkey(value):
        if sys.platform == "win32":
            try:
                if not hotkeys.register(value):
                    bridge.set_status("Error", "A global shortcut is in use. Check Settings.")
            except ValueError as error:
                bridge.set_status("Error", str(error))

    bridge.hotkeyChanged.connect(update_hotkey)
    update_hotkey(bridge.settings["hotkey"])

    if tray_available:
        app.setQuitOnLastWindowClosed(False)
        tray = QSystemTrayIcon(icon, app)
        menu = QMenu()
        show = QAction("Open J.A.R.V.I.S.", menu)
        show.triggered.connect(bridge.showWindow)
        widget = QAction("Open compact assistant", menu)
        widget.triggered.connect(bridge.showWidget)
        quit_action = QAction("Quit", menu)
        quit_action.triggered.connect(lambda: app.exit(0))
        for action in (show, widget, quit_action):
            menu.addAction(action)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda reason: bridge.showWindow.emit()
                               if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                                             QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        tray.show()
        bridge.toast.connect(lambda title, message: tray.showMessage(title, message, icon, 5000))

    if args.smoke:
        def finish_smoke():
            metrics = bridge.metrics
            if any(not isinstance(metrics.get(k), (int, float)) for k in ("cpu", "ram", "disk")):
                print(metrics.get("error", "Missing system metrics"), file=sys.stderr)
                app.exit(1)
                return
            print(f"Dashboard started. CPU {metrics['cpu']}%, RAM {metrics['ram']}%, "
                  f"disk {metrics['disk']}%, battery {metrics['battery']}, tray={tray_available}")
            app.exit(0)
        QTimer.singleShot(2400, finish_smoke)

    try:
        return app.exec()
    finally:
        hotkeys.close()
        app.removeNativeEventFilter(hotkeys)
        bridge.close()
        for window in engine.rootObjects():
            window.hide()
        delete(engine)
        app.processEvents()


if __name__ == "__main__":
    sys.exit(main())
