import re

from odoo.tests import TransactionCase, tagged

FAVICON = "/varyshop_brand/static/img/favicon.ico"


@tagged("post_install", "-at_install")
class TestPosPage(TransactionCase):

    def icons(self, view):
        head = view._get_combined_arch().xpath("//head")[0]
        return head.findtext("title"), [link.get("href") for link in head.xpath("link[@rel='icon']")]

    def test_page(self):
        title, icons = self.icons(self.env.ref("point_of_sale.index"))
        self.assertEqual(title, "Varyshop POS")
        self.assertEqual(set(icons), {FAVICON})

    def test_page_from_fork(self):
        # the varyshop/website fork renamed the title and dropped the icon link in the standard view
        parent = self.env.ref("point_of_sale.index")
        arch = re.sub(r"\s*<link rel=\"icon\"[^>]*/>", "", parent.arch_db.replace("Odoo POS", "VARYSHOP POS"))
        self.assertNotIn('rel="icon"', arch)
        parent.arch_db = arch
        title, icons = self.icons(parent)
        self.assertEqual(title, "Varyshop POS")
        self.assertEqual(icons, [FAVICON])
