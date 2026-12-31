import importlib.util

from odoo.tests import tagged
from odoo.tools.misc import file_path

from odoo.addons.elite_restaurant_pos.tests.common import RestaurantPosCase


@tagged("post_install", "-at_install")
class TestLoketPos(RestaurantPosCase):
    MODULE = "elite_loket_pos"
    COMPANY = "Přírodní Pivní Lázně s.r.o."
    PARENT = False
    PRODUCTS = 96
    FOOD, ALCOHOL, SOFT = "kachna", "stary_hrad_svetle_0_5", "mattoni"
    SETUP = {"module": MODULE, "company": COMPANY, "parent": PARENT, "pos_name": "Staroslovanská kuchyně",
             "code": "LOKET", "floors": True}
    TABLES = 25

    def test_menu_item(self):
        item = self.product("masova_misa")
        self.assertEqual(item.list_price, 1390.0)
        self.assertEqual(item.description_sale, "Alergeny: 1, 3")
        rate = self.setup.soft_drink_rate()
        expected = self.setup.soft_drink_tax(self.root) if rate == 12.0 else self.tax(21.0)
        self.assertEqual(self.product("birell").taxes_id, expected)

    def test_milk_vat(self):
        """Milk is a "vybraný nápoj": 12 % on site and to take away, outside the 2027 soft drink switch."""
        milk = self.product("mleko_do_kavy")
        self.assertEqual(milk.taxes_id, self.tax(12.0))
        self.assertNotIn(self.env.ref("elite_restaurant_pos.tag_soft_drink"), milk.product_tag_ids)
        self.assertEqual(self.config.takeaway_fp_id.map_tax(milk.taxes_id), self.tax(12.0))

    def test_floors(self):
        floors = self.config.floor_ids.sorted("sequence")
        self.assertEqual(floors.mapped("name"), ["1. patro", "2. patro"])
        first, second = floors
        self.assertEqual(sorted(first.table_ids.mapped("table_number")),
                         [1, 2, 3, 4, 5, 6, 7, 8, 21, 22, 23, 24, 25, 26, 31, 32, 33, 34, 35])
        self.assertEqual(sorted(second.table_ids.mapped("table_number")), [11, 12, 13, 14, 15, 16])
        for floor in floors:
            self.assertTrue(floor.floor_background_image, floor.name)
        big = second.table_ids.filtered(lambda t: t.table_number == 14)
        self.assertEqual(big.seats, 10)
        self.assertEqual((big.width, big.height), (280, 80))

    def test_till_orders_items_as_the_menu(self):
        self.assertEqual(self.config.product_order, "sequence")
        beers = self.env["product.template"].search([("pos_categ_ids", "=", self.env.ref(
            "elite_loket_pos.pos_category_pivo").id)], order="sequence")
        self.assertEqual(beers.mapped("name")[:4], ["Starý Hrad světlé 0,5 l", "Starý Hrad tmavé 0,5 l",
                                                    "Starý Hrad řezané 0,5 l", "Starý Hrad světlé 0,3 l"])
        self.assertEqual(beers[-3:].mapped("name"), ["Starý Hrad světlé 1,5 l", "Starý Hrad tmavé 1,5 l",
                                                     "Starý Hrad řezané 1,5 l"])

    def test_extras(self):
        extras = self.env.ref("elite_loket_pos.pos_category_doplnky")
        self.assertIn(extras, self.config.iface_available_categ_ids)
        self.assertEqual(extras.child_ids.sorted("sequence").mapped("name"), ["Z baru", "Z kuchyně"])
        self.assertEqual(self.product("med").list_price, 30.0)
        self.assertEqual(self.product("kysane_zeli").list_price, 0.0)
        self.assertEqual(self.product("box").taxes_id, self.tax(12.0))
        milk = self.product("mleko_do_kavy")
        self.assertEqual((milk.list_price, milk.pos_categ_ids.name), (10.0, "Káva a čaj"))
        self.assertGreater(milk.sequence, self.product("espresso").sequence)

    def test_kitchen_notes(self):
        notes = self.config.note_ids.sorted(lambda n: (n.sequence, n.id))
        self.assertEqual(notes.mapped("name"), ["Bez česneku", "Bez bylinek", "Bez cibule",
                                                "Rajčatová", "Česneková", "Hořčičná", "Kečup", "Majonéza"])
        # courses are set with the till's Course button, not with notes (a note does not say which item)
        self.assertFalse(self.env["pos.note"].search([("name", "in", ["1. chod", "2. chod"])]))

    def test_side_choice(self):
        side = self.env.ref("elite_loket_pos.attribute_priloha")
        self.assertEqual(side.create_variant, "no_variant")
        for kod in ("rytir_kure", "rytir_teleci", "lyulya_kebab", "kridla_omacka"):
            line = self.product(kod).attribute_line_ids
            self.assertEqual(line.attribute_id, side, kod)
            self.assertEqual(line.value_ids.mapped("name"), ["Brambory", "Hranolky"])
            self.assertEqual(len(self.product(kod).product_variant_ids), 1)
        self.assertFalse(self.product("kachna").attribute_line_ids)

    def test_update_of_existing_till(self):
        """The 18.0.1.1.0 migration brings a till installed before to the same state."""
        printer = self.env["pos.printer"].create({
            "name": "Kuchyň", "printer_type": "epson_epos", "epson_printer_ip": "127.0.0.1",
            "product_categories_ids": [(6, 0, self.env.ref("elite_loket_pos.pos_category_kuchyne").ids)]})
        self.config.write({"product_order": "name", "is_order_printer": True, "printer_ids": [(6, 0, printer.ids)]})
        wine, kebab = self.product("vino_rozlevane"), self.product("lyulya_kebab")
        wine.name = "Rozlévané víno 0,2 l"
        kebab.pos_categ_ids = self.env.ref("elite_loket_pos.pos_category_hlavni")
        self.product("bozkov").sequence = 1
        spec = importlib.util.spec_from_file_location(
            "loket_migration", file_path("elite_loket_pos/migrations/18.0.1.1.0/post-migrate.py"))
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        migration.migrate(self.env.cr, "18.0.1.0.0")
        self.env.invalidate_all()
        self.assertEqual(self.config.product_order, "sequence")
        self.assertEqual(wine.name, "Rozlévané víno bílé 0,2 l")
        self.assertEqual(kebab.pos_categ_ids, self.env.ref("elite_loket_pos.pos_category_rytirske"))
        self.assertGreater(self.product("bozkov").sequence, self.product("finlandia").sequence)
        self.assertIn(self.env.ref("elite_loket_pos.pos_category_doplnky_kuchyne"), printer.product_categories_ids)
