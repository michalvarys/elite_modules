import datetime
import json
from unittest.mock import patch

from odoo.tests import TransactionCase
from odoo.tools.misc import file_path

from ..models import setup as setup_module


class RestaurantPosCase(TransactionCase):
    """Checks shared by the restaurant modules; a subclass sets MODULE, COMPANY, PARENT, PRODUCTS and
    looks at one food, one alcohol and one soft drink item of its menu (xml id suffixes)."""

    allow_inherited_tests_method = True  # Odoo runs only methods defined on the subclass otherwise
    MODULE = COMPANY = PARENT = None
    PRODUCTS = 0
    TABLES = 12  # tables created with the till
    FOOD = ALCOHOL = SOFT = None

    def setUp(self):
        super().setUp()
        self.setup = self.env["elite.restaurant.pos.setup"]
        self.company = self.env["res.company"].search([("name", "=", self.COMPANY)])
        self.root = self.company.root_id
        self.config = self.env.ref("%s.pos_config" % self.MODULE)

    def product(self, kod):
        return self.env.ref("%s.product_%s" % (self.MODULE, kod))

    def tax(self, rate):
        return self.setup.sale_tax(self.root, rate)

    def layout(self):
        if not self.SETUP.get("floors"):
            return {"floors": []}
        with open(file_path("%s/floors.json" % self.MODULE), encoding="utf-8") as f:
            return json.load(f)

    def linked_floors(self):
        floors = self.env["restaurant.floor"]
        for xmlid in self.layout().get("linked_floors") or []:
            floors |= self.env.ref(xmlid, raise_if_not_found=False) or floors
        return floors

    def module_floor(self, plan):
        if plan.get("shared"):
            return self.env.ref("elite_restaurant_pos.restaurant_floor_%s" % plan["shared"])
        return self.env.ref("%s.restaurant_floor_%s" % (self.MODULE, plan["key"]))

    def test_company(self):
        self.assertEqual(len(self.company), 1)
        self.assertEqual(self.company.parent_id.name or False, self.PARENT)
        self.assertEqual(self.root.chart_template, "cz")
        self.assertIn(self.company, self.env.ref("base.user_admin").company_ids)

    def test_products(self):
        products = self.setup._module_records(self.MODULE, "product.template")
        self.assertEqual(len(products), self.PRODUCTS)
        self.assertEqual(set(products.company_id), {self.company})
        self.assertTrue(all(products.mapped("available_in_pos")))
        self.assertTrue(all(products.mapped("pos_categ_ids")))

    def test_vat(self):
        self.assertEqual(self.product(self.FOOD).taxes_id, self.tax(12.0))
        self.assertEqual(self.product(self.ALCOHOL).taxes_id, self.tax(21.0))
        soft = self.product(self.SOFT)
        expected = self.setup.soft_drink_tax(self.root) if self.setup.soft_drink_rate() == 12.0 else self.tax(21.0)
        self.assertEqual(soft.taxes_id, expected)
        self.assertIn(self.env.ref("elite_restaurant_pos.tag_soft_drink"), soft.product_tag_ids)
        self.assertTrue(self.tax(12.0).price_include and self.tax(21.0).price_include)

    def test_soft_drink_vat_from_2027(self):
        self.env["ir.config_parameter"].sudo().set_param(setup_module.SOFT_DRINK_FROM_PARAM, False)
        soft, alcohol = self.product(self.SOFT), self.product(self.ALCOHOL)
        self.setup._set_tax(soft, self.root, 21.0)
        cron = self.env.ref("elite_restaurant_pos.cron_soft_drink_vat")
        with patch.object(type(self.setup), "soft_drink_rate", lambda _self, day=None: 21.0):
            self.setup._cron_soft_drink_vat()
        self.assertEqual(soft.taxes_id, self.tax(21.0))
        self.assertTrue(cron.active)
        self.assertEqual(self.setup.soft_drink_rate(datetime.date(2026, 12, 31)), 21.0)
        self.assertEqual(self.setup.soft_drink_rate(setup_module.SOFT_DRINK_REDUCED_FROM), 12.0)
        with patch.object(type(self.setup), "soft_drink_rate", lambda _self, day=None: 12.0):
            self.setup._cron_soft_drink_vat()
        self.assertEqual(soft.taxes_id, self.setup.soft_drink_tax(self.root))
        self.assertEqual(alcohol.taxes_id, self.tax(21.0))
        self.assertFalse(cron.active)

    def test_soft_drink_switch_date_parameter(self):
        """A till that is not used yet can switch earlier: the system parameter moves the start date."""
        params = self.env["ir.config_parameter"].sudo()
        params.set_param(setup_module.SOFT_DRINK_FROM_PARAM, False)
        day = datetime.date(2026, 12, 30)
        self.assertEqual(self.setup.soft_drink_rate(day), 21.0)
        params.set_param(setup_module.SOFT_DRINK_FROM_PARAM, "2026-12-30")
        self.assertEqual(self.setup.soft_drink_rate(day), 12.0)
        self.assertEqual(self.setup.soft_drink_rate(datetime.date(2026, 12, 29)), 21.0)
        params.set_param(setup_module.SOFT_DRINK_FROM_PARAM, "nonsense")
        self.assertEqual(self.setup.soft_drink_rate(day), 21.0)
        self.assertEqual(self.setup.soft_drink_rate(setup_module.SOFT_DRINK_REDUCED_FROM), 12.0)
        params.set_param(setup_module.SOFT_DRINK_FROM_PARAM, "2027-02-01")   # never later than the law
        self.assertEqual(self.setup.soft_drink_rate(setup_module.SOFT_DRINK_REDUCED_FROM), 12.0)

    def test_takeaway_payment_method(self):
        """A payment method marked "always takeaway" switches the order to takeaway on the till."""
        method = self.config.payment_method_ids[:1]
        self.assertFalse(method.elite_takeaway_only)
        method.elite_takeaway_only = True
        self.assertIn("elite_takeaway_only", self.env["pos.payment.method"]._load_pos_data_fields(self.config.id))

    def test_soft_drink_tax(self):
        """Soft drinks served on site have their own 12 % tax (a copy of the 12 % tax, same VAT report
        lines), so that the takeaway fiscal position can move them alone back to 21 %."""
        tax, reduced = self.setup.soft_drink_tax(self.root), self.tax(12.0)
        self.assertNotEqual(tax, reduced)
        self.assertEqual(tax.amount, 12.0)
        self.assertTrue(tax.price_include)
        self.assertEqual(tax.company_id, self.root)
        self.assertEqual(tax.tax_group_id, reduced.tax_group_id)
        self.assertEqual(tax.invoice_repartition_line_ids.tag_ids, reduced.invoice_repartition_line_ids.tag_ids)
        self.assertEqual(tax.refund_repartition_line_ids.tag_ids, reduced.refund_repartition_line_ids.tag_ids)
        self.assertEqual(self.setup.soft_drink_tax(self.root), tax)  # found again, not created twice

    def test_takeaway(self):
        """Takeaway (and delivery) is a supply of goods: soft drinks stay at 21 %, food (12 %) and
        alcohol (21 %) keep their tax."""
        config = self.config
        self.assertTrue(config.takeaway)
        fp = config.takeaway_fp_id
        self.assertTrue(fp)
        soft_tax = self.setup.soft_drink_tax(self.root)
        self.assertEqual(fp.map_tax(soft_tax), self.tax(21.0))
        self.assertEqual(fp.map_tax(self.tax(12.0)), self.tax(12.0))
        self.assertEqual(fp.map_tax(self.tax(21.0)), self.tax(21.0))

    def test_till(self):
        config = self.config
        self.assertEqual(config.company_id, self.company)
        self.assertTrue(config.module_pos_restaurant)
        self.assertEqual(len((config.floor_ids - self.linked_floors()).table_ids), self.TABLES)
        self.assertEqual(set(config.payment_method_ids.mapped("name")), {"Hotově", "Kartou"})
        warehouse = config.picking_type_id.warehouse_id
        self.assertEqual(warehouse.company_id, self.company)
        self.assertTrue(config.limit_categories)
        self.assertFalse(config.iface_available_categ_ids.parent_id)

    def test_own_warehouse(self):
        others = self.env["pos.config"].search([("id", "!=", self.config.id), ("module_pos_restaurant", "=", True)])
        for other in others:
            self.assertNotEqual(other.picking_type_id.warehouse_id, self.config.picking_type_id.warehouse_id)

    def test_price_includes_vat(self):
        food = self.product(self.FOOD)
        res = food.taxes_id.compute_all(food.list_price, product=food.product_variant_id)
        self.assertAlmostEqual(res["total_included"], food.list_price)

    def test_setup_is_repeatable(self):
        models = ("res.company", "pos.config", "pos.payment.method", "account.journal", "stock.warehouse",
                  "restaurant.floor", "restaurant.table", "account.tax")
        counts = [self.env[m].search_count([]) for m in models]
        self.setup.ensure_setup(self.SETUP)
        self.assertEqual([self.env[m].search_count([]) for m in models], counts)

    def test_new_group_reaches_open_till(self):
        """A till group added by a module update reaches a till with an open session as well."""
        group = self.env["pos.category"].create({"name": "Nová skupina"})
        self.env["ir.model.data"].create({"module": self.MODULE, "name": "pos_category_test_new", "model": "pos.category",
                                          "res_id": group.id, "noupdate": True})
        self.env["pos.session"].create({"config_id": self.config.id})
        self.setup.ensure_setup(self.SETUP)
        self.assertIn(group, self.config.iface_available_categ_ids)

    def test_notes_in_order_of_each_till(self):
        """Notes are shared: a new list keeps its order around the notes that exist, which keep their sequence."""
        Note = self.env["pos.note"]
        Note.search([("name", "in", ["Test B", "Test D"])]).unlink()
        b = Note.create({"name": "Test B", "sequence": 50})
        d = Note.create({"name": "Test D", "sequence": 51})
        names = ["Test A", "Test B", "Test C", "Test D", "Test E"]
        notes = self.setup._notes(names)
        self.assertEqual(notes.mapped("name"), names)
        self.assertEqual((b.sequence, d.sequence), (50, 51))
        self.assertEqual(notes.sorted(lambda n: (n.sequence, n.name)).mapped("name")[0], "Test A")
        by_sequence = {n.name: n.sequence for n in notes}
        self.assertLess(by_sequence["Test A"], by_sequence["Test B"])
        self.assertLess(by_sequence["Test B"], by_sequence["Test C"])
        self.assertLess(by_sequence["Test D"], by_sequence["Test E"])
        self.assertEqual(self.setup._notes(names), notes)

    def test_floor_prefixes_and_links(self):
        """Each floor of floors.json is in the till with its "Označení stolů"; so are the linked floors of
        the other restaurants installed."""
        for plan in self.layout()["floors"]:
            floor = self.module_floor(plan)
            self.assertIn(floor, self.config.floor_ids)
            self.assertTrue(floor.active)
            self.assertEqual(floor.elite_table_prefix or False, plan.get("prefix", False))
        self.assertLessEqual(self.linked_floors(), self.config.floor_ids)
        self.assertIn("elite_table_prefix", self.env["restaurant.floor"]._load_pos_data_fields(self.config.id))

    def test_copy_of_shared_floor_retired(self):
        """A restaurant's own copy of a shared floor (made before the floor was shared) leaves its till
        for the shared one and is archived, once the till is closed."""
        plan = next((plan for plan in self.layout()["floors"] if plan.get("shared")), None)
        if not plan:
            return
        shared = self.module_floor(plan)
        copy = self.env["restaurant.floor"].create({"name": plan["name"], "pos_config_ids": [(4, self.config.id)]})
        self.env["ir.model.data"]._update_xmlids([{"xml_id": "%s.restaurant_floor_%s" % (self.MODULE, plan["key"]),
                                                   "record": copy, "noupdate": True}])
        session = self.env["pos.session"].create({"config_id": self.config.id})
        self.setup.ensure_setup(self.SETUP)
        self.assertIn(copy, self.config.floor_ids)  # nothing changes while the till is open
        self.assertTrue(copy.active)
        session.state = "closed"
        self.config.invalidate_recordset(["has_active_session"])
        self.setup.ensure_setup(self.SETUP)
        self.assertNotIn(copy, self.config.floor_ids)
        self.assertIn(shared, self.config.floor_ids)
        self.assertFalse(copy.active)
        self.assertEqual(self.env.ref("elite_restaurant_pos.restaurant_floor_%s" % plan["shared"]), shared)

    def test_removed_floor_stays_removed(self):
        floor = self.config.floor_ids[-1:]
        self.config.floor_ids = [(3, floor.id)]
        self.setup.ensure_setup(self.SETUP)
        self.assertNotIn(floor, self.config.floor_ids)
