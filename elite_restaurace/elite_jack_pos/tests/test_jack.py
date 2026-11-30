from odoo.tests import tagged

from odoo.addons.elite_restaurant_pos.tests.common import RestaurantPosCase


@tagged("post_install", "-at_install")
class TestJackPos(RestaurantPosCase):
    MODULE = "elite_jack_pos"
    COMPANY = "Jackgrillbar s.r.o."
    PARENT = False
    PRODUCTS = 143
    FOOD, ALCOHOL, SOFT = "rib_eye", "jd_no7", "red_bull"
    SETUP = {"module": MODULE, "company": COMPANY, "parent": PARENT, "pos_name": "Jack Grill Bar", "code": "JACK",
             "floors": True}
    TABLES = 33

    def test_menu_item(self):
        item = self.product("t_bone")
        self.assertEqual(item.list_price, 789.0)
        self.assertEqual(item.pos_categ_ids.name, "Steaky")
        self.assertTrue(self.product("jd_sinatra_century").is_storable)

    def test_floors(self):
        floors = self.config.floor_ids.sorted("sequence")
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
