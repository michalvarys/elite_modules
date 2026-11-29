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
