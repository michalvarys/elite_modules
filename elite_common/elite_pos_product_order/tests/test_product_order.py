from odoo.tests import tagged

from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged("post_install", "-at_install")
class TestProductOrder(TestPoSCommon):

    def setUp(self):
        super().setUp()
        self.config = self.basic_config
        self.cola = self.create_product("Cola", self.categ_basic, 50.0)
        self.beer = self.create_product("Beer", self.categ_basic, 60.0)
        self.water = self.create_product("Water", self.categ_basic, 30.0)

    def _sell(self):
        self.open_new_session()
        self._create_orders([
            {"pos_order_lines_ui_args": [(self.beer, 5), (self.cola, 1)], "payments": [(self.cash_pm1, 350)]},
            {"pos_order_lines_ui_args": [(self.beer, 2)], "payments": [(self.cash_pm1, 120)]},
        ])

    def test_sales_by_till(self):
        self.config.product_order = "sales"
        self._sell()
        sales = self.config._get_product_sales()
        self.assertEqual(sales[self.beer.id], 7)
        self.assertEqual(sales[self.cola.id], 1)
        self.assertNotIn(self.water.id, sales)

    def test_sales_only_when_ordering_by_sales(self):
        self._sell()
        self.assertEqual(self.config._get_product_sales(), {})

    def test_sales_period(self):
        self.config.product_order = "sales"
        self._sell()
        self.pos_session.order_ids.write({"date_order": "2020-01-01 10:00:00"})
        self.assertEqual(self.config._get_product_sales(), {})

    def test_loaded_in_pos(self):
        self.config.write({"product_order": "sales", "product_favorites_first": True})
        self.water.is_favorite = True
        self._sell()
        data = self.pos_session.load_data([])
        session = data["pos.session"]["data"][0]
        self.assertEqual(session["_elite_product_sales"][str(self.beer.id)], 7)
        self.assertTrue(data["pos.config"]["data"][0]["product_favorites_first"])
        products = {p["id"]: p for p in data["product.product"]["data"]}
        self.assertTrue(products[self.water.id]["is_favorite"])
        self.assertFalse(products[self.beer.id]["is_favorite"])

    def test_sequence_loaded_in_pos(self):
        self.config.product_order = "sequence"
        (self.water | self.beer).write({"sequence": 1})
        self.open_new_session()
        data = self.pos_session.load_data([])
        self.assertEqual(data["pos.config"]["data"][0]["product_order"], "sequence")
        products = {p["id"]: p for p in data["product.product"]["data"]}
        self.assertEqual(products[self.water.id]["sequence"], 1)
        self.assertIn("sequence", products[self.cola.id])
