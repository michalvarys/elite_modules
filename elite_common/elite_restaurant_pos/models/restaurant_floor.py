from odoo import api, fields, models


class RestaurantFloor(models.Model):
    _inherit = "restaurant.floor"

    elite_table_prefix = fields.Char(
        "Označení stolů",
        help="Krátké označení před číslem stolu na bonech, účtenkách a v pokladně, např. IMI → „IMI 1“. "
             "Rozliší stoly se stejným číslem na různých patrech.")

    @api.model
    def _load_pos_data_fields(self, config_id):
        return super()._load_pos_data_fields(config_id) + ["elite_table_prefix"]
