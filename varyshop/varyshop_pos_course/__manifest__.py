{
    "name": "Varyshop – chody na pokladně",
    "summary": "Číšník zařadí položky do chodů (Chod 1, 2, 3…), kuchyňský bon je rozdělí pod nadpisy; bony tiskárnám jen s jejich kategoriemi",
    "description": """
Courses for restaurant tills:

* a "Course N" button on the product screen: new items go to the chosen course, the selected item
  (not yet sent to the kitchen) moves with it; each line shows its course;
* kitchen tickets carry the course of every line, so the Varyshop POS app and the print queue
  print them under COURSE 1, COURSE 2… headers;
* every preparation printer gets only the items of its categories, also on the first ticket of an
  order (older Odoo 18 builds printed the whole order to every printer there).
""",
    "version": "18.0.1.0.1",
    "category": "Sales/Point of Sale",
    "author": "Varyshop",
    "website": "https://www.varyshop.eu",
    "license": "LGPL-3",
    "depends": ["pos_restaurant"],
    "data": [
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "varyshop_pos_course/static/src/app/**/*",
        ],
    },
    "installable": True,
}
