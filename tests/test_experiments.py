import unittest

from clarify_video.experiments import diagnose, split_training_rows


def row(qid, source, windows=None):
    return {'qid': qid, 'vid': f'{source}_0.0_150.0', 'duration': 150,
            'query': 'An event', 'relevant_windows': windows or [[20, 40]]}


class ExperimentTests(unittest.TestCase):
    def test_split_excludes_entire_validation_sources_and_is_stable(self):
        rows = [row(i, f'source_{i // 2}') for i in range(20)]
        val = [row(90, 'source_0')]
        first = split_training_rows(rows, val, 3, 2, 401)
        self.assertEqual(first, split_training_rows(list(reversed(rows)), val, 3, 2, 401))
        train, dev = first['train'], first['dev']
        sources = [r['source_video_id'] for r in train + dev]
        self.assertEqual(len(set(sources)), 5)
        self.assertNotIn('source_0', sources)
        self.assertEqual((len(train), len(dev)), (3, 2))

    def test_split_does_not_silently_shrink_or_allow_empty_partitions(self):
        for train_count, dev_count in [(0, 1), (1, 0), (4, 2)]:
            with self.assertRaises(ValueError):
                split_training_rows([row(1, 'a')], [], train_count, dev_count, 401)

    def test_duplicate_query_ids_fail_closed(self):
        with self.assertRaises(ValueError):
            split_training_rows([row(1, 'a'), row(1, 'b')], [], 1, 1, 401)

    def test_diagnostic_distinguishes_rank_from_candidate_failure(self):
        candidates = [{'start': 50, 'end': 70, 'score': .9, 'rank': 1},
                      {'start': 20, 'end': 40, 'score': .8, 'rank': 2}]
        result = diagnose({'references': [[20, 40]], 'candidates': candidates})
        self.assertEqual(result['category'], 'top3_ranking_error')
        self.assertEqual(result['first_matching_rank'], 2)
        result = diagnose({'references': [[20, 40]], 'candidates': candidates[:1]})
        self.assertEqual(result['category'], 'no_top3_match')
        self.assertIsNone(result['first_matching_rank'])
        self.assertFalse(result['any_candidate_hit'])

    def test_later_match_is_not_mislabeled_as_top3_coverage(self):
        wrong = {'start': 50, 'end': 70, 'score': .9}
        correct = {'start': 20, 'end': 40, 'score': .5}
        result = diagnose({'references': [[20, 40]], 'candidates': [wrong] * 3 + [correct]})
        self.assertEqual(result['category'], 'no_top3_match')
        self.assertTrue(result['any_candidate_hit'])
        self.assertEqual(result['first_matching_rank'], 4)


if __name__ == '__main__':
    unittest.main()
