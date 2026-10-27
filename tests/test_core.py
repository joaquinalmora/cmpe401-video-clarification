import math
import unittest

from clarify_video.data import choose_sample, source_video_id
from clarify_video.metrics import evaluate, normalize_candidates, temporal_iou


class TemporalMetricsTests(unittest.TestCase):
    def test_overlap_and_disjoint(self):
        self.assertEqual(temporal_iou([2, 6], [2, 6]), 1)
        self.assertEqual(temporal_iou([0, 2], [3, 5]), 0)
        self.assertAlmostEqual(temporal_iou([0, 4], [2, 6]), 1/3)

    def test_invalid_reference_is_rejected(self):
        for interval in ([2, 2], [4, 1], [0, math.nan]):
            with self.assertRaises(ValueError):
                temporal_iou(interval, [0, 1])

    def test_clips_bounds_and_filters_invalid_predictions(self):
        rows = normalize_candidates([[-1, 5, .4], [10, 25, .8], [3, 2, .9], [0, 5, math.nan]], 20)
        self.assertEqual([(r['start'],r['end']) for r in rows], [(10,20),(0,5)])
        self.assertEqual([r['rank'] for r in rows], [1,2])

    def test_multi_target_and_incomplete_coverage(self):
        rows = [
            {'references':[[0,2],[8,10]], 'candidates':normalize_candidates([[8,10,.9]],10)},
            {'references':[[0,2]], 'candidates':normalize_candidates([[8,10,.9],[0,2,.8]],10)},
        ]
        result = evaluate(rows, expected_count=3)
        self.assertEqual(result['completed_queries'],2)
        self.assertEqual(result['recall_at_1_iou_0_5_completed'],.5)
        self.assertEqual(result['recall_at_3_iou_0_5_completed'],1)
        self.assertAlmostEqual(result['recall_at_1_iou_0_5_all_planned'],1/3)

    def test_no_completed_results_is_not_zero_measured_accuracy(self):
        result = evaluate([], expected_count=3)
        self.assertIsNone(result['recall_at_1_iou_0_5_completed'])
        self.assertEqual(result['coverage'],0)


class SamplingTests(unittest.TestCase):
    def test_source_id_can_contain_underscores(self):
        self.assertEqual(source_video_id('abc_def_60.0_210.0'),'abc_def')

    def test_stable_sample_keeps_source_videos_separate(self):
        rows = [{'qid':i,'vid':f'source_{i//2}_60.0_210.0','duration':150} for i in range(12)]
        first = choose_sample(rows,3,401,excluded_sources={'source_0'})
        second = choose_sample(list(reversed(rows)),3,401,excluded_sources={'source_0'})
        self.assertEqual(first,second)
        sources=[source_video_id(r['vid']) for r in first]
        self.assertEqual(len(set(sources)),3)
        self.assertNotIn('source_0',sources)

    def test_unavailable_sample_size_fails_explicitly(self):
        with self.assertRaises(ValueError):
            choose_sample([],1,401)


if __name__=='__main__':
    unittest.main()
