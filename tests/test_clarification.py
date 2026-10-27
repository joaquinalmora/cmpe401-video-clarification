import copy
import unittest
from clarify_video.clarification import validate_drafts, review_payload


class ClarificationDraftTests(unittest.TestCase):
    def setUp(self):
        self.source = [{'qid': 1, 'vid': 'abc_0.0_150.0', 'source_video_id': 'abc', 'duration': 150}]
        self.spec = {'schema_version': 1, 'set_id': 'draft-v1', 'source_partition': 'official_train_only', 'cases': [
            {'id': 'C01', 'source_qid': 1, 'vid': 'abc_0.0_150.0', 'source_video_id': 'abc', 'duration': 150,
             'request': 'Find the room', 'question': 'Bedroom or kitchen?', 'intent': 'The bedroom',
             'draft_target': 'A', 'draft_category': 'ambiguous', 'label_source': 'assistant_draft', 'human_verified': False,
             'choices': [{'id': 'A', 'start': 5, 'end': 12, 'description': 'Bedroom'},
                         {'id': 'B', 'start': 30, 'end': 38, 'description': 'Kitchen'}]}]}

    def test_rejects_sources_outside_training_pool(self):
        self.spec['cases'][0]['source_qid'] = 90
        with self.assertRaises(ValueError):
            validate_drafts(self.spec, self.source)

    def test_invalid_or_overlapping_preview_intervals_fail(self):
        for start, end in [(10, 10), (-1, 5), (145, 160), (float('nan'), 20), (8, 15)]:
            changed = copy.deepcopy(self.spec)
            changed['cases'][0]['choices'][1].update(start=start, end=end)
            with self.assertRaises(ValueError):
                validate_drafts(changed, self.source)

    def test_drafts_cannot_claim_human_verification(self):
        self.spec['cases'][0]['human_verified'] = True
        with self.assertRaises(ValueError):
            validate_drafts(self.spec, self.source)

    def test_public_payload_omits_expected_labels_and_versions_content(self):
        validate_drafts(self.spec, self.source)
        payload = review_payload(self.spec)
        self.assertNotIn('draft_target', payload['cases'][0])
        self.assertNotIn('draft_category', payload['cases'][0])
        self.spec['cases'][0]['request'] = 'A changed query'
        self.assertNotEqual(payload['revision'], review_payload(self.spec)['revision'])

    def test_source_identity_and_duplicate_cases_are_rejected(self):
        changed = copy.deepcopy(self.spec)
        changed['cases'][0]['vid'] = 'other_0.0_150.0'
        with self.assertRaises(ValueError): validate_drafts(changed, self.source)
        self.spec['cases'].append(copy.deepcopy(self.spec['cases'][0]))
        with self.assertRaises(ValueError): validate_drafts(self.spec, self.source)


    def test_practice_stays_first_and_retry_output_is_separate(self):
        from clarify_video.clarification import clarification_paths
        p = copy.deepcopy(self.spec['cases'][0])
        p.update(id='P01', role='practice', search_goal='one', practice_explanation='Why this works')
        q = copy.deepcopy(p); q['id'] = 'P02'
        self.spec['cases'] = [self.spec['cases'][0], p, q]
        payload = review_payload(self.spec)
        self.assertEqual([c['id'] for c in payload['cases'][:2]], ['P01', 'P02'])
        self.assertNotEqual(clarification_paths('draft-v1')[1], clarification_paths('retry-v2')[1])
        with self.assertRaises(ValueError): clarification_paths('../other')

    def test_practice_requires_explanation_and_valid_goal(self):
        self.spec['cases'][0].update(role='practice', search_goal='one')
        with self.assertRaises(ValueError): validate_drafts(self.spec, self.source)
        self.spec['cases'][0]['practice_explanation'] = 'An explanation'
        validate_drafts(self.spec, self.source)
        self.spec['cases'][0]['search_goal'] = 'guess'
        with self.assertRaises(ValueError): validate_drafts(self.spec, self.source)
