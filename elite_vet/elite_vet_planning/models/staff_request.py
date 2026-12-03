from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

# Codes of the request table, in the order of the picker. Short labels are what the cell shows.
REQUEST_CODES = [
    ("can", "Can work"),
    ("morning", "Morning only"),
    ("afternoon", "Afternoon only"),
    ("off", "Cannot work / off"),
    ("D", "Vacation"),
    ("NV", "Time off in lieu"),
    ("L", "Doctor's visit"),
    ("PN", "Sick leave (PN)"),
    ("S", "Training / congress"),
    # Request 3. 12.: a label the management creates (label_id), and a day with only a note.
    ("label", "Label"),
    ("note", "Note only"),
]
SHORT = {"can": "✓", "morning": "R", "afternoon": "O", "off": "×", "D": "D", "NV": "NV",
         "L": "L", "PN": "PN", "S": "Š", "label": "?", "note": "✎"}
# Codes offered as buttons in the picker (labels have their own buttons, "note" is the note field).
PICKER_CODES = ("can", "morning", "afternoon", "off", "D", "NV", "L", "PN", "S")
LABEL_COLOR = "#64748b"
# What a team member may enter for herself; absences are decided by the management.
SELF_CODES = ("can", "morning", "afternoon", "off")
ABSENCE_CODES = ("D", "NV", "L", "PN", "S")
# Absences counted as worked time (a daily fond each working day): vacation and doctor's visit only
# (request 16. 11.). NV is time off for overtime already worked, PN and Š (training) are not worked - 0 h.
CREDITED_CODES = ("D", "L")


def request_short(req):
    """What a request cell shows: the code's letter, or the label's short text."""
    if req.code == "label":
        return req.label_id.short or "?"
    return SHORT.get(req.code, "")


class StaffLabel(models.Model):
    """Request 3. 12. (Lucie): own labels of the requests table, created by the roster manager
    (e.g. "Svatba", "Kurz RTG") instead of writing them as a note."""

    _name = "elite.vet.staff.label"
    _description = "Request label"
    _order = "sequence, name"

    name = fields.Char(string="Name", required=True)
    short = fields.Char(string="Short", size=6, help="What the cell shows; empty = the first letters of the name.")
    color = fields.Char(string="Colour", default=LABEL_COLOR, help="Hex colour, e.g. #0ea5e9.")
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _sql_constraints = [("name_unique", "unique(name)", "A label with this name already exists.")]

    @api.model
    def default_short(self, name):
        words = (name or "").split()
        if len(words) > 1:
            return "".join(w[0] for w in words[:3]).upper()
        return (name or "?")[:3]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals["name"] = (vals.get("name") or "").strip()
            if not vals.get("short"):
                vals["short"] = self.default_short(vals["name"])
        return super().create(vals_list)


class StaffRequest(models.Model):
    """One day of one team member: availability (her own wish) or absence (management)."""

    _name = "elite.vet.staff.request"
    _description = "Availability and absences"
    _order = "date, member_id"

    member_id = fields.Many2one("elite.vet.doctor", string="Team member", required=True, ondelete="cascade",
                                index=True)
    date = fields.Date(string="Date", required=True, index=True)
    code = fields.Selection(REQUEST_CODES, string="Record", required=True)
    note = fields.Char(string="Note")
    label_id = fields.Many2one("elite.vet.staff.label", string="Label", ondelete="restrict")
    is_absence = fields.Boolean(string="Absence", compute="_compute_is_absence", store=True)
    entered_by_member = fields.Boolean(string="Entered by themselves", readonly=True,
                                       help="Entered in My availability.")

    _sql_constraints = [
        ("member_date_unique", "unique(member_id, date)", "A person has only one record per day."),
    ]

    @api.constrains("code", "label_id")
    def _check_label(self):
        for rec in self:
            if rec.code == "label" and not rec.label_id:
                raise ValidationError(_("Choose the label."))

    @api.depends("code")
    def _compute_is_absence(self):
        for rec in self:
            rec.is_absence = rec.code in ABSENCE_CODES

    @api.depends("member_id", "date", "code", "label_id")
    def _compute_display_name(self):
        labels = dict(self._fields["code"]._description_selection(self.env))
        for rec in self:
            rec.display_name = "%s · %s · %s" % (rec.member_id.initials or rec.member_id.name or "",
                                                  rec.date and rec.date.strftime("%d. %m.") or "",
                                                  rec.label_id.name if rec.code == "label" else labels.get(rec.code, ""))


class StaffMonthNote(models.Model):
    """Long note at the end of a member's row in Požadavky na směny, one per month."""

    _name = "elite.vet.staff.month.note"
    _description = "Month note"

    member_id = fields.Many2one("elite.vet.doctor", string="Team member", required=True, ondelete="cascade")
    month = fields.Date(string="Month", required=True, help="First day of the month.")
    note = fields.Text(string="Note")

    _sql_constraints = [
        ("member_month_unique", "unique(member_id, month)", "There is one note per month."),
    ]

    @api.constrains("month")
    def _check_month(self):
        for rec in self:
            if rec.month.day != 1:
                raise ValidationError(_("A month is stored as its first day."))
