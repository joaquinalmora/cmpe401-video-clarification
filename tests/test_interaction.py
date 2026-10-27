import unittest
from clarify_video.interaction import select_fresh_rows, select_choices, policy_decisions, public_case, compare_answer

class InteractionTests(unittest.TestCase):
    def test_excludes_whole_prior_and_validation_sources(self):
        rows=[{'qid':i,'vid':f'{s}_0.0_150.0','duration':150,'query':'test'} for i,s in enumerate(['old','val','fresh1','fresh2'])]
        sample=select_fresh_rows(rows,[rows[1]],{'old'},count=2,seed=402)
        self.assertEqual({x['source_video_id'] for x in sample},{'fresh1','fresh2'})
        with self.assertRaises(ValueError): select_fresh_rows(rows,[rows[1]],{'old'},count=3)

    def test_choices_preserve_top_result_and_remove_near_duplicates(self):
        raw=[{'start':10,'end':30,'score':.8,'rank':1},{'start':11,'end':29,'score':.79,'rank':2},{'start':70,'end':90,'score':.7,'rank':3}]
        choices=select_choices(raw)
        self.assertEqual([c['rank'] for c in choices],[1,3])
        self.assertEqual([c['id'] for c in choices],['A','B'])
        self.assertEqual(raw[0].get('id'),None)

    def test_policy_uses_scores_not_target_or_future_answer(self):
        choices=[{'id':'A','score':.8},{'id':'B','score':.75}]
        self.assertEqual(policy_decisions(choices,.08),{'direct':'answer','always':'ask','gap':'ask'})
        self.assertEqual(policy_decisions([choices[0]],.08)['always'],'answer')
        self.assertEqual(policy_decisions([choices[0],{'id':'B','score':.1}],.08)['gap'],'answer')

    def test_public_payload_never_reveals_annotation_windows_or_scores(self):
        row={'case_id':'F01','query':'Person cooking','source_video_id':'x','qid':1,'vid':'x_0_150','duration':150,
             'references':[[10,20]],'decisions':{'direct':'answer','always':'ask','gap':'answer'},
             'choices':[{'id':'A','start':10,'end':20,'score':.9,'rank':1}]}
        result=public_case(row)
        self.assertNotIn('references',result)
        self.assertNotIn('decisions',result)
        self.assertNotIn('score',result['choices'][0])
        self.assertEqual(result['choices'][0]['start'],10)

    def test_none_and_unsure_are_not_successes_or_oracle_substitutions(self):
        row={'references':[[70,90]],'choices':[{'id':'A','start':10,'end':30,'score':.8},{'id':'B','start':70,'end':90,'score':.75}],
             'decisions':{'direct':'answer','always':'ask','gap':'ask'}}
        result=compare_answer(row,'B')
        self.assertFalse(result['direct']['reference_hit']);self.assertTrue(result['always']['reference_hit'])
        self.assertEqual(compare_answer(row,'neither')['always']['outcome'],'abstain')
        self.assertIsNone(compare_answer(row,'unsure')['gap']['reference_hit'])
        with self.assertRaises(ValueError): compare_answer(row,'C')
