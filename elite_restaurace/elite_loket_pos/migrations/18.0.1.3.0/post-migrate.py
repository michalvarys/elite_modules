"""The Loket till marks courses with its Course button now (varyshop_pos_course), so the kitchen notes
"1. chod" and "2. chod" go away: a note does not say which item it belongs to."""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)

COURSE_NOTES = ["1. chod", "2. chod"]


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    notes = env["pos.note"].search([("name", "in", COURSE_NOTES)])
    if notes:
        _logger.info("Loket: removing the kitchen notes %s", ", ".join(notes.mapped("name")))
        notes.unlink()
