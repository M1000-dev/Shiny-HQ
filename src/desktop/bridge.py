"""Signals, properties and list models; all filesystem/network work runs on workers."""
import json
from PySide6.QtCore import (QObject, Signal, Slot, Property, QAbstractListModel,
                           QModelIndex, Qt, QRunnable, QThreadPool, QTimer, QUrl)
from PySide6.QtGui import QGuiApplication, QDesktopServices
from src.desktop.service import DesktopService
from src.desktop.details import event_detail, plan_detail, robot_card
from src.desktop.state import LABELS, status_label, version_summary, department_name, friendly_error, compact_view, needs_periodic_snapshot


class RowsModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []

    def roleNames(self):
        return {Qt.UserRole + 1: b'entry'}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.DisplayRole):
        if index.isValid() and 0 <= index.row() < len(self.rows) and role == Qt.UserRole + 1:
            return self.rows[index.row()]
        return None

    def replace(self, rows):
        if rows != self.rows:
            if self.rows and len(rows) > len(self.rows) and rows[:len(self.rows)] == self.rows:
                self.beginInsertRows(QModelIndex(), len(self.rows), len(rows)-1)
                self.rows = rows
                self.endInsertRows()
                return
            self.beginResetModel()
            self.rows = rows
            self.endResetModel()


class WorkerSignals(QObject):
    done = Signal(str, object)
    failed = Signal(str, str)
    created = Signal(str)


class Worker(QRunnable):
    def __init__(self, tag, function, owner):
        super().__init__()
        self.tag, self.function = tag, function
        self.signals = WorkerSignals(owner)

    def run(self):
        try:
            self.signals.done.emit(self.tag, self.function(self.signals))
        except Exception as exc:
            self.signals.failed.emit(self.tag, f'{type(exc).__name__}: {exc}')


def empty_state():
    return {'id': '', 'request': '', 'status': '', 'visual': 'idle', 'visualLabel': 'En espera',
            'activeAgent': '', 'activityMessage': 'El equipo está listo para tu próximo encargo.', 'friendlyError': '', 'plan': None, 'final': None, 'error': '', 'mode': 'real',
            'completedTasks': 0, 'totalTasks': 0, 'elapsedSeconds': 0, 'corrections': 0,
            'versions': [], 'findings': [], 'departmentStates': {}, 'options': {}, 'parentJob': '', 'artifacts': []}


def transfer_view(state):
    # Do not marshal prompts, attachments or model replies across the QML boundary.
    return {'id':state.get('id',''), 'status':state.get('status',''),
            'tasks':[{'execution':{'id':c['execution']['id']},
                      'quality':{'agent':c['quality']['agent']} if c.get('quality') else None}
                     for c in state.get('tasks',[])],
            'timeline':[{k:e[k] for k in ('event','key','source','payload')}
                        for e in state.get('timeline',[]) if e['event'] in ('task.created','task.reviewed','inference.started')]}


def group_threads(rows):
    """Preserve recency and distinguish siblings without loading answer bodies."""
    groups = {}
    for row in rows:
        root = row.get('chatId') or row['id']
        group = groups.setdefault(root, {'id': root, 'title': row['title'], 'turns': []})
        if row['id'] == root:
            group['title'] = row['title']
        group['turns'].append(row)
    for group in groups.values():
        turns = group['turns']
        labels = {}
        for number, row in enumerate(reversed(turns), 1):
            labels[row['id']] = number
        for index, row in enumerate(turns):
            parent = labels.get(row.get('previousJob'))
            origin = f"Desde el mensaje {parent}" if parent else "Inicio"
            label = f"Mensaje {labels[row['id']]}   ·   Turno {row.get('turn', 1)}   ·   {origin}"
            turns[index] = dict(row, branchLabel=label)
    return list(groups.values())


