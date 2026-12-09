from odoo.tests import tagged

from odoo.addons.elite_restaurant_pos.tests.common import RestaurantPosCase


NOTES = ["Bez cibule", "Bez slaniny", "Bez sýra", "Bez omáčky", "Pálivé", "Nepálivé"]


@tagged("post_install", "-at_install")
class TestImiPos(RestaurantPosCase):
    MODULE = "elite_imi_pos"
    COMPANY = "IMI Restaurant"
    PARENT = "Elite"
    PRODUCTS = 256
    FOOD, ALCOHOL, SOFT = "set_imi", "asahi", "coca_cola"
    SETUP = {"module": MODULE, "company": COMPANY, "parent": PARENT, "pos_name": "IMI Restaurant", "code": "IMI",
             "floors": True, "notes": NOTES}
    TABLES = 27

    def test_menu_item(self):
        item = self.product("pad_thai")
        self.assertEqual(item.list_price, 360.0)
        self.assertEqual(item.description_sale, "Alergeny: 2, 3, 6, 7")
        self.assertEqual(item.pos_categ_ids.parent_id.name, "Kuchyně")
        self.assertTrue(self.product("asahi").is_storable)
        self.assertFalse(item.is_storable)

    def test_floors(self):
        floors = (self.config.floor_ids - self.linked_floors()).sorted("sequence")
        self.assertEqual(floors.mapped("name"), ["IMI", "Zahrada"])
        restaurant, garden = floors
        self.assertEqual(sorted(restaurant.table_ids.mapped("table_number")), list(range(1, 16)))
        self.assertEqual(sorted(garden.table_ids.mapped("table_number")), list(range(21, 33)))
        self.assertFalse(restaurant.floor_background_image)
        self.assertTrue(restaurant.background_color)
        self.assertEqual(restaurant.table_ids.filtered(lambda t: t.table_number == 3).shape, "round")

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
