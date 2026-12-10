from odoo import api, models


class VetReservationPlanning(models.Model):
    _inherit = "elite.vet.reservation"

    @api.model
    def _staff_shift_room(self, shift):
        """A nurse's planned shift has no room of its own (only doctors' shifts go to the
        reservations); its plan section knows it (Ordinace 1 Ranní -> Ordinace 1)."""
        return super()._staff_shift_room(shift) or shift.planning_slot_id.row_id.room_id
