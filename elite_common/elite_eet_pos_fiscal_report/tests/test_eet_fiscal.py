from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEetFiscal(TransactionCase):

    def setUp(self):
        super().setUp()
        self.journal = self.env["account.journal"].create({"name": "Banka EET", "type": "bank", "code": "TEETB"})
        self.method = self.env["pos.payment.method"].create({"name": "Karta EET", "journal_id": self.journal.id})

    def test_eet_method_is_fiscal(self):
        self.assertTrue(self.method.eet_register)
        self.assertTrue(self.method.fiscal_report)
        with self.assertRaises(ValidationError):
            self.method.fiscal_report = False

    def test_non_eet_method_can_be_non_fiscal(self):
        self.method.write({"eet_register": False, "fiscal_report": False})
        self.assertFalse(self.method.fiscal_report)

    def test_switching_eet_on_makes_fiscal(self):
        self.method.write({"eet_register": False, "fiscal_report": False})
        self.method.eet_register = True
        self.assertTrue(self.method.fiscal_report)

    def test_internal_alternative(self):
        internal = self.env["pos.payment.method"].with_context(
            default_fiscal_report=False, default_eet_register=False).create(
            {"name": "Karta interní", "journal_id": self.journal.id})
        self.method.nonfiscal_method_id = internal
        self.assertFalse(internal.fiscal_report)
        self.assertFalse(internal.eet_register)
