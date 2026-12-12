"""Visual and motion regressions. Offline fixtures never reach live databases."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest

from test_pilot10 import HAS_QT, ServiceFixture, empty_job, event
from src.desktop.state import project

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT/'assets/pilot10b'
if HAS_QT:
    from PySide6.QtCore import QObject, QPointF, Qt, qInstallMessageHandler
    from PySide6.QtGui import QGuiApplication, QImage
    from PySide6.QtQml import QJSEngine
    from PySide6.QtTest import QTest
    from shiboken6 import delete


@unittest.skipUnless(HAS_QT, 'Requires requirements-ui.txt')
class ArtTests(unittest.TestCase):
    def test_all_rooms_and_transparent_robot_atlases_have_consistent_dimensions(self):
        manifest = json.loads((ART/'manifest.json').read_text())
        self.assertEqual(len(manifest['departments']),11)
        for area in manifest['departments']:
            robot = QImage(str(ART/f'robots/{area}.png'))
            room = QImage(str(ART/f'rooms/{area}.png'))
            with self.subTest(area=area):
                self.assertEqual((robot.width(),robot.height()),(256,960))
                self.assertEqual(robot.pixelColor(0,0).alpha(),0)
                self.assertEqual(room.height(),143)
                self.assertFalse(room.isNull())
        self.assertLess(sum(p.stat().st_size for p in ART.rglob('*.png')),500_000)

    def test_robots_have_unique_silhouettes_not_only_recolored_pixels(self):
        silhouettes = set()
        for path in (ART/'robots').glob('*.png'):
            robot = QImage(str(path))
            mask = bytes(robot.pixelColor(x,y).alpha() for y in range(80) for x in range(64))
            silhouettes.add(hashlib.sha256(mask).digest())
        self.assertEqual(len(silhouettes),11)

    def test_each_active_pose_has_multiple_frames_and_static_pause(self):
        for path in (ART/'robots').glob('*.png'):
            atlas = QImage(str(path))
            for row in range(1,8):
                with self.subTest(robot=path.stem,row=row):
                    self.assertNotEqual(atlas.copy(0,row*80,64,80),atlas.copy(64,row*80,64,80))
            self.assertEqual(atlas.copy(0,8*80,64,80),atlas.copy(64,8*80,64,80))


@unittest.skipUnless(HAS_QT, 'Requires requirements-ui.txt')
class DesktopVisualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ['QT_QPA_PLATFORM']='offscreen'
        if os.name=='nt': os.environ['QT_QPA_FONTDIR']=str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts')
        cls.app=QGuiApplication.instance() or QGuiApplication([])

    def setUp(self):
        from pilot10 import create_app
        self.tmp=tempfile.TemporaryDirectory()
        self.fixture=ServiceFixture(Path(self.tmp.name))
        self.fixture.service.nodes=lambda: []
        self.messages=[]
        self.previous=qInstallMessageHandler(lambda kind,context,text:self.messages.append(text))
        self.app,self.engine,self.bridge=create_app(service_factory=lambda:self.fixture.service)
        self.assertTrue(self.engine.rootObjects(),self.messages)
        self.window=self.engine.rootObjects()[0]
        self.wait(lambda:self.bridge.ready)

    def tearDown(self):
        self.window.close()
        self.bridge.shutdown()
        delete(self.engine)
        qInstallMessageHandler(self.previous)
        self.tmp.cleanup()
        self.assertEqual(self.messages,[])

    def wait(self,predicate,timeout=5000):
        end=time.monotonic()+timeout/1000
        while time.monotonic()<end:
            self.app.processEvents()
            if predicate(): return
            QTest.qWait(10)
        self.fail('Qt condition timed out')

    def item(self,name):
        item=self.window.findChild(QObject,name)
        # Repeater delegates have a visual parent but may lack QObject ownership.
        if item is None:
            def visual_child(parent):
                if parent.objectName()==name: return parent
                for child in parent.childItems():
                    found=visual_child(child)
                    if found is not None: return found
                return None
            item=visual_child(self.window.contentItem())
        self.assertIsNotNone(item,name)
        return item

    def test_state_policy_has_no_fabricated_activity_and_distinct_actions(self):
        engine=QJSEngine()
        engine.evaluate((ROOT/'ui/components/RobotMotion.js').read_text().replace('.pragma library',''))
        rows=[]
        for state in ('idle','planning','processing','retrieving','awaiting_review','reviewing','correcting','completed','paused','error'):
            value=engine.evaluate(f'pose("{state}")').toVariant()
            rows.append(value['row'])
        self.assertEqual(len(set(rows)),10)
        self.assertFalse(engine.evaluate('pose("unknown").moving').toBool())
        self.assertFalse(engine.evaluate('isWorking("idle")').toBool())
        self.assertFalse(engine.evaluate('isWorking("awaiting_review")').toBool())
        self.assertEqual(engine.evaluate('displayState("idle","paused",true)').toString(),'paused')
        self.assertEqual(engine.evaluate('displayState("idle","paused",false)').toString(),'idle')
        self.assertEqual(engine.evaluate('displayState("completed","paused",true)').toString(),'completed')

    def test_real_projection_drives_quality_and_delivery_not_a_demo_clock(self):
        state=empty_job('running')
        state['plan']={'mode':'specialized','steps':[{'area':'development','objective':'Código','depends_on':[]}]}
        state['tasks']=[{'execution':{'id':'job:1','status':'executed','tasks':[{'agent':'development.programmer'}],'events':[]},
                         'quality':{'id':'job:1','status':'running','agent':'development.programmer','events':[event('inference.started',1,{'phase':'review','agent':'quality.reviewer'})],'versions':[],'findings':[]}}]
        projected=project(state)
        self.item('buildingScene').setProperty('states',projected['departmentStates'])
        self.assertEqual(self.item('robot_quality').property('activityState'),'reviewing')
        self.assertEqual(self.item('robot_development').property('activityState'),'awaiting_review')
        self.assertEqual(self.item('robot_research').property('activityState'),'idle')
        self.assertTrue(self.item('robot_quality').property('working'))
        self.assertFalse(self.item('robot_development').property('working'))

    def test_animation_freezes_when_hidden_reduced_or_paused_and_finishes_once(self):
        robot=self.item('robot_core')
        robot.setProperty('activityState','processing')
        self.wait(lambda:robot.property('frame')>0)
        self.window.setProperty('motionEnabled',False)
        self.assertFalse(robot.property('animating'))
        frozen=robot.property('frame'); QTest.qWait(300)
        self.assertEqual(robot.property('frame'),frozen)
        self.window.setProperty('motionEnabled',True)
        robot.setProperty('activityState','paused')
        self.assertFalse(robot.property('animating'))
        robot.setProperty('activityState','completed')
        self.wait(lambda:robot.property('frame')==3)
        self.assertFalse(robot.property('animating'))
        robot.setProperty('activityState','reviewing')
        self.window.setProperty('section',1)
        self.assertFalse(robot.property('animating'))
        self.window.setProperty('section',0)
        self.assertTrue(robot.property('animating'))

    def test_resolutions_and_advanced_composer_keep_all_rooms_reachable(self):
        manifest=json.loads((ART/'manifest.json').read_text())
        scene=self.item('buildingScene')
        for width,height in ((1220,760),(1440,900),(1680,1000),(1920,1080)):
            self.window.setWidth(width); self.window.setHeight(height); QTest.qWait(80)
            self.assertLessEqual(scene.property('contentHeight'),scene.height()+1)
            for area in manifest['departments']:
                room=self.item('room_'+area)
                self.assertGreaterEqual(room.width(),120)
                self.assertGreaterEqual(room.height(),65)
                self.assertLessEqual(room.y()+room.height(),scene.property('contentHeight'))
            self.assertFalse(self.window.grabWindow().isNull())
        self.window.setWidth(1100);self.window.setHeight(700)
        # The composer remains usable; only the building scrolls when expanded.
        request=self.item('requestInput')
        composer=request
        while composer is not None and composer.metaObject().indexOfProperty('advanced')<0:
            composer=composer.parent()
        self.assertIsNotNone(composer)
        composer.setProperty('advanced',True);QTest.qWait(80)
        self.assertGreater(scene.property('contentHeight'),scene.height())
        self.assertGreater(request.height(),40)
        room=self.item('room_productivity')
        room.forceActiveFocus();QTest.qWait(20)
        position=room.mapToItem(scene,QPointF(room.width()/2,room.height()/2))
        self.assertGreaterEqual(position.y(),0)
        self.assertLessEqual(position.y(),scene.height())

    def test_robot_keyboard_card_and_existing_plan_version_inspectors(self):
        job=self.fixture.service.create('Prueba visual aislada',documents='off')
        self.fixture.service.run(job)
        self.bridge.selectJob(job)
        self.wait(lambda:self.bridge.current['id']==job)
        self.item('room_core').forceActiveFocus()
        QTest.keyClick(self.window,Qt.Key_Return);QTest.qWait(50)
        self.assertTrue(self.window.property('robotCardVisible'))
        self.assertTrue(self.item('robotContextCard').isVisible())
        self.bridge.showPlan()
        self.assertTrue(self.bridge.inspector['text'])
        self.assertTrue(self.bridge.inspector['technical'])
        self.assertIsNotNone(self.item('stepPause'))
        self.assertGreater(len(self.bridge.current['versions']),0)
        self.assertTrue(self.bridge.current['activity'])


if __name__=='__main__': unittest.main()
