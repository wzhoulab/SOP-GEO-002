"""Accuracy cannot silently count unknown truth or product abstentions as TN."""
import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('scientific_comparison', ROOT / 'validation/scientific_comparison.py')
COMPARISON = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COMPARISON)


class ScientificDenominators(unittest.TestCase):
    def test_confusion_and_abstentions_reconcile(self):
        pairs = [('TARGET', 'TARGET')] * 3 + [('TARGET', 'NON_TARGET')] * 2
        pairs += [('NON_TARGET', 'TARGET')] + [('NON_TARGET', 'NON_TARGET')] * 4
        pairs += [('TARGET', 'UNRESOLVED'), ('NON_TARGET', 'UNASSESSED'), ('UNRESOLVED', 'TARGET')]
        result = COMPARISON.confusion_counts(pairs)
        self.assertEqual([result[k] for k in ('TP', 'FP', 'TN', 'FN')], [3, 1, 4, 2])
        self.assertEqual(result['all_reference_members'], 13)
        self.assertEqual(result['reference_determinate_members'], 12)
        self.assertEqual(result['paired_determinate_denominator'], 10)
        self.assertEqual(result['reference_unresolved_members'], 1)
        self.assertEqual(result['sensitivity_recall']['value'], 3 / 5)
        self.assertEqual(result['specificity']['value'], 4 / 5)
        self.assertEqual(result['precision_ppv']['value'], 3 / 4)
        self.assertEqual(result['npv']['value'], 4 / 6)
        self.assertEqual(result['accuracy']['value'], 7 / 10)
        self.assertEqual(result['all_reference_target_recognition']['value'], 3 / 6)
        self.assertEqual(result['paired_determinate_coverage']['value'], 10 / 12)

    def test_unresolved_only_denominator_is_not_perfect_accuracy(self):
        result = COMPARISON.confusion_counts([('UNRESOLVED', 'TARGET'), ('TARGET', 'UNASSESSED')])
        self.assertEqual(result['paired_determinate_denominator'], 0)
        self.assertIsNone(result['accuracy']['value'])
        self.assertEqual(result['all_reference_target_recognition']['value'], 0)

    def test_unfrozen_state_is_rejected_before_product_files_are_opened(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / 'integrity.json').write_text(json.dumps({'reference_frozen_utc': 'recorded'}))
            with self.assertRaisesRegex(ValueError, 'must both be frozen'):
                COMPARISON.require_frozen_inputs(root)

    def test_unknown_label_cannot_enter_denominator(self):
        with self.assertRaisesRegex(ValueError, 'Invalid recorded scientific'):
            COMPARISON.confusion_counts([('UNKNOWN', 'TARGET')])


if __name__ == '__main__':
    unittest.main()
