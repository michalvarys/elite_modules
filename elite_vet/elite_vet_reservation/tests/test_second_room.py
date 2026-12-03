"""Procedure for two doctors (second room), the doctor on duty in the wizard
and light / custom procedure colours."""
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged

from ..models.procedure import LIGHT_COLORS
from .common import ReservationCase


@tagged("post_install", "-at_install")
class TestSecondRoom(ReservationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.R = cls.env["elite.vet.reservation"]
        cls.day = fields.Date.today() + timedelta(days=10)
        cls.reception = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Recepce Druhá", "login": "recepce_druha",
            "groups_id": [(6, 0, [cls.env.ref("base.group_user").id,
                                  cls.env.ref("elite_vet_reservation.group_reservation_reception").id])]})

    def main_reservation(self, **vals):
        return self.reservation(start=self.dt(self.day, 9, 0), doctor_id=self.dr_a.id, **vals)

    def client_mails(self):
        return self.env["mail.mail"].search([("email_to", "ilike", "klient@example.cz")])

    def test_add_copies_and_links(self):
        r = self.main_reservation()
        mail_count = len(self.client_mails())
        d = r.add_second_room(self.room2, self.dr_b)
        self.assertEqual((d.room_id, d.doctor_id, d.start, d.stop), (self.room2, self.dr_b, r.start, r.stop))
        self.assertEqual((d.partner_id, d.pet_name, d.procedure_id), (r.partner_id, r.pet_name, r.procedure_id))
        self.assertEqual((r.linked_reservation_id, d.linked_reservation_id), (d, r))
        self.assertTrue(d.is_second_room and not r.is_second_room)
        self.assertEqual(len(self.client_mails()), mail_count, "the client receives nothing more")

    def test_second_room_busy(self):
        self.reservation(start=self.dt(self.day, 9, 0), room_id=self.room2.id)
        r = self.main_reservation()
        with self.assertRaises(ValidationError):
            r.add_second_room(self.room2, self.dr_b)

    def test_second_room_busy_after_yes(self):
        """Request 8. 11.: the wizard warns about the taken room and adds it after the tick."""
        taken = self.reservation(start=self.dt(self.day, 9, 0), room_id=self.room2.id)
        r = self.main_reservation()
        w = self.env["elite.vet.reservation.second.room.wizard"].with_user(self.reception).create(
            {"reservation_id": r.id, "room_id": self.room2.id, "doctor_id": self.dr_b.id})
        self.assertIn(taken.name, w.overlap_warning)
        self.assertTrue(w.overlap_can_override)
        # request 30. 11.: a clear message instead of the copy's overlap error
        with self.assertRaisesRegex(UserError, "Přesto uložit"):
            w.action_add()
        self.assertFalse(r.linked_reservation_id)
        w.allow_overlap = True
        w.action_add()
        d = r.linked_reservation_id
        self.assertEqual((d.room_id, d.start, d.is_second_room), (self.room2, r.start, True))
        self.assertIn("Uloženo přes obsazený termín", d.message_ids[:1].body)

    def test_second_room_never_over_a_block(self):
        self.R.create({"kind": "block", "state": "confirmed", "block_reason": "Oběd T", "block_scope": "full",
                       "room_id": self.room2.id, "start": self.dt(self.day, 9), "stop": self.dt(self.day, 10)})
        r = self.main_reservation()
        w = self.env["elite.vet.reservation.second.room.wizard"].with_user(self.reception).create(
            {"reservation_id": r.id, "room_id": self.room2.id, "allow_overlap": True})
        self.assertTrue(w.overlap_warning)
        self.assertFalse(w.overlap_can_override)
        with self.assertRaisesRegex(UserError, "Přes blokaci"):
            w.action_add()

    def test_not_twice_nor_same_room(self):
        r = self.main_reservation()
        with self.assertRaises(UserError):
            r.add_second_room(self.room1)
        d = r.add_second_room(self.room2)
        with self.assertRaises(UserError):
            r.add_second_room(self.surgery)
        with self.assertRaises(UserError):
            d.add_second_room(self.surgery)

    def test_reschedule_moves_both(self):
        r = self.main_reservation()
        d = r.add_second_room(self.room2, self.dr_b)
        r.action_reschedule(self.dt(self.day, 11, 0))
        self.assertEqual((d.start, d.stop, d.room_id), (r.start, r.stop, self.room2))
        d.action_reschedule(self.dt(self.day, 13, 0))
        self.assertEqual(r.start, self.dt(self.day, 13, 0))

    def test_reschedule_into_busy_second_room_fails(self):
        r = self.main_reservation()
        r.add_second_room(self.room2, self.dr_b)
        self.reservation(start=self.dt(self.day, 11, 0), room_id=self.room2.id)
        with self.assertRaises(ValidationError):
            r.action_reschedule(self.dt(self.day, 11, 0))

    def test_cancel_main_cancels_both_one_email(self):
        r = self.main_reservation()
        d = r.add_second_room(self.room2, self.dr_b)
        mail_count = len(self.client_mails())
        r.action_cancel()
        self.assertEqual((r.state, d.state), ("cancelled", "cancelled"))
        self.assertEqual(len(self.client_mails()), mail_count + 1)

    def test_cancel_second_only(self):
        r = self.main_reservation()
        d = r.add_second_room(self.room2, self.dr_b)
        mail_count = len(self.client_mails())
        d.action_cancel()
        self.assertEqual((r.state, d.state), ("confirmed", "cancelled"))
        self.assertFalse(r.linked_reservation_id)
        self.assertEqual(len(self.client_mails()), mail_count)
        r.add_second_room(self.surgery)   # possible again

    def test_done_and_reschedule_second_without_email(self):
        r = self.main_reservation()
        d = r.add_second_room(self.room2, self.dr_b)
        mail_count = len(self.client_mails())
        r.action_reschedule(self.dt(self.day, 10, 0))
        self.assertEqual(len(self.client_mails()), mail_count + 1, "only one e-mail about the reschedule")
        r.action_done()
        self.assertEqual(d.state, "done")

    def test_board_shows_link(self):
        r = self.main_reservation()
        r.add_second_room(self.room2, self.dr_b)
        ev = {e["id"]: e for e in self.R.board_data(fields.Date.to_string(self.day))["events"]}
        self.assertEqual(ev[r.id]["linked"], "Ordinace 2 · " + self.dr_b.name)
        self.assertEqual(ev[r.linked_reservation_id.id]["linked"], "Ordinace 1 · " + self.dr_a.name)

    def test_wizard_busy_doctor_needs_the_tick(self):
        """Request 30. 11.: the second doctor has a reservation elsewhere; without the tick the
        wizard says what to do, with it the copy is added."""
        other = self.reservation(start=self.dt(self.day, 9, 0), room_id=self.surgery.id, doctor_id=self.dr_b.id)
        r = self.main_reservation()
        w = self.env["elite.vet.reservation.second.room.wizard"].with_user(self.reception).create(
            {"reservation_id": r.id, "room_id": self.room2.id, "doctor_id": self.dr_b.id})
        self.assertIn(other.name, w.overlap_warning)
        with self.assertRaisesRegex(UserError, "Přesto uložit"):
            w.action_add()
        w.allow_overlap = True
        w.action_add()
        self.assertEqual(r.linked_reservation_id.doctor_id, self.dr_b)

    def test_unpair_makes_both_independent(self):
        """Request 3. 12.: Odpárovat - each time on its own, deleting the original keeps the copy."""
        r = self.main_reservation()
        d = r.add_second_room(self.room2, self.dr_b)
        d.with_user(self.reception).action_unpair_second_room()
        self.assertFalse(r.linked_reservation_id or d.linked_reservation_id or d.is_second_room)
        self.assertIn("Odpárováno", r.message_ids[:1].body)
        d.action_reschedule(self.dt(self.day, 13, 0))
        self.assertEqual(r.start, self.dt(self.day, 9, 0), "the original keeps its time")
        r.action_reschedule(self.dt(self.day, 11, 0))
        self.assertEqual(d.start, self.dt(self.day, 13, 0), "the former copy keeps its time")
        r.with_user(self.reception).unlink()
        self.assertTrue(d.exists() and d.state == "confirmed")
        with self.assertRaises(UserError):
            d.action_unpair_second_room()
        d.add_second_room(self.surgery)   # a normal reservation again: may get a second room

    def test_unpair_orphaned_copy(self):
        """A copy whose main reservation was deleted becomes an ordinary reservation."""
        r = self.main_reservation()
        d = r.add_second_room(self.room2, self.dr_b)
        r.unlink()
        self.assertTrue(d.is_second_room)
        d.action_unpair_second_room()
        self.assertFalse(d.is_second_room)
        ev = {e["id"]: e for e in self.R.board_data(fields.Date.to_string(self.day))["events"]}
        self.assertFalse(ev[d.id]["linked"])

    def test_reception_writes_only_the_service_note(self):
        """Request 3. 12.: Recepce writes the note to a doctor's service like the managers."""
        a = self.assign(self.dr_a, self.room1, self.day, 8.0, 14.0).with_user(self.reception)
        a.note = "do 12:00 jen operace"
        self.assertEqual(a.note, "do 12:00 jen operace")
        self.assertFalse(a.can_edit_service)
        with self.assertRaises(AccessError):
            a.hour_to = 12.0
        with self.assertRaises(AccessError):
            a.unlink()
        doctors = self.R.with_user(self.reception).board_data(fields.Date.to_string(self.day))
        chip = [d for room in doctors["rooms"] for d in room["doctors"] if d["id"] == a.id][0]
        self.assertEqual(chip["note"], "do 12:00 jen operace")
        self.assertTrue(doctors["can_edit_shift_notes"])

    def test_wizard_prefills_doctor_on_duty(self):
        r = self.main_reservation()
        self.assign(self.dr_b, self.room2, self.day, 8.0, 12.0)
        w = Form(self.env["elite.vet.reservation.second.room.wizard"].with_context(default_reservation_id=r.id))
        w.room_id = self.room2
        self.assertEqual(w.doctor_id, self.dr_b)
        w.save().action_add()
        self.assertEqual(r.linked_reservation_id.doctor_id, self.dr_b)


