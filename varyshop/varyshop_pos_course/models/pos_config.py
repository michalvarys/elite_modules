from odoo import fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    varyshop_courses = fields.Boolean(
        string="Courses",
        default=False,
        help="Waiters put items into courses (Course 1, 2, 3…); kitchen tickets group them by course.",
    )
