"""Regression tests. All API responses mocked; no calls, no API key, no production DB."""
import unittest
import datetime as dt
import json
from unittest.mock import patch
from bot import Bot
from train import huan_luyen
from nlp import bay_gio, tach
from llm import Gemini, FIELDS

def plan(action, **kw):
    p={k:0 if k=='task_id' else '' for k in FIELDS}; p.update(action=action,**kw); return p

class FakeGemini:
    enabled=True
    error=''
    def __init__(self, plans): self.plans=list(plans); self.calls=[]
    def interpret(self,*args): self.calls.append(args); return self.plans.pop(0) if self.plans else None

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.model=huan_luyen()
    def setUp(self):
        self.b=Bot(':memory:',model=self.model,chu='alice')
        self.today=bay_gio().date(); self.tomorrow=self.today+dt.timedelta(days=1)
        for name,day,time,priority,done,user,no in (
            ('ăn sáng',self.today,'00:00','Cao',0,'alice',1),
            ('đi tập thể dục',self.tomorrow,'15:00','Trung bình',0,'alice',2),
            ('nộp bài tập java',self.today,'12:00','Cao',1,'alice',3),
            ('bí mật Bob',self.today,'23:59','Cao',0,'bob',1),
        ):
            self.b.chay('INSERT INTO viec(ten,ngay,gio,uu_tien,xong,chu,so) VALUES(?,?,?,?,?,?,?)',(name,day.isoformat(),time,priority,done,user,no))
    def tearDown(self): self.b.db.close()
    def test_pending_only(self):
        r=self.b.tra_loi('danh sách công việc cần làm là gì')
        self.assertIn('ăn sáng',r); self.assertIn('đi tập thể dục',r); self.assertNotIn('java',r); self.assertNotIn('bí mật',r)
    def test_completed_only(self):
        r=self.b.tra_loi('việc đã hoàn thành là gì'); self.assertIn('java',r); self.assertNotIn('ăn sáng',r)
    def test_all(self):
        r=self.b.tra_loi('xem tất cả deadline'); self.assertIn('java',r); self.assertIn('ăn sáng',r)
    def test_count(self):
        r=self.b.tra_loi('có bao nhiêu việc chưa hoàn thành'); self.assertIn('2 công việc',r); self.assertNotIn('ăn sáng',r)
    def test_date_followup(self):
        self.assertIn('ăn sáng',self.b.tra_loi('hôm nay có deadline gì'))
        r=self.b.tra_loi('thế còn ngày mai?'); self.assertIn('đi tập thể dục',r); self.assertNotIn('ăn sáng',r)
    def test_overdue(self):
        r=self.b.tra_loi('việc nào quá hạn'); self.assertIn('ăn sáng',r); self.assertNotIn('java',r)
    def test_urgent_only_one(self):
        r=self.b.tra_loi('việc nào cần làm trước'); self.assertIn('ăn sáng',r); self.assertNotIn('đi tập thể dục',r)
    def test_query_named_and_priority(self):
        self.assertIn('java',self.b.tra_loi('tìm deadline bài tập java'))
        r=self.b.tra_loi('việc nào ưu tiên cao'); self.assertIn('ăn sáng',r); self.assertNotIn('java',r)
    def test_status_question_not_mutation(self):
        r=self.b.tra_loi('hoàn thành việc 1 chưa?'); self.assertIn('Không',r); self.assertEqual(self.b.ds('so=1')[0][5],0)
    def test_local_mutations(self):
        self.b.tra_loi('thêm báo cáo AI thứ sáu 8 giờ sáng'); self.assertIn('báo cáo AI',[r[1] for r in self.b.ds()])
        self.b.tra_loi('sửa việc 2 sang 19h'); self.assertEqual(self.b.ds('so=2')[0][3],'19:00')
        self.b.tra_loi('hoàn thành việc 2'); self.assertEqual(self.b.ds('so=2')[0][5],1)
        self.b.tra_loi('xóa việc 2'); self.assertFalse(self.b.ds('so=2'))
    def test_llm_context_update(self):
        g=FakeGemini([plan('sua',task_id=2,time='17:00')]); self.b.gemini=g
        self.b.tra_loi('ngày mai có việc gì')
        r=self.b.tra_loi('dời việc đó sang 17h'); self.assertIn('17:00',r); self.assertEqual(self.b.ds('so=2')[0][3],'17:00')
        self.assertEqual(self.b.last_engine,'ML + Gemini'); self.assertIn('confidence',g.calls[0][2])
    def test_llm_create_and_followup(self):
        g=FakeGemini([plan('them',name='đọc tài liệu'),plan('them',name='đọc tài liệu',date=self.tomorrow.isoformat(),time='20:00')]); self.b.gemini=g
        self.assertIn('ngày',self.b.tra_loi('ghi giúp mình đọc tài liệu'))
        self.assertIn('đọc tài liệu',self.b.tra_loi('mai 20h')); self.assertIn('đọc tài liệu',[x[1] for x in self.b.ds()])
    def test_llm_write_guard(self):
        self.b.gemini=FakeGemini([plan('xoa',task_id=1)])
        self.b.tra_loi('tìm deadline ăn sáng'); self.assertTrue(self.b.ds('so=1'))
    def test_llm_invalid_time(self):
        self.b.gemini=FakeGemini([plan('sua',task_id=1,time='99:00')])
        self.assertIn('chưa hợp lệ',self.b.tra_loi('sửa việc 1 giờ 99:00')); self.assertEqual(self.b.ds('so=1')[0][3],'00:00')
    def test_llm_deletion_confirmation(self):
        self.b.gemini=FakeGemini([plan('xoa',target='ăn sáng')])
        self.assertIn('đồng ý',self.b.tra_loi('xóa ăn sáng')); self.assertTrue(self.b.ds('so=1'))
        self.b.tra_loi('đồng ý'); self.assertFalse(self.b.ds('so=1'))
        self.assertEqual(self.b.db.execute("SELECT count(*) FROM viec WHERE chu='bob'").fetchone()[0],1)
    def test_api_failure(self):
        self.b.gemini=FakeGemini([None])
        self.assertIn('ăn sáng',self.b.tra_loi('tìm deadline ăn sáng')); self.assertIn('không khả dụng',self.b.last_engine)
    def test_time_parser(self):
        e=tach('thêm báo cáo 8h 30/12'); self.assertEqual(e['gio'],'08:00'); self.assertTrue(e['ngay'].endswith('12-30'))
    def test_api_http_payload(self):
        class Resp:
            def __enter__(self): return self
            def __exit__(self,*a): pass
            def read(self): return json.dumps({'candidates':[{'content':{'parts':[{'text':json.dumps(plan('hoi_dap',reply='Chào bạn'))}]}}]}).encode()
        with patch('urllib.request.urlopen',return_value=Resp()) as call:
            g=Gemini('test-key'); result=g.interpret('chào',bay_gio(),{'intent':'khac','confidence':0.5})
            self.assertEqual(result['action'],'hoi_dap'); req=call.call_args.args[0]; self.assertNotIn('test-key',req.full_url)
            payload=json.loads(req.data); self.assertEqual(payload['generationConfig']['responseMimeType'],'application/json')
            self.assertNotIn('test-key',req.data.decode())
if __name__=='__main__': unittest.main()
