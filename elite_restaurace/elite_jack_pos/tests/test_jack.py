from odoo.tests import tagged

from odoo.addons.elite_restaurant_pos.tests.common import RestaurantPosCase


NOTES = ["Bez cibule", "Bez slaniny", "Bez sýra", "Bez omáčky", "Pálivé", "Nepálivé"]


@tagged("post_install", "-at_install")
class TestJackPos(RestaurantPosCase):
    MODULE = "elite_jack_pos"
    COMPANY = "Jackgrillbar s.r.o."
    PARENT = False
    PRODUCTS = 152
    FOOD, ALCOHOL, SOFT = "rib_eye", "jd_no7", "red_bull"
    SETUP = {"module": MODULE, "company": COMPANY, "parent": PARENT, "pos_name": "Jack Grill Bar", "code": "JACK",
             "floors": True, "notes": NOTES}
    TABLES = 33

    def test_menu_item(self):
        item = self.product("t_bone")
        self.assertEqual(item.list_price, 789.0)
        self.assertEqual(item.pos_categ_ids.name, "Steaky")
        self.assertTrue(self.product("jd_sinatra_century").is_storable)

    def test_floors(self):
        floors = (self.config.floor_ids - self.linked_floors()).sorted("sequence")
        self.assertEqual(floors.mapped("name"), ["Jack Grill Bar", "Zahrada"])
        restaurant, garden = floors
        self.assertEqual(sorted(restaurant.table_ids.mapped("table_number")), list(range(1, 15)) + list(range(90, 97)))
        self.assertEqual(sorted(garden.table_ids.mapped("table_number")), list(range(21, 33)))
        self.assertFalse(restaurant.floor_background_image)
        self.assertTrue(restaurant.background_color)
        self.assertEqual(restaurant.table_ids.filtered(lambda t: t.table_number == 90).shape, "round")

    def test_steak_options(self):
        for code in ("rump", "striploin", "rib_eye", "tenderloin", "flank", "t_bone"):
            steak = self.product(code)
            lines = steak.attribute_line_ids
            self.assertEqual(lines.attribute_id.mapped("name"), ["Propečení", "Omáčka ke steaku"])
            self.assertEqual(len(steak.product_variant_ids), 1)
            values = lines.product_template_value_ids
            self.assertFalse(any(values.mapped("price_extra")))
        sauces = self.product("rump").attribute_line_ids.filtered(lambda l: l.attribute_id.name == "Omáčka ke steaku")
        self.assertEqual(sauces.value_ids[:1].name, "Bez omáčky")
        self.assertIn("Pepřová", sauces.value_ids.mapped("name"))
        self.assertFalse(self.product("kureci_steak").attribute_line_ids)

    def test_extras(self):
        extras = self.env.ref("%s.pos_category_extra" % self.MODULE)
        self.assertIn(extras, self.config.iface_available_categ_ids)
        self.assertEqual(self.product("extra_cheddar").pos_categ_ids, extras)
        self.assertEqual(self.product("extra_couvert").list_price, 100.0)
        self.assertEqual(self.product("extra_couvert").taxes_id, self.tax(12.0))
        self.assertEqual(self.product("extra_iqos").taxes_id, self.tax(21.0))

    def test_notes(self):
        self.assertEqual(self.config.note_ids.sorted("sequence").mapped("name"), NOTES)
        # what the staff removes stays removed on a module update
        removed = self.config.note_ids.filtered(lambda n: n.name == "Pálivé")
        self.config.note_ids = [(3, removed.id)]
        self.config.iface_available_categ_ids = [(3, self.env.ref("%s.pos_category_extra" % self.MODULE).id)]
        self.setup.ensure_setup(self.SETUP)
        self.assertNotIn(removed, self.config.note_ids)
        self.assertEqual(len(self.config.note_ids), len(NOTES) - 1)
        self.assertNotIn(self.env.ref("%s.pos_category_extra" % self.MODULE), self.config.iface_available_categ_ids)
