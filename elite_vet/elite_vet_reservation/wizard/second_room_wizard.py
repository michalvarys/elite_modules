import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..models.reservation import TZ


class SecondRoomWizard(models.TransientModel):
    """Duplicate a reservation into a second room for a procedure that needs two doctors."""

    _name = "elite.vet.reservation.second.room.wizard"
    _description = "Přidat druhou ordinaci"

    reservation_id = fields.Many2one("elite.vet.reservation", required=True, readonly=True, ondelete="cascade")
    original_room_id = fields.Many2one(related="reservation_id.room_id", string="Původní ordinace")
    original_doctor_id = fields.Many2one(related="reservation_id.doctor_id", string="Původní lékařka")
    start = fields.Datetime(related="reservation_id.start", string="Začátek")
    stop = fields.Datetime(related="reservation_id.stop", string="Konec")
    room_id = fields.Many2one("elite.vet.room", string="Druhá ordinace", required=True,
                              domain="[('id', '!=', original_room_id)]")
    serving_doctor_ids = fields.Many2many("elite.vet.doctor", compute="_compute_serving_doctors",
                                             string="Ve službě")
    doctor_id = fields.Many2one("elite.vet.doctor", string="Druhá lékařka",
                                domain="[('accepts_bookings', '=', True), ('id', '!=', original_doctor_id)]",
                                help="Předvyplní se lékařka, která má v druhé ordinaci v tu dobu službu.")
    # Request 8. 11.: like the reservation form, a taken second room can be used after a yes.
    overlap_warning = fields.Char(string="Upozornění na obsazený termín", compute="_compute_overlap_warning")
    overlap_can_override = fields.Boolean(compute="_compute_overlap_warning")
    allow_overlap = fields.Boolean(string="Přesto uložit")

    @api.depends("room_id", "reservation_id", "doctor_id")
    def _compute_overlap_warning(self):
        for w in self:
            r = w.reservation_id
            clash = r._overlap_clash([w.room_id.id]) if w.room_id and r.start and r.stop else False
            w.overlap_warning = _("Termín je obsazený: %s.") % clash.name if clash else False
            w.overlap_can_override = bool(clash) and r._overlap_overridable(clash)
            if not clash and w.room_id and w.doctor_id:
                # request 23. 11.: the second doctor has another reservation elsewhere at that time
                busy = r._doctor_busy(w.doctor_id, r.start, r.stop, w.room_id, [r.id])
                if busy:
                    w.overlap_warning = r._doctor_clash_text(w.doctor_id, busy)
                    w.overlap_can_override = True

    @api.depends("room_id", "reservation_id")
    def _compute_serving_doctors(self):
        for w in self:
            w.serving_doctor_ids = w._serving_doctors()

    def _serving_doctors(self):
        """Doctors on duty in the second room for the whole procedure (except the original one)."""
        Doctor = self.env["elite.vet.doctor"]
        r = self.reservation_id
        if not (self.room_id and r):
            return Doctor
        A = self.env["elite.vet.availability"]
        day = pytz.utc.localize(r.start).astimezone(TZ).date()
        start_min, stop_min = A.utc_to_local_minutes(r.start, day), A.utc_to_local_minutes(r.stop, day)
        out = Doctor
        for a in self.env["elite.vet.doctor.assignment"].search(
                [("date", "=", day), ("room_id", "=", self.room_id.id),
                 ("doctor_id.accepts_bookings", "=", True)], order="hour_from, id"):
            if a.hour_from * 60 <= start_min and stop_min <= a.hour_to * 60 and a.doctor_id != r.doctor_id:
                out |= a.doctor_id
        return out

    @api.onchange("room_id")
    def _onchange_room(self):
        serving = self._serving_doctors()
        if serving and self.doctor_id not in serving:
            self.doctor_id = serving[:1]

    def action_add(self):
        self.ensure_one()
        if not self.room_id:
            raise UserError(_("Vyberte druhou ordinaci."))
        # Request 30. 11.: a taken room / busy doctor without the tick answered with the raw
        # overlap error of the copy; say what to do instead (the wizard stays open).
        if self.overlap_warning and not (self.overlap_can_override and self.allow_overlap):
            if not self.overlap_can_override:
                raise UserError(_("%s Přes blokaci rezervace uložit nejde – vyberte jinou ordinaci.")
                                % self.overlap_warning)
            raise UserError(_("%s Pokud ji chcete přidat přesto, zaškrtněte „Přesto uložit přes tuto "
                              "rezervaci“ a klikněte znovu na Přidat.") % self.overlap_warning)
        self.reservation_id.add_second_room(self.room_id, self.doctor_id, allow_overlap=self.allow_overlap)
        return {
            "type": "ir.actions.client", "tag": "display_notification",
            "params": {"type": "success",
                       "message": _("Rezervace je teď i v ordinaci %s.") % self.room_id.name,
                       "next": {"type": "ir.actions.act_window_close"}},
        }
