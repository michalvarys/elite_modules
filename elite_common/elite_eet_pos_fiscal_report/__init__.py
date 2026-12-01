from . import models


def post_init_hook(env):
    """Payment methods registered in EET are fiscal, so the accountant's report matches EET."""
    env["pos.payment.method"].with_context(active_test=False).search(
        [("eet_register", "=", True), ("fiscal_report", "=", False)]
    ).write({"fiscal_report": True})