class Bridge(QObject):
    threadsChanged = Signal()
    changed = Signal()
    currentChanged = Signal()
    catalogChanged = Signal()
    connectionChanged = Signal()
    inspectionReady = Signal()
    jobAccepted = Signal(str)
    operationFinished = Signal(str)
    clarificationDismissed = Signal()
    chatReset = Signal()
    selectionChanged = Signal()

    def __init__(self, service_factory=DesktopService, parent=None):
        super().__init__(parent)
        self._threads = []
        self._factory = service_factory
        self.service = None
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(4)  # one inference worker; the others only read/probe
        self._technical_error = ''
        self._pending = {}
        self._history_again = False
        self._snapshot_again = False
        self._closing = False
        self._busy = False
        self._ready = False
        self._error = ''
        self._selected = ''
        self._running = ''
        self._current = empty_state()
        self._catalog = {'departments': [], 'profiles': [], 'documents': [], 'documentCount': -1,
                         'fragmentCount': -1, 'libraryError': '', 'availableModels': [], 'publicSearchAvailable': False}
        self._connection = {'checked': False, 'online': False, 'node': '', 'modelCount': -1, 'checkedAt': ''}
        self._inspector = {'title': '', 'text': '', 'technical': ''}
        for name in ('history', 'departments', 'profiles', 'documents', 'nodes', 'events', 'steps', 'versions', 'sources'):
            setattr(self, name + 'Model', RowsModel(self))
        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(900)
        self.poll_timer.timeout.connect(self._poll)
        self.poll_timer.start()
        self.node_timer = QTimer(self)
        self.node_timer.setInterval(30000)
        self.node_timer.timeout.connect(self.refreshNodes)
        self.node_timer.start()
        self.history_timer = QTimer(self)
        self.history_timer.setInterval(15000)
        self.history_timer.timeout.connect(self.refreshHistory)
        self.history_timer.start()

    threads = Property("QVariantList", lambda self: self._threads, notify=threadsChanged)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    ready = Property(bool, lambda self: self._ready, notify=changed)
    error = Property(str, lambda self: self._error, notify=changed)
    runningJob = Property(str, lambda self: self._running, notify=changed)
    transferView = Property('QVariantMap', lambda self: transfer_view(self._current), notify=currentChanged)
    current = Property('QVariantMap', lambda self: self._current, notify=currentChanged)
    view = Property('QVariantMap', lambda self: compact_view(self._current), notify=currentChanged)
    catalog = Property('QVariantMap', lambda self: self._catalog, notify=catalogChanged)
    connection = Property('QVariantMap', lambda self: self._connection, notify=connectionChanged)
    inspector = Property('QVariantMap', lambda self: self._inspector, notify=inspectionReady)

    def _launch(self, tag, function):
        if self._closing or tag in self._pending:
            return False
        worker = Worker(tag, function, self)
        self._pending[tag] = worker
        worker.signals.done.connect(self._done, Qt.QueuedConnection)
        worker.signals.failed.connect(self._failed, Qt.QueuedConnection)
        worker.signals.created.connect(self._created, Qt.QueuedConnection)
        self.pool.start(worker)
        return True

    @Slot()
    def initialize(self):
        if self.service is None:
            self._launch('initialize', lambda _: self._factory())

    @Slot(str, object)
    def _done(self, tag, result):
        worker = self._pending.pop(tag, None)
        if worker is not None:
            worker.signals.deleteLater()
        if self._closing:
            return
        if tag == 'initialize':
            self.service = result
            self._ready = True
            self.changed.emit()
            self.refreshCatalog()
            self.refreshNodes()
            self.refreshHistory()
        elif tag == 'snapshot':
            if result['job'] == self._selected:
                self._apply(result['state'])
            if self._snapshot_again:
                self._snapshot_again = False
                self.refresh()
        elif tag == 'history':
            if self.historyModel.rows != result:
                self.historyModel.replace(result)
                self._threads = group_threads(result)
                self.threadsChanged.emit()
            if self._history_again:
                self._history_again = False
                self.refreshHistory()
        elif tag in ('catalog', 'profile_update'):
            if tag == 'profile_update':
                self._busy = False
                self.changed.emit()
            self._catalog = result
            for name in ('departments', 'profiles', 'documents'):
                getattr(self, name + 'Model').replace(result[name])
            self.catalogChanged.emit()
        elif tag == 'nodes':
            from datetime import datetime
            self.nodesModel.replace(result)
            online = [n for n in result if n['connected']]
            names = set(m for n in online for m in n['models'])
            self._connection = {'checked': True, 'online': bool(online),
                                'node': ', '.join(n['id'] for n in online),
                                'modelCount': len(names) if online else -1,
                                'checkedAt': datetime.now().strftime('%H:%M:%S')}
            self.connectionChanged.emit()
        elif tag in ('run', 'recover'):
            self._busy = False
            self._running = ''
            self.changed.emit()
            if result['id'] == self._selected:
                self._apply(result)
            self.refreshHistory()
            self.operationFinished.emit(result['id'])
        elif tag == 'open_pdf':
            if not result or not QDesktopServices.openUrl(QUrl.fromLocalFile(result['path'])):
                self.showText('PDF no disponible', 'No se pudo abrir el PDF. Puedes regenerarlo desde Resultado.')
        elif tag == 'export':
            self.refresh()
            self.showText('Archivo existente' if result.get('reused') else 'Archivo creado', 'Guardado en:\n' + result['path'] + '\n\n' + ('Programa generado: se comprobó la sintaxis, no se ejecutó. Revisa el código antes de ejecutarlo.' if result['kind']=='py' else 'Revisa su contenido antes de compartirlo.'))
        elif tag == 'transcript':
            job, rows = result
            if job == self._selected:
                messages = []
                for row in rows:
                    messages.append(f"Turno {row['depth']} · Tú\n{row['request']}")
                    messages.append("Shiny HQ\n" + (row['answer'] or status_label(row['status'])))
                self.showText('Conversación · ' + self._current.get('chatId', job)[:8], '\n\n'.join(messages))
        elif tag == 'log':
            job, text, technical = result
            if job == self._selected:
                self.showDetails('Historial de actividad', text, technical)
        elif tag == 'history_result':
            self.showText('Resultado', result['deliverable'] + '\n\n' + '\n'.join(result['limitations']))
        elif tag == 'document':
            fragments = '\n\n'.join(f"{f['id']} | caracteres {f['start_offset']}–{f['end_offset']}\n{f['text']}" for f in result['fragments'])
            self.showText(result['title'], f"Fuente: {result['source']}\nSHA256: {result['sha256']}\n\n" + fragments)

    @Slot(str, str)
    def _failed(self, tag, message):
        worker = self._pending.pop(tag, None)
        if worker is not None:
            worker.signals.deleteLater()
        if self._closing:
            return
        if message.startswith('ValueError: '):
            self._error = message.removeprefix('ValueError: ')
        else:
            self._error = friendly_error(message)
        self._technical_error = message
        if tag in ('run', 'recover', 'profile_update'):
            self._busy = False
            self._running = ''
        self.changed.emit()
        if tag == 'snapshot':
            again = self._snapshot_again
            self._snapshot_again = False
            if again: self.refresh()
        else:
            self.refresh()

    @Slot(str)
    def _created(self, job):
        if self._closing:
            return
        self._running = job
        self._selected = job
        self.changed.emit()
        self.jobAccepted.emit(job)
        self.refresh()
        self.refreshHistory()

    def _apply(self, state):
        if state == self._current:
            return
        if state.get('id') and state.get('id') == self._current.get('id'):
            old_events = self._current.get('events', [])
            new_events = state.get('events', [])
            if old_events and (not new_events or new_events[-1]['id'] < old_events[-1]['id']):
                return
        self._current = state
        self.eventsModel.replace([{k: e[k] for k in ('key','summary','department','time','tone')} for e in state.get('activity', [])])
        self.stepsModel.replace(state.get('planTasks', []))
        self.versionsModel.replace([{k: v[k] for k in ('key','label')} for v in state.get('versions', [])])
        self.sourcesModel.replace(state.get('sources', []))
        self.currentChanged.emit()

    @Slot()
    def _poll(self):
        if 'snapshot' not in self._pending and (needs_periodic_snapshot(self._selected, self._current) or (self._busy and self._running and self._running == self._selected)):
            self.refresh()

    @Slot()
    def refresh(self):
        if self.service and self._selected:
            if 'snapshot' in self._pending:
                self._snapshot_again = True
                return
            job = self._selected
            self._launch('snapshot', lambda _: {'job': job, 'state': self.service.state(job)})

    @Slot()
    def refreshHistory(self):
        if self.service:
            # An initial read may still be queued when a new turn finishes.
            if 'history' in self._pending:
                self._history_again = True
            else:
                self._history_again = False
                self._launch('history', lambda _: self.service.history_index())

    @Slot(str)
    def showHistoryResult(self, job):
        if self.service:
            self._launch('history_result', lambda _: self.service.final_result(job))

    @Slot()
    def refreshCatalog(self):
        if self.service and 'profile_update' not in self._pending:
            self._launch('catalog', lambda _: self.service.catalog())

    @Slot(str, str, str, int, float)
    def updateProfile(self, agent, model, mode, ceiling, temperature):
        if self._busy or not self._ready or not self.service:
            return
        self._begin()
        self._launch('profile_update', lambda _: self.service.update_profile(agent, model, mode, ceiling, temperature))

    @Slot()
    def refreshNodes(self):
        if self.service:
            self._launch('nodes', lambda _: self.service.nodes())

    @Slot()
    def newChat(self):
        if self._busy:
            return
        self._error = ''
        self._technical_error = ''
        self.selectJob('')
        self.chatReset.emit()
        self.changed.emit()

    @Slot()
    def showConversation(self):
        job = self._selected
        if job and self.service:
            self._launch('transcript', lambda _: (job, self.service.transcript(job)))

    @Slot(str, result=bool)
    def suggestSearch(self, text):
        from src.policies.requirements import suggest_search
        return bool(self._catalog.get('publicSearchAvailable') and suggest_search(text))

    @Slot(str)
    def selectJob(self, job):
        if job == self._selected:
            self.refresh()
            return
        self._selected = job
        self.selectionChanged.emit()
        self._apply(empty_state())
        self.refresh()

    @Slot(str, str, str, str, bool)
    def submit(self, request, documents, words, document, single_step):
        self.submitExtended(request, documents, words, document, single_step, '', '')

    @Slot(str, str, str, str, bool, str, str)
    def submitExtended(self, request, documents, words, document, single_step, file_url, web_query):
        self.submitWithContext(request, documents, words, document, single_step, file_url, web_query, False)

    @Slot(str, str, str, str, bool, str, str, bool)
    def submitWithContext(self, request, documents, words, document, single_step, file_url, web_query, continue_topic):
        if self._busy or not self._ready:
            return
        context_job = self._selected if (continue_topic and self._selected and self._current.get('id') == self._selected and self._current.get('status') == 'reviewed_no_blockers') else None
        # Validate on the GUI thread only pure, bounded input checks.
        from src.policies.requirements import explicit_contract
        try:
            explicit_contract(request, max_words=None if not words.strip() else int(words), web='allowed' if web_query.strip() else None)
            if web_query.strip():
                from src.tools.evidence import public_query
                public_query(web_query)
                if not self._catalog.get('publicSearchAvailable'):
                    raise ValueError('Búsqueda pública deshabilitada')
            local = ''
            if file_url:
                url = QUrl(file_url)
                if not url.isLocalFile() or url.host():
                    raise ValueError('Elige un archivo local, no una URL')
                local = url.toLocalFile()
            if documents not in ('auto', 'required', 'off'):
                raise ValueError('Política documental inválida')
            if documents == 'off' and document:
                raise ValueError('El filtro de documento requiere recuperación habilitada')
        except (ValueError, TypeError) as exc:
            self._technical_error = ''
            self._error = str(exc)
            self.changed.emit()
            return
        self._begin()
        def run(signals):
            job = self.service.create(request, documents, words, document, attachment_path=local or None, web_query=web_query.strip() or None, continue_from=context_job)
            signals.created.emit(job)
            self.service.run(job, single_step=single_step)
            return self.service.state(job)
        self._launch('run', run)

    def _begin(self):
        self._technical_error = ''
        self._busy = True
        self._error = ''
        self.changed.emit()

    @Slot(str, bool)
    def clarify(self, answer, single_step):
        if self._busy or not self._ready or self._current['status'] != 'needs_clarification':
            return
        if not answer.strip():
            self._technical_error = ''
            self._error = 'Escribe la respuesta a la aclaración'
            self.changed.emit()
            return
        from src.policies.requirements import declines_more_help
        if declines_more_help(answer):
            self.selectJob('')
            self.clarificationDismissed.emit()
            self.showText('Aclaración cancelada', 'De acuerdo. Puedes iniciar otro encargo cuando lo necesites. La solicitud anterior permanece en Proyectos con su estado original.')
            return
        parent = self._selected
        self._begin()
        def run(signals):
            job = self.service.create('', parent=parent, answer=answer)
            signals.created.emit(job)
            self.service.run(job, single_step=single_step)
            return self.service.state(job)
        self._launch('run', run)

    @Slot(str, str, bool)
    def extendSources(self, job, query, single_step):
        if (self._busy or not self._ready or job != self._selected or job != self._current['id']
                or not self._current.get('canRequestWeb') or not query.strip()):
            return
        self._begin()
        def run(signals):
            child = self.service.extend_sources(job, query)
            signals.created.emit(child)
            self.service.run(child, single_step=single_step)
            return self.service.state(child)
        self._launch('run', run)

    @Slot(bool, bool)
    def resume(self, retry, single_step):
        if self._busy or not self._ready or not self._selected:
            return
        allowed = {'queued', 'paused'} | ({'failed', 'planning_failed', 'needs_evidence'} if retry else set())
        if self._current['status'] not in allowed:
            self._technical_error = ''
            self._error = 'Este estado no permite reanudar. Consulta la bitácora.'
            self.changed.emit()
            return
        job = self._selected
        self._begin()
        self._running = job
        self.changed.emit()
        def run(_):
            self.service.run(job, retry=retry, single_step=single_step)
            return self.service.state(job)
        self._launch('run', run)

    @Slot(bool)
    def recover(self, confirmed):
        if self._busy or not self._ready or not self._selected or not confirmed:
            return
        job = self._selected
        self._begin()
        def recover(_):
            self.service.recover(job, confirmed=True)
            return self.service.state(job)
        self._launch('recover', recover)

    @Slot(str)
    def inspectDocument(self, document):
        if self.service:
            self._launch('document', lambda _: self.service.inspect_document(document))

    @Slot(str, str)
    def showText(self, title, text):
        self._inspector = {'title': title, 'text': text, 'technical': ''}
        self.inspectionReady.emit()

    @Slot(str, str, str)
    def showDetails(self, title, text, technical):
        self._inspector = {'title': title, 'text': text, 'technical': technical}
        self.inspectionReady.emit()

    @Slot(str)
    def showEvent(self, key):
        entry = next((e for e in self._current.get('timeline', []) if e['key'] == key), None)
        if entry:
            title, detail = event_detail(self._current, entry)
            self.showDetails(title, detail, json.dumps(entry, ensure_ascii=False, indent=2))

    @Slot()
    def showPlan(self):
        plan = self._current.get('plan')
        if plan:
            self.showDetails('Plan de trabajo de Core', plan_detail(plan, self._current), json.dumps(plan, ensure_ascii=False, indent=2))

    @Slot(str, 'QVariantMap', 'QVariantMap', result='QVariantMap')
    def robotCard(self, department, state, catalog):
        return robot_card(department, self._current, self._catalog)

    @Slot(str)
    def showVersion(self, key):
        version = next((v for v in self._current.get('versions', []) if v['key'] == key), None)
        if version:
            self.showDetails(version['label'], version_summary(version), json.dumps(version, ensure_ascii=False, indent=2))

    @Slot()
    def showLog(self):
        state = self._current
        def format_log(_):
            from datetime import datetime
            lines = []
            for e in state.get('activity', []):
                stamp = datetime.fromisoformat(e['time']).astimezone().strftime('%H:%M:%S')
                lines.append(f"{stamp} · {e['department']} — {e['summary']}")
            return state['id'], '\n\n'.join(lines) or 'Todavía no hay actividad.', json.dumps(state, ensure_ascii=False, indent=2)
        if state['id']:
            self._launch('log', format_log)

    @Slot(str, result=str)
    def statusLabel(self, status):
        return status_label(status)

    @Slot(str, result=str)
    def friendlyError(self, error):
        return friendly_error(error)

    @Slot(str)
    def showDepartment(self, department):
        d = next((d for d in self._catalog['departments'] if d['id'] == department), None)
        if d:
            profiles = '\n'.join('• ' + a['id'].split('.')[-1] + ' — ' + a['model'] for a in d['agents'])
            self.showDetails(d['name'], d['description'] + '\n\nModelos y perfiles:\n' + profiles, json.dumps(d['agents'], ensure_ascii=False, indent=2))

    @Slot(str)
    def exportResult(self, kind):
        if self.service and not self._busy and self._current.get('status') == 'reviewed_no_blockers' and kind in ('pdf','json','py'):
            job = self._selected
            self._launch('export', lambda _: self.service.export_result(job, kind))

    @Slot(bool)
    def existingPdf(self, regenerate):
        job = self._selected
        if not job or self._busy or self._current.get('id') != job:
            return
        if regenerate:
            self._launch('export', lambda _: self.service.export_result(job, 'pdf', regenerate=True))
        else:
            self._launch('open_pdf', lambda _: self.service.verified_artifact(self.service.state(job), 'pdf'))

    @Slot()
    def openExports(self):
        if self.service:
            directory = self.service.root.resolve()/'outputs'/'shiny'
            if directory.is_dir() and directory.resolve().is_relative_to(self.service.root.resolve()):
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))

    @Slot()
    def copyInspection(self):
        QGuiApplication.clipboard().setText(self._inspector['text'])

    @Slot()
    def copyResult(self):
        if self._current.get('final'):
            QGuiApplication.clipboard().setText(self._current['final']['deliverable'])

    @Slot(str, result=str)
    def departmentState(self, department):
        return self._current.get('departmentStates', {}).get(department, 'idle')

    @Slot(str, result=str)
    def stateLabel(self, state):
        return LABELS.get(state, state)

    @Slot()
    def showError(self):
        self.showDetails('Detalle del problema', self._error, self._technical_error)

    @Slot()
    def clearError(self):
        self._technical_error = ''
        self._error = ''
        self.changed.emit()

    @Slot()
    def shutdown(self):
        self._closing = True
        self.poll_timer.stop()
        self.node_timer.stop()
        self.history_timer.stop()
        self.pool.waitForDone()
        self._pending.clear()
