import json
import logging
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

QUEUE_TYPE = "varyshop_queue"
# A job claimed by an app that never reported back is offered again after this delay.
STALE_CLAIM = timedelta(minutes=2)
# After this many failed attempts a job stops being retried (it stays visible as failed).
MAX_ATTEMPTS = 30
MAX_AGE_PARAM = "varyshop_pos_print_queue.max_age_minutes"
DEFAULT_MAX_AGE = 120
KEEP_DAYS = 14

class PosPrintJob(models.Model):
    """A kitchen/bar ticket waiting to be printed by the Varyshop POS app on the till."""

    _name = "pos.print.job"
    _description = "POS print job"
    _order = "id desc"

    name = fields.Char(required=True, readonly=True)
    printer_id = fields.Many2one("pos.printer", required=True, ondelete="cascade", index=True, readonly=True)
    config_id = fields.Many2one("pos.config", required=True, ondelete="cascade", index=True, readonly=True)
    company_id = fields.Many2one(related="config_id.company_id", store=True, index=True)
    order_id = fields.Many2one("pos.order", ondelete="set null", index=True, readonly=True)
    payload = fields.Text(required=True, readonly=True, help="Ticket data as JSON, printed by the app")
    state = fields.Selection(
        [
            ("pending", "Waiting"),
            ("printing", "Printing"),
            ("done", "Printed"),
            ("failed", "Failed"),
            ("expired", "Expired"),
        ],
        default="pending",
        required=True,
        index=True,
        readonly=True,
    )
    attempts = fields.Integer(readonly=True)
    agent = fields.Char(string="Printed by", readonly=True, help="The till (app) that took the job")
    claimed_at = fields.Datetime(readonly=True)
    printed_at = fields.Datetime(readonly=True)
    error = fields.Char(readonly=True)
    source = fields.Char(string="Sent from", readonly=True, help="Device that sent the order")

    # ------------------------------------------------------------------ from the POS

    @api.model
    def _job_name(self, data):
        titles = {
            "New": _("New order"),
            "Cancelled": _("Cancelled"),
            "Note": _("Note changed"),
            "Message": _("Message"),
        }
        where = _("Table %s", data["table"]) if data.get("table") else (data.get("tracking") or "")
        title = titles["New"] if data.get("full") else titles.get(data.get("title"), data.get("title") or "")
        return " – ".join(part for part in (str(where), str(title)) if part) or _("Ticket")

    @api.model
    def create_from_ui(self, jobs):
        """Called by the POS on any device instead of printing to a queue printer.

        :param jobs: list of {printer_id, config_id, order_id, payload (dict), source}
        :return: ids of the created jobs
        """
        vals_list = []
        for job in jobs:
            printer = self.env["pos.printer"].browse(int(job["printer_id"])).exists()
            config = self.env["pos.config"].browse(int(job["config_id"])).exists()
            if not printer or printer.printer_type != QUEUE_TYPE:
                raise UserError(_("Printer %s does not print through the Varyshop POS queue.", job.get("printer_id")))
            if not config:
                raise UserError(_("Point of sale %s does not exist.", job.get("config_id")))
            if not config.varyshop_print_queue:
                raise UserError(_("The print queue is off for %s.", config.name))
            payload = job.get("payload") or {}
            if isinstance(payload, str):
                payload = json.loads(payload)
            order_id = job.get("order_id")
            order = self.env["pos.order"].browse(order_id).exists() if isinstance(order_id, int) else self.env["pos.order"]
            vals_list.append({
                "name": self._job_name(payload),
                "printer_id": printer.id,
                "config_id": config.id,
                "order_id": order.id or False,
                "payload": json.dumps(payload, ensure_ascii=False),
                "source": (job.get("source") or "")[:120],
            })
        return self.create(vals_list).ids

    # ------------------------------------------------------------------ for the app on the till

    @api.model
    def claim(self, config_ids, agent, limit=10):
        """Hands out waiting jobs of the given points of sale to one app, each job to one app only.

        :return: list of {id, printer_id, printer_name, address, payload, created}
        """
        # Only points of sale with the print queue switched on in Odoo hand out jobs.
        configs = self.env["pos.config"].search([
            ("id", "in", [int(c) for c in config_ids]),
            ("varyshop_print_queue", "=", True),
        ])
        if not configs:
            return []
        now = fields.Datetime.now()
        max_age = int(self.env["ir.config_parameter"].sudo().get_param(MAX_AGE_PARAM, DEFAULT_MAX_AGE))
        self.search([
            ("state", "=", "pending"),
            ("config_id", "in", configs.ids),
            ("create_date", "<", now - timedelta(minutes=max_age)),
        ]).write({"state": "expired", "error": _("Not printed within %s minutes", max_age)})
        self.search([
            ("state", "=", "printing"),
            ("config_id", "in", configs.ids),
            ("claimed_at", "<", now - STALE_CLAIM),
        ]).write({"state": "pending"})
        self.flush_model()
        self.env.cr.execute(
            """SELECT id FROM pos_print_job
                WHERE state = 'pending' AND config_id IN %s
             ORDER BY id
                LIMIT %s
           FOR UPDATE SKIP LOCKED""",
            (tuple(configs.ids), int(limit)),
        )
        jobs = self.browse([row[0] for row in self.env.cr.fetchall()])
        result = []
        for job in jobs:
            job.write({
                "state": "printing",
                "agent": (agent or "")[:120],
                "claimed_at": now,
                "attempts": job.attempts + 1,
            })
            result.append({
                "id": job.id,
                "printer_id": job.printer_id.id,
                "printer_name": job.printer_id.name,
                "address": job.printer_id.queue_address or "",
                "payload": job.payload,
                "created": fields.Datetime.to_string(job.create_date),
            })
        return result

    @api.model
    def report(self, results):
        """The app's answer per job: {id, ok, error}. Failed jobs are offered again later."""
        now = fields.Datetime.now()
        for res in results:
            job = self.browse(int(res["id"])).exists()
            if not job or job.state != "printing":
                continue
            if res.get("ok"):
                job.write({"state": "done", "printed_at": now, "error": False})
            else:
                job.write({
                    "state": "failed" if job.attempts >= MAX_ATTEMPTS else "pending",
                    "error": (res.get("error") or _("Printing failed"))[:250],
                })
        return True

    # ------------------------------------------------------------------ back office

    def action_print_again(self):
        self.write({"state": "pending", "attempts": 0, "error": False, "claimed_at": False})
        return True

    @api.autovacuum
    def _gc_old_jobs(self):
        limit = fields.Datetime.now() - timedelta(days=KEEP_DAYS)
        self.sudo().search([("state", "in", ("done", "expired", "failed")), ("create_date", "<", limit)]).unlink()
