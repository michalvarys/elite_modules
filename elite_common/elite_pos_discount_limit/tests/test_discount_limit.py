import hashlib

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDiscountLimit(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.config = cls.env["pos.config"].create({"name": "Discount limit test"})

    def test_hash_roundtrip(self):
        self.config._elite_set_discount_password("1234")
        salt = self.config.elite_discount_password_salt
        self.assertEqual(len(salt), 32)
        self.assertEqual(self.config.elite_discount_password_hash, hashlib.sha256((salt + "1234").encode()).hexdigest())
        self.config._elite_set_discount_password("")
        self.assertFalse(self.config.elite_discount_password_salt)
        self.assertFalse(self.config.elite_discount_password_hash)

    def test_limits_constraint(self):
        with self.assertRaises(ValidationError):
            self.config.write({"elite_discount_free_limit": 20, "elite_discount_max": 10})
        with self.assertRaises(ValidationError):
            self.config.write({"elite_discount_max": 120})

    def test_defaults(self):
        self.assertEqual(self.config.elite_discount_free_limit, 10)
        self.assertEqual(self.config.elite_discount_max, 70)
        self.assertEqual(self.config.elite_discount_preset_values, [10.0, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 70.0])

    def test_pos_data_fields(self):
        fields_list = self.env["pos.config"]._load_pos_data_fields(self.config.id)
        names = {"elite_discount_preset_values", "elite_discount_free_limit", "elite_discount_max",
                 "elite_discount_password_salt", "elite_discount_password_hash"}
        # an empty list loads every field
        self.assertTrue(not fields_list or names <= set(fields_list))
        data = self.config.read(list(names), load=False)[0]
        self.assertEqual(data["elite_discount_max"], 70)

    def test_preset_values_sorted(self):
        Preset = self.env["pos.discount.preset"]
        presets = Preset.browse([Preset.name_create(v)[0] for v in ("70", "10 %", "12,5")])
        self.config.elite_discount_preset_ids = presets
        self.assertEqual(self.config.elite_discount_preset_values, [10.0, 12.5, 70.0])
        self.assertEqual(presets.sorted("value").mapped("display_name"), ["10 %", "12.5 %", "70 %"])

    def test_settings_password_not_stored(self):
        settings = self.env["res.config.settings"].create(
            {"pos_config_id": self.config.id, "pos_elite_discount_password": "tajne"})
        settings.execute()
        self.assertTrue(self.config.elite_discount_password_hash)
        self.assertFalse(settings.pos_elite_discount_password)
        settings = self.env["res.config.settings"].create(
            {"pos_config_id": self.config.id, "pos_elite_discount_password_clear": True})
        settings.execute()
        self.assertFalse(self.config.elite_discount_password_hash)

    def test_post_init_hook_fills_existing_tills(self):
        from odoo.addons.elite_pos_discount_limit import post_init_hook
        self.config.elite_discount_preset_ids = False
        post_init_hook(self.env)
        self.assertEqual(self.config.elite_discount_preset_values, [10.0, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 70.0])

    def test_new_till_gets_only_default_presets(self):
        self.env["pos.discount.preset"].name_create("33")
        config = self.env["pos.config"].create({"name": "Second till"})
        self.assertNotIn(33.0, config.elite_discount_preset_values)
