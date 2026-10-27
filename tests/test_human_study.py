"""Study preparation and answer validation regressions; no human labels fabricated."""
import copy
import unittest
from clarify_video.human_study import select_study, preview_windows, public_case, validate_export


class HumanStudyTests(unittest.TestCase):
    def test_selection_is_fresh_balanced_and_deterministic(self):
        rows=[{'qid':i,'vid':f'video{i}_0_150','duration':150,'query':'event','relevant_windows':[[0,10]]} for i in range(60)]
        selected=select_study(rows, rows[:2], {'video2','video3'}, seed=405)
        self.assertEqual(selected,select_study(rows,rows[:2],{'video2','video3'},seed=405))
        self.assertEqual(len(selected),21)
        self.assertEqual(len({r['source_video_id'] for r in selected}),21)
        self.assertFalse({r['source_video_id'] for r in selected}&{'video0','video1','video2','video3'})
        for arm in ['direct','gap','learned']:
            self.assertEqual(sum(r['role']=='study' and r['condition']==arm for r in selected),6)
        self.assertEqual([r['role'] for r in selected[:3]],['practice']*3)

    def test_previews_cover_early_middle_late_and_short_intervals(self):
        windows=preview_windows(10,40)
        self.assertEqual(windows[0],[10,14])
        self.assertEqual(windows[-1],[36,40])
        self.assertEqual(windows[1],[23,27])
        self.assertEqual(preview_windows(10,12),[[10,12]])
        with self.assertRaises(ValueError):preview_windows(10,9)

    def case(self,action='ask',role='study'):
        return {'case_id':'S01','role':role,'condition':'learned','action':action,'qid':123,'vid':'private_vid',
                'source_video_id':'private','query':'Find the person cooking.','duration':150,'references':[[0,10]],
                'probability':.99,'choices':[{'id':'A','start':0,'end':10,'score':.9},
                                          {'id':'B','start':20,'end':30,'score':.8}]}

    def test_public_payload_hides_answers_scores_arms_and_unoffered_candidates(self):
        row=self.case('answer'); public=public_case(row)
        self.assertEqual([c['id'] for c in public['choices']],['A'])
        text=str(public)
        for hidden in ['references','probability','score','condition','qid','private_vid','source_video_id']:
            self.assertNotIn(hidden,text)
        asked=public_case(self.case())
        self.assertEqual(len(asked['choices']),2)
        self.assertEqual(asked['choices'][0]['previews'],[[0,4],[3,7],[6,10]])

    def payload(self):
        return {'schema_version':1,'run_id':'human-comparison-v3','revision':'fixed',
                'cases':[public_case(self.case())]}

    def answers(self):
        return {'schema_version':1,'run_id':'human-comparison-v3','revision':'fixed','label_source':'human_manual_review',
                'total_cases':1,'completed_count':1,'records':[{'case_id':'S01','role':'study','action':'ask',
                'started_at':'2026-09-26T00:00:00Z','completed_at':'2026-09-26T00:00:10Z',
                'active_ms':9000,'resume_count':0,'choice':'B','clarity':'clear','status':'completed'}]}

    def test_export_accepts_actual_answers_but_rejects_qa_by_default(self):
        data=self.answers(); result=validate_export(data,self.payload())
        self.assertEqual(result['completed_study'],1)
        data['label_source']='qa_synthetic'
        with self.assertRaises(ValueError):validate_export(data,self.payload())
        self.assertEqual(validate_export(data,self.payload(),allow_qa=True)['label_source'],'qa_synthetic')

    def test_export_rejects_wrong_revision_unknown_choices_and_invalid_timing(self):
        for field,value in [('choice','C'),('active_ms',-1),('active_ms',float('nan')),('resume_count',-1),
                            ('role','practice'),('action','answer'),('completed_at','2025-01-01T00:00:00Z')]:
            bad=self.answers();bad['records'][0][field]=value
            with self.assertRaises(ValueError,msg=field):validate_export(bad,self.payload())
        bad=self.answers();bad['revision']='changed'
        with self.assertRaises(ValueError):validate_export(bad,self.payload())
        bad=self.answers();bad['records'].append(copy.deepcopy(bad['records'][0]))
        with self.assertRaises(ValueError):validate_export(bad,self.payload())
        bad=self.answers();bad['completed_count']=0
        with self.assertRaises(ValueError):validate_export(bad,self.payload())

    def test_missing_earlier_case_cannot_be_skipped(self):
        payload=self.payload(); practice=copy.deepcopy(payload['cases'][0]);practice.update(case_id='P01',role='practice')
        payload['cases'].insert(0,practice)
        bad=self.answers();bad['total_cases']=2
        with self.assertRaises(ValueError):validate_export(bad,payload)
