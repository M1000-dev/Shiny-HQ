"""13B acceptance tests use isolated history and never invoke a live provider."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch
import test_pilot10b as visual

if visual.HAS_QT:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtQml import QJSEngine
    from src.desktop.bridge import group_threads


@unittest.skipUnless(visual.HAS_QT, 'Requires requirements-ui.txt')
class InterfaceTests(unittest.TestCase):
    setUpClass = classmethod(visual.DesktopVisualTests.setUpClass.__func__)
    setUp = visual.DesktopVisualTests.setUp
    tearDown = visual.DesktopVisualTests.tearDown
    wait = visual.DesktopVisualTests.wait
    item = visual.DesktopVisualTests.item

    def test_artwork_uses_independent_transparent_sprites_and_bays(self):
        root = visual.ROOT/'assets/pilot13b'
        structure = QImage(str(root/'structure.png'))
        self.assertEqual((structure.width(),structure.height()),(966,704))
        self.assertEqual(structure.pixelColor(540,232).alpha(),0)
        self.assertEqual(len(list((root/'robots').glob('*.png'))),11)
        for path in (root/'robots').glob('*.png'):
            sprite = QImage(str(path))
            self.assertTrue(sprite.hasAlphaChannel())
            self.assertTrue(self.item('robot_'+path.stem).isVisible())
            bay = QImage(str(root/'rooms'/path.name))
            empty = QImage(str(root/'rooms'/(path.stem+'-empty.png')))
            self.assertFalse(empty.isNull())
            self.assertEqual(bay.size(),empty.size())
            self.assertNotEqual(bay,empty)

    def test_floating_controls_do_not_resize_scene_or_consent(self):
        self.window.resize(1100,700)
        QTest.qWait(120)
        composer, scene = self.item('requestComposer'), self.item('buildingScene')
        before = (composer.height(),scene.height(),scene.property('sceneWidth'))
        for key in ['library','web','options']:
            self.item('tool_'+key).click()
            QTest.qWait(45)
            self.assertEqual(composer.property('toolPage'),key)
            self.assertTrue(self.item('floatingTools').property('visible'))
            self.assertFalse(self.item('publicSearchConsent').property('checked'))
            self.assertEqual(before,(composer.height(),scene.height(),scene.property('sceneWidth')))
            QTest.keyClick(self.window,Qt.Key_Escape)
            self.wait(lambda: not composer.property('advanced'))
        self.item('requestInput').setProperty('text','Borrador')
        composer.setProperty('selectedAttachment','file:///test.txt')
        self.item('tool_chat').click()
        self.assertEqual(composer.property('selectedAttachment'),'')
        self.assertEqual(self.item('requestInput').property('text'),'')

    def test_grouping_uses_root_and_parent_never_titles(self):
        rows = [dict(id=k,chatId=root,title='Igual',previousJob=parent,turn=2 if parent else 1)
                for k,root,parent in [('c','a','a'),('d','d',None),('b','a','a'),('a','a',None)]]
        groups = group_threads(rows)
        self.assertEqual([g['id'] for g in groups],['a','d'])
        self.assertEqual([r['id'] for r in groups[0]['turns']],['c','b','a'])
        for row in groups[0]['turns'][:2]:
            self.assertIn('Desde el mensaje 1',row['branchLabel'])
        self.assertNotIn('branchLabel',rows[0])

    def test_history_switch_selection_and_new_chat(self):
        service = self.fixture.service
        ids = []
        for parent in [False,True,False]:
            job=service.create('Mensaje idéntico',documents='off',continue_from=ids[0] if parent else None)
            service.run(job)
            ids.append(job)
        self.bridge.refreshHistory()
        self.wait(lambda: len(self.bridge.threads)==2)
        for job in ids:
            self.window.setProperty('section',1)
            QTest.qWait(40)
            self.bridge.selectJob(job)
            self.wait(lambda: self.bridge.current['id']==job)
            self.assertEqual(self.bridge.current['chatId'],ids[0] if job==ids[1] else job)
            self.window.setProperty('section',0)
        self.item('newChat').click()
        self.assertFalse(self.bridge.current['id'])
        self.assertEqual(len(service.history_index()),3)

    def test_markdown_escapes_resources_html_and_code(self):
        js = QJSEngine()
        js.evaluate((visual.ROOT/'ui/components/Answer.js').read_text(encoding='utf-8-sig').replace('.pragma library',''))
        payload = '# Título\n**nota**\n- ejemplo\n<img src="file:///private">\n~~~\n<script>0</script>\n~~~'
        rendered = js.evaluate('render('+json.dumps(payload)+')').toString()
        for expected in ('<b>nota</b>','<code>','• ejemplo','&lt;script&gt;','&lt;img'):
            self.assertIn(expected,rendered)
        self.assertNotIn('<img',rendered)
        self.assertNotIn('<script',rendered)

    def test_lift_aligned_after_resize_and_return(self):
        scene=self.item('buildingScene')
        scene.setProperty('liveTransfers',True)
        courier=self.item('transferRobot')
        for key in ['a','b']:
            scene.setProperty('transferState',{'id':'visual','status':'running',
                'tasks':[{'execution':{'id':'child'},'quality':{'agent':'data.analyst'}}],
                'timeline':[{'key':key,'source':'child:quality','event':'inference.started',
                             'payload':{'phase':'review','version':1}}]})
        self.assertTrue(courier.property('travelling'))
        self.window.resize(1220,760)
        self.wait(lambda: courier.property('position').x()==535)
        self.assertAlmostEqual(courier.x()+courier.width()/2,scene.property('offsetX')+535*scene.property('scaleX'),delta=1)
        self.assertFalse(self.item('robot_data').isVisible())
        self.wait(lambda: not courier.property('travelling'))
        self.assertTrue(self.item('robot_data').isVisible())

    def test_export_and_open_verified_pdf_without_launching_external_apps(self):
        service=self.fixture.service
        service.root=Path(self.tmp.name)
        job=service.create('Explica una matriz',documents='off')
        service.run(job)
        pdf=service.export_result(job,'pdf')
        record=service.export_result(job,'json')
        self.assertIn('Respuesta de prueba.',Path(record['path']).read_text(encoding='utf-8'))
        self.bridge.selectJob(job)
        self.wait(lambda: self.bridge.current['id']==job)
        with patch('src.desktop.bridge.QDesktopServices.openUrl',return_value=True) as open_url:
            self.bridge.existingPdf(False)
            self.wait(lambda: open_url.called)
            self.assertEqual(Path(open_url.call_args.args[0].toLocalFile()),Path(pdf['path']))
            self.bridge.openExports()
            self.assertEqual(Path(open_url.call_args.args[0].toLocalFile()),Path(pdf['path']).parent)
        self.item('executionPanel').setProperty('tab',1)
        QTest.qWait(90)
        self.assertTrue(self.item('openExportsButton').isVisible())
        self.assertTrue(self.item('formattedAnswer').isVisible())

    def test_sections_and_minimize_restore(self):
        for size in [(1100,700),(1920,1080)]:
            self.window.resize(*size)
            for section in [1,2,3,4,5,0]:
                self.window.setProperty('section',section)
                QTest.qWait(35)
                self.assertFalse(self.window.grabWindow().isNull())
        self.window.showMinimized()
        QTest.qWait(60)
        self.assertFalse(self.item('robot_core').property('animating'))
        self.window.showNormal()
        QTest.qWait(60)
        self.assertTrue(self.item('robot_core').property('animating'))

    def test_motion_button_stays_in_bounds(self):
        from PySide6.QtCore import QPointF
        for width,height in [(1100,700),(1220,760),(1440,900),(1680,1000),(1920,1080)]:
            self.window.resize(width,height)
            self.window.setProperty('navCollapsed',False)
            for busy in [True,False]:
                self.bridge._busy=busy
                self.bridge.changed.emit()
                QTest.qWait(70)
                button=self.item('motionToggle')
                bottom=button.mapToScene(QPointF(0,button.height())).y()
                self.assertLessEqual(bottom,height-8,(width,height,busy))

