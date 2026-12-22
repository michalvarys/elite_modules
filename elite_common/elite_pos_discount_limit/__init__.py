from . import models


def post_init_hook(env):
    """Tills that exist before the install get the default presets too (a field default only fills new tills)."""
    presets = env["pos.discount.preset"].search([])
    env["pos.config"].search([("elite_discount_preset_ids", "=", False)]).elite_discount_preset_ids = presets