@tagged("post_install", "-at_install")
class TestServingDoctor(ReservationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.day = fields.Date.today() + timedelta(days=10)
        cls.W = cls.env["elite.vet.reservation.wizard"]
        for wd in range(7):
            cls.hours(cls, cls.room1, wd, 8.0, 19.0)
        cls.env["elite.vet.setting"].nastaveni().write({
            "booking_require_doctor": False, "booking_max_days_ahead": 60, "booking_slot_step": 15})

    def form(self, minute):
        ctx = {"default_date": fields.Date.to_string(self.day), "default_minute": minute,
               "default_room_id": self.room1.id}
        f = Form(self.W.with_context(**ctx))
        f.procedure_id = self.vacc
        return f

    def test_single_doctor_on_duty_is_selected(self):
        self.assign(self.dr_a, self.room1, self.day, 8.0, 14.0)
        self.assign(self.dr_b, self.room1, self.day, 14.0, 19.0)
        self.assertEqual(self.form(9 * 60).doctor_id, self.dr_a)
        self.assertEqual(self.form(15 * 60).doctor_id, self.dr_b)

    def test_overlap_offers_choice(self):
        self.assign(self.dr_a, self.room1, self.day, 8.0, 14.0)
        self.assign(self.dr_b, self.room1, self.day, 12.0, 19.0)
        f = self.form(13 * 60)
        self.assertFalse(f.doctor_id)
        self.assertEqual(set(f.serving_doctor_ids.ids), {self.dr_a.id, self.dr_b.id})
        f.serving_doctor_id = self.dr_b
        self.assertEqual(f.doctor_id, self.dr_b)
        w = f.save()
        w.action_step_time()
        self.assertEqual((w.step, w.slot_doctor_id), ("client", self.dr_b))

    def test_no_board_click_no_doctor(self):
        self.assign(self.dr_a, self.room1, self.day, 8.0, 14.0)
        f = Form(self.W.with_context(default_date=fields.Date.to_string(self.day)))
        f.procedure_id = self.vacc
        self.assertFalse(f.doctor_id)


@tagged("post_install", "-at_install")
class TestProcedureColors(ReservationCase):

    def test_light_and_custom_colour(self):
        self.vacc.color = "light_yellow"
        self.assertEqual(self.vacc.color_hex, LIGHT_COLORS["light_yellow"][1])
        self.vacc.custom_color = "#ffeedd"
        self.assertEqual(self.vacc.color_hex, "#ffeedd")
        with Form(self.vacc) as f:
            f.color = "light_blue"
            self.assertFalse(f.custom_color)
        self.assertEqual(self.vacc.color_hex, LIGHT_COLORS["light_blue"][1])
