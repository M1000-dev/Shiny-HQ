"""Run the real desktop against disposable snapshots of existing history.

No inference, recovery, job creation or server probes. The original databases
are opened read-only for backup. Library queries already use read_only=True.
This is a visual validation utility, not a production/demo activity simulator.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', action='store_true', help='Use the Windows display instead of offscreen')
    parser.add_argument('--output', type=Path, default=ROOT/'logs/pilot10b_validation')
    args = parser.parse_args()
    if not args.native: os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    from PySide6.QtCore import QObject, QTimer, qInstallMessageHandler
    from shiboken6 import delete
    from pilot10 import create_app
    from src.desktop.service import DesktopService

    destination = args.output
    destination.mkdir(parents=True, exist_ok=True)
    originals = [ROOT/'logs/pilot09_jobs.sqlite3', ROOT/'logs/pilot09_quality.sqlite3', ROOT/'knowledge/knowledge.sqlite3']
    def hashes():
        return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in originals if p.exists()}
    before = hashes()
    messages = []
    previous = qInstallMessageHandler(lambda kind, context, text: messages.append(text))
    with tempfile.TemporaryDirectory(prefix='shiny10b_') as tmp:
        copies = []
        for source in originals[:2]:
            target = Path(tmp) / source.name
            if source.exists():
                with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro', uri=True)) as src, closing(sqlite3.connect(target)) as dst:
                    src.backup(dst)
            copies.append(target)

        class PreviewService(DesktopService):
            def __init__(self):
                super().__init__(jobs=copies[0], quality=copies[1])

            def nodes(self):
                return []  # No connectivity claim: this utility does not probe nodes.

            def create(self, *args, **kwargs):
                raise RuntimeError('Validación visual de solo lectura')

            run = recover = create

        app, engine, bridge = create_app(service_factory=PreviewService)
        if not engine.rootObjects():
            bridge.shutdown(); delete(engine); qInstallMessageHandler(previous)
            raise RuntimeError('\n'.join(messages))
        window = engine.rootObjects()[0]
        report = {'mode': 'READ_ONLY_HISTORY_SNAPSHOT', 'server_probes': False, 'captures': [], 'qml_messages': messages}
        sizes = [(1680,1000),(1440,900),(1220,760),(1100,700)]
        counter = [0]
        opened = [False]
        timer = QTimer()
        heartbeat = QTimer()
        gaps = []
        last = [time.perf_counter()]
        def tick():
            now = time.perf_counter()
            gaps.append((now-last[0])*1000)
            last[0] = now
        heartbeat.timeout.connect(tick); heartbeat.start(20)

        def capture():
            if not bridge.ready: return
            index = counter[0]
            if index == 0 and not opened[0]:
                opened[0] = True
                window.setWidth(1680); window.setHeight(1000)
                return
            if index < len(sizes):
                width, height = sizes[index]
                if window.width() != width or window.height() != height:
                    window.setWidth(width); window.setHeight(height); return
                name = f'idle_{width}x{height}.png'
            elif index == len(sizes):
                history = bridge.historyModel.rows
                job = next((r for r in history if r.get('status') == 'reviewed_no_blockers'), None)
                if job and bridge.current['id'] != job['id']:
                    bridge.selectJob(job['id']); window.setWidth(1680); window.setHeight(1000); return
                name = 'history.png'
                report['historical_job'] = bridge.current['id']
            elif index == len(sizes)+1:
                window.setProperty('robotCardVisible', True)
                counter[0] += 1; return
            elif index == len(sizes)+2:
                name = 'robot_card.png'
            elif index == len(sizes)+3:
                window.setProperty('robotCardVisible', False)
                window.setWidth(1100); window.setHeight(700)
                window.findChild(QObject, 'requestComposer').setProperty('advanced', True)
                counter[0] += 1; return
            elif index == len(sizes)+4:
                name = 'advanced_1100x700.png'
            else:
                timer.stop(); window.close(); app.quit(); return
            target = destination/name
            if not window.grabWindow().save(str(target)): raise RuntimeError(target)
            report['captures'].append(name)
            counter[0] += 1

        timer.timeout.connect(capture); timer.start(700)
        QTimer.singleShot(20000, app.quit)
        app.exec()
        heartbeat.stop()
        bridge.shutdown(); delete(engine)
        report['databases_unchanged'] = before == hashes()
        report['complete'] = counter[0] > len(sizes)+4
        report['gui_heartbeat_max_ms'] = round(max(gaps, default=0),2)
        report['gui_heartbeat_p95_ms'] = round(sorted(gaps)[int(len(gaps)*.95)],2) if gaps else None
        qInstallMessageHandler(previous)
        (destination/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=True,indent=2))
        return int(not report['databases_unchanged'] or not report['complete'] or bool(messages))


if __name__ == '__main__': sys.exit(main())
