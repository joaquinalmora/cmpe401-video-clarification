import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from clarify_video.interaction import analyze_interaction, RUN_ID


class InteractionAnalysisTests(unittest.TestCase):
    def test_export_counts_and_identity_cannot_silently_misrepresent_a_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'outputs'/RUN_ID).mkdir(parents=True)
            (root/'reports'/RUN_ID).mkdir(parents=True)
            (root/'outputs'/RUN_ID/'data.json').write_text(json.dumps({'revision':'revision','cases':[{'case_id':'F01'}]}))
            row={'case_id':'F01','references':[[70,90]],'choices':[{'id':'A','start':10,'end':30},{'id':'B','start':70,'end':90}],
                 'decisions':{'direct':'answer','always':'ask','gap':'ask'}}
            (root/'reports'/RUN_ID/'predictions.json').write_text(json.dumps({'rows':[row]}))
            record={'case_id':'F01','initial':{'target_clear':'yes','top1':'no'},'initial_saved_at':'2026-09-21T00:00:00Z','completed_at':'2026-09-21T00:01:00Z','choice':'B'}
            answers={'schema_version':1,'run_id':RUN_ID,'revision':'revision','label_source':'human_manual_review','total_cases':1,'completed_count':1,'records':[record]}
            path=root/'answers.json'
            with patch('clarify_video.interaction.ROOT',root):
                path.write_text(json.dumps(answers))
                result=analyze_interaction(path)
                self.assertEqual(result['totals']['always']['reference_hits'],1)
                for key,value in [('completed_count',0),('label_source','qa_synthetic'),('revision','other'),('total_cases',6)]:
                    bad=dict(answers,**{key:value});path.write_text(json.dumps(bad))
                    with self.subTest(key=key),self.assertRaises(ValueError):analyze_interaction(path)
