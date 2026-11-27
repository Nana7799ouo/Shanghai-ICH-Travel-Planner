"""English visitor detail checks must catch omissions rather than summarize."""
import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from translate_venue_operations import validate_translation

class TranslationChecks(unittest.TestCase):
    def test_preserves_adult_and_concession_prices(self):
        source='成人98元；学生/老人82元，现场购票'
        self.assertTrue(validate_translation(source,'Adults: CNY 98; students/seniors: CNY 82. Buy tickets on site.'))
        with self.assertRaisesRegex(ValueError,'numeric_detail_changed'):
            validate_translation(source,'Adult admission: CNY 98 per person.')

    def test_cutoff_and_unknown_must_survive(self):
        source='周二至周日09:00–16:00；15:30停止入场；周一未列开放，需要用户亲自联系场馆核查'
        correct='Tue–Sun 09:00–16:00; last admission 15:30. Monday is not listed as open. You need to contact the venue yourself to verify this.'
        self.assertEqual(validate_translation(source,correct),correct)
        with self.assertRaises(ValueError):validate_translation(source,'Open every day, 09:00–16:00.')

    def test_history_and_booking_are_not_optional(self):
        with self.assertRaisesRegex(ValueError,'historical_scope_missing'):
            validate_translation('历史体验80元/人','The experience costs CNY 80 per person.')
        with self.assertRaisesRegex(ValueError,'booking_condition_missing'):
            validate_translation('需预约；成人30元','Adults: CNY 30.')

if __name__=='__main__':unittest.main()
