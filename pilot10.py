"""Shiny HQ desktop — real backend, Qt Quick, no generated-code execution."""
import argparse
import os
from pathlib import Path
import sys


def create_app(argv=None, service_factory=None):
    if os.name == 'nt' and os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
        os.environ.setdefault('QT_QPA_FONTDIR', str(Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'))
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication, QIcon, QFont
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    from src.desktop.bridge import Bridge
    from src.desktop.service import DesktopService
    root = Path(__file__).resolve().parent
    if QQuickStyle.name() != 'Basic':
        QQuickStyle.setStyle('Basic')
    app = QGuiApplication.instance() or QGuiApplication(argv or ['Shiny HQ'])
    app.setApplicationName('Shiny HQ')
    app.setOrganizationName('Shiny HQ')
    app.setFont(QFont('Segoe UI', 10))
    app.setWindowIcon(QIcon(str(root / 'assets/branding/shiny.svg')))
    engine = QQmlApplicationEngine()
    bridge = Bridge(service_factory or DesktopService)
    engine.rootContext().setContextProperty('bridge', bridge)
    for name in ('history', 'departments', 'profiles', 'documents', 'nodes', 'events', 'steps', 'versions', 'sources'):
        singular = {'departments': 'department', 'profiles': 'profile', 'documents': 'document', 'nodes': 'node',
                    'events': 'event', 'steps': 'step', 'versions': 'version', 'sources': 'source'}.get(name, name)
        engine.rootContext().setContextProperty(singular + 'Rows', getattr(bridge, name + 'Model'))
    engine.load(QUrl.fromLocalFile(str(root / 'ui/Main.qml')))
    return app, engine, bridge


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', help='Abrir un trabajo persistido')
    parser.add_argument('--capture', type=Path, help='Guardar una captura de la ventana propia')
    parser.add_argument('--capture-after', type=int, default=5000, help='Milisegundos antes de capturar')
    parser.add_argument('--quit-after', type=int, help='Cierre de diagnóstico tras N ms; no cierra inferencias activas')
    parser.add_argument('--diagnose-freeze', action='store_true', help='Registra pilas si el bucle gráfico deja de responder')
    args = parser.parse_args(argv)
    try:
        from PySide6.QtCore import QTimer, qInstallMessageHandler
        qInstallMessageHandler(lambda kind, context, message: print('Qt: ' + message, file=sys.stderr, flush=True))
        app, engine, bridge = create_app()
    except ImportError:
        print('Instala la interfaz en .venv: .\\.venv\\Scripts\\python.exe -m pip install -r requirements-ui.txt', file=sys.stderr)
        return 1
    if not engine.rootObjects():
        bridge.shutdown()
        return 1
    window = engine.rootObjects()[0]
    opened = False
    def select_requested():
        nonlocal opened
        if bridge.ready and args.job and not opened:
            opened = True
            bridge.selectJob(args.job)
    bridge.changed.connect(select_requested)
    if args.capture:
        def capture():
            args.capture.parent.mkdir(parents=True, exist_ok=True)
            if not window.grabWindow().save(str(args.capture)):
                print('No se pudo guardar la captura', file=sys.stderr)
        QTimer.singleShot(max(100, args.capture_after), capture)
    if args.quit_after:
        QTimer.singleShot(args.quit_after, window.close)
    diagnostic = None
    if args.diagnose_freeze:
        import faulthandler
        logdir = Path(__file__).resolve().parent / 'logs'
        logdir.mkdir(exist_ok=True)
        diagnostic = (logdir / 'gui-freeze.log').open('a', encoding='utf-8')
        diagnostic.write('\n--- Nueva sesión de diagnóstico Qt ---\n'); diagnostic.flush()
        faulthandler.enable(file=diagnostic, all_threads=True)
        def heartbeat():
            faulthandler.cancel_dump_traceback_later()
            faulthandler.dump_traceback_later(15, repeat=True, file=diagnostic)
        timer = QTimer(); timer.timeout.connect(heartbeat); timer.start(2000); heartbeat()
    try:
        code = app.exec()
    finally:
        if diagnostic:
            timer.stop()
            faulthandler.cancel_dump_traceback_later()
            faulthandler.disable(); diagnostic.close()
    bridge.shutdown()
    # Destroy QML before its context properties.
    from shiboken6 import delete
    delete(engine)
    return code


if __name__ == '__main__':
    sys.exit(main())
