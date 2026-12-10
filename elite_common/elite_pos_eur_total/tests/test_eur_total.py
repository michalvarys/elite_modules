from psycopg2 import IntegrityError

from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged("post_install", "-at_install")
class TestEurTotal(TestPoSCommon):

    def setUp(self):
        super().setUp()
        self.config = self.basic_config

    def test_default_rate(self):
        config = self.env["pos.config"].create({"name": "EUR test"})
        self.assertEqual(config.eur_rate, 22.0)

    def test_rate_in_settings(self):
        settings = self.env["res.config.settings"].create({"pos_config_id": self.basic_config.id})
        settings.pos_eur_rate = 24.35
        settings.execute()
        self.assertEqual(self.basic_config.eur_rate, 24.35)

    def test_zero_rate_allowed(self):
        self.basic_config.eur_rate = 0
        self.assertEqual(self.basic_config.eur_rate, 0)

    @mute_logger("odoo.sql_db")
    def test_negative_rate_rejected(self):
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.basic_config.write({"eur_rate": -1})
            self.basic_config.flush_recordset()

    def test_rate_loaded_in_pos(self):
        self.open_new_session()
        data = self.pos_session.load_data([])
        self.assertEqual(data["pos.config"]["data"][0]["eur_rate"], self.basic_config.eur_rate)
