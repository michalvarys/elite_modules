from odoo.tests import tagged

from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged("post_install", "-at_install")
class TestCourse(TestPoSCommon):
    def setUp(self):
        super().setUp()
        self.config = self.basic_config

    def test_line_course_defaults_to_one(self):
        self.assertIn("course", self.env["pos.order.line"]._fields)
        self.assertEqual(self.env["pos.order.line"]._fields["course"].default(self.env["pos.order.line"]), 1)

    def test_courses_switch_in_settings(self):
        self.assertFalse(self.config.varyshop_courses)
        settings = self.env["res.config.settings"].create({"pos_config_id": self.config.id})
        settings.pos_varyshop_courses = True
        settings.execute()
        self.assertTrue(self.config.varyshop_courses)

    def test_course_loaded_in_pos(self):
        self.config.varyshop_courses = True
        self.open_new_session()
        data = self.pos_session.load_data([])
        self.assertTrue(data["pos.config"]["data"][0]["varyshop_courses"])
        fields_list = self.env["pos.order.line"]._load_pos_data_fields(self.config.id)
        self.assertIn("course", fields_list)

    def test_course_saved_from_ui(self):
        self.config.varyshop_courses = True
        self.open_new_session()
        product = self.create_product("Polévka", self.categ_basic, 100.0)
        order_data = self.create_ui_order_data([(product, 1)])
        order_data["lines"][0][2]["course"] = 2
        result = self.env["pos.order"].sync_from_ui([order_data])
        order = self.env["pos.order"].browse(result["pos.order"][0]["id"])
        self.assertEqual(order.lines.course, 2)
