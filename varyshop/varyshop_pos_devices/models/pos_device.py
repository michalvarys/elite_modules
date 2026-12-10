import re
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

ONLINE_WINDOW = timedelta(minutes=3)  # the app reports every minute
COMMANDS = [
    ("reload", "Reload the POS"),
    ("test_receipt", "Test receipt"),
    ("test_kitchen", "Test kitchen ticket"),
    ("diagnostics", "Send diagnostics"),
]
REPORTED_FIELDS = (
    "name", "app_version", "os_info", "arch", "rustdesk_id",
    "receipt_info", "kitchen_info", "queue_info", "problems",
)


class VaryshopPosDevice(models.Model):
    """A computer running the Varyshop POS app, as last reported by the app."""

    _name = "varyshop.pos.device"
    _description = "Varyshop POS device"
    _order = "last_seen desc, id desc"

    name = fields.Char(string="Computer", required=True, readonly=True)
    device_key = fields.Char(required=True, readonly=True, index=True, copy=False,
                             help="Random id of the app installation")
    active = fields.Boolean(default=True)
    note = fields.Char(help="Where the computer is, e.g. Bar at the entrance")
    config_id = fields.Many2one("pos.config", string="Point of Sale", readonly=True, index=True)
    company_id = fields.Many2one(related="config_id.company_id", store=True, index=True)
    user_id = fields.Many2one("res.users", string="Logged in user", readonly=True)
    app_version = fields.Char(readonly=True)
    os_info = fields.Char(string="System", readonly=True)
    arch = fields.Char(string="Architecture", readonly=True)
    rustdesk_id = fields.Char(string="RustDesk ID", readonly=True)
    receipt_info = fields.Char(string="Receipt printer", readonly=True)
    kitchen_info = fields.Char(string="Kitchen printer", readonly=True)
    queue_info = fields.Char(string="Print queue", readonly=True)
    problems = fields.Text(string="Recent problems", readonly=True)
    last_seen = fields.Datetime(readonly=True, index=True)
    online = fields.Boolean(compute="_compute_online", search="_search_online")
    diagnostics = fields.Text(readonly=True)
    diagnostics_at = fields.Datetime(string="Diagnostics received", readonly=True)
    command = fields.Selection(COMMANDS, string="Waiting command", readonly=True)
    command_at = fields.Datetime(string="Command sent", readonly=True)
    last_command_result = fields.Char(readonly=True)

    _sql_constraints = [
        ("device_key_unique", "unique(device_key)", "This app installation is already registered."),
    ]

    @api.depends("last_seen")
    def _compute_online(self):
        limit = fields.Datetime.now() - ONLINE_WINDOW
        for device in self:
            device.online = bool(device.last_seen and device.last_seen >= limit)

    def _search_online(self, operator, value):
        if operator not in ("=", "!=") or not isinstance(value, bool):
            raise UserError(_("Unsupported search on online"))
        limit = fields.Datetime.now() - ONLINE_WINDOW
        positive = (operator == "=") == value
        return [("last_seen", ">=", limit)] if positive else ["|", ("last_seen", "=", False), ("last_seen", "<", limit)]

    # ------------------------------------------------------------------ from the app

    @api.model
    def heartbeat(self, vals):
        """Called by the app every minute. Returns the waiting command (and clears it).

        :param vals: {device_key, name, app_version, os_info, arch, rustdesk_id, config_id,
                      receipt_info, kitchen_info, queue_info, problems,
                      diagnostics (optional), command_result (optional)}
        """
        key = (vals.get("device_key") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", key):
            raise UserError(_("Invalid device key"))
        Device = self.sudo().with_context(active_test=False)
        device = Device.search([("device_key", "=", key)], limit=1)
        data = {f: (str(vals.get(f) or "")[:2000] if f == "problems" else str(vals.get(f) or "")[:250])
                for f in REPORTED_FIELDS}
        data["name"] = data["name"] or _("Unknown computer")
        config = self.env["pos.config"].browse(int(vals.get("config_id") or 0)).exists()
        # Only points of sale the reporting user can see (multi-company rules).
        if config and not self.env["pos.config"].search_count([("id", "=", config.id)]):
            config = self.env["pos.config"]
        data.update({
            "config_id": config.id or (device.config_id.id if device else False),
            "user_id": self.env.uid,
            "last_seen": fields.Datetime.now(),
        })
        if vals.get("diagnostics"):
            data.update({"diagnostics": str(vals["diagnostics"])[:200000], "diagnostics_at": fields.Datetime.now()})
        if vals.get("command_result"):
            data["last_command_result"] = str(vals["command_result"])[:250]
        if device:
            command = device.command
            data.update({"command": False, "command_at": False})
            device.write(data)
        else:
            command = False
            Device.create(dict(data, device_key=key))
        return {"command": command or False}

    # ------------------------------------------------------------------ back office

    def action_connect(self):
        self.ensure_one()
        if not self.rustdesk_id:
            raise UserError(_("This computer has not reported a RustDesk ID. Is RustDesk installed there?"))
        # Client action: act_url would make the rustdesk:// link a path of this website.
        return {
            "type": "ir.actions.client",
            "tag": "varyshop_rustdesk_connect",
            "params": {"url": "rustdesk://connection/new/%s" % re.sub(r"\s+", "", self.rustdesk_id)},
        }

    def _send_command(self, command):
        self.write({"command": command, "command_at": fields.Datetime.now(), "last_command_result": False})
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "info",
                "message": _("The device runs the command within a minute (when it is online)."),
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    def action_reload(self):
        return self._send_command("reload")

    def action_test_receipt(self):
        return self._send_command("test_receipt")

    def action_test_kitchen(self):
        return self._send_command("test_kitchen")

    def action_request_diagnostics(self):
        return self._send_command("diagnostics")
