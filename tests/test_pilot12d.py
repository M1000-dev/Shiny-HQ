"""Offline transfer validation; no inference or production database access."""
import json
import unittest
from pathlib import Path
import test_pilot10b as baseline
from PySide6.QtQml import QJSEngine
from PySide6.QtTest import QTest

class TransferTests(unittest.TestCase):
    setUpClass = classmethod(lambda cls: baseline.DesktopVisualTests.setUpClass())
    setUp = baseline.DesktopVisualTests.setUp
    tearDown = baseline.DesktopVisualTests.tearDown
    wait = baseline.DesktopVisualTests.wait
    item = baseline.DesktopVisualTests.item

    def state(self, number=1):
        return {'id':'fixture', 'status':'running', 'tasks':[{'execution':{'id':'child'},'quality':{'agent':'development.programmer'}}], 'timeline':[{'key':str(number),'source':'child:quality','event':'inference.started','payload':{'phase':'review','version':number}}]}

    def test_baseline_duplicates_history_and_disabled_are_consumed(self):
        js=QJSEngine()
        js.evaluate(Path('ui/components/Transfers.js').read_text().replace('.pragma library',''))
        js.evaluate('var c=tracker()')
        def consume(state,enabled=True):
            return js.evaluate('consume(c,'+json.dumps(state)+','+str(enabled).lower()+')').toVariant()
        self.assertIsNone(consume(self.state()))
        self.assertIsNone(consume(self.state()))
        self.assertEqual(consume(self.state(2))['from'],'development')
        self.assertIsNone(consume(self.state(2)))
        self.assertIsNone(consume(self.state(3),False))
        self.assertIsNone(consume(self.state(3)))
        history=self.state(4);history['status']='reviewed_no_blockers'
        self.assertIsNone(consume(history))
        other=self.state(5);other['id']='other'
        self.assertIsNone(consume(other))

    def test_correction_and_approved_dependency(self):
        js=QJSEngine();js.evaluate(Path('ui/components/Transfers.js').read_text().replace('.pragma library',''))
        js.evaluate('var c=tracker();consume(c,{id:"fixture",timeline:[]},true)')
        state=self.state(2);state['timeline'][0]['payload']['phase']='draft'
        value=js.evaluate('consume(c,'+json.dumps(state)+',true)').toVariant()
        self.assertEqual((value['from'],value['to']),('quality','development'))
        state['timeline']=[{'key':'a','event':'task.created','payload':{'step':1,'agent':'development.programmer'}},{'key':'b','event':'task.reviewed','payload':{'step':1}},{'key':'c','event':'task.created','payload':{'step':2,'agent':'security.reviewer','depends_on':[1]}}]
        value=js.evaluate('consume(c,'+json.dumps(state)+',true)').toVariant()
        self.assertEqual((value['from'],value['to']),('development','security'))

    def test_visual_single_robot_cleanup_and_return(self):
        scene=self.item('buildingScene'); scene.setProperty('liveTransfers',True)
        scene.setProperty('transferState',self.state())
        courier=self.item('transferRobot')
        self.assertFalse(courier.property('travelling'))
        scene.setProperty('transferState',self.state(2));QTest.qWait(100)
        self.assertTrue(courier.property('travelling'))
        self.assertFalse(self.item('robot_development').isVisible())
        self.window.grabWindow().save('logs/pilot12d_transfer.png')
        scene.setProperty('motionEnabled',False)
        self.assertFalse(courier.property('travelling'))
        self.assertTrue(self.item('robot_development').isVisible())
        scene.setProperty('motionEnabled',True)
        self.assertFalse(courier.property('travelling'))
        scene.setProperty('transferState',self.state(3))
        self.wait(lambda:not courier.property('travelling'))
        self.assertTrue(self.item('robot_development').isVisible())
        scene.setProperty('transferState',self.state(4))
        self.window.setProperty('section',1)
        self.assertFalse(courier.property('travelling'))
