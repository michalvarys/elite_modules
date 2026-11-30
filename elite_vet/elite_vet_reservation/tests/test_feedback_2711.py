"""Requests of 27. 11.: cancel without the e-mail to the client, reception's notes to the day;
28. 11.: Nedorazil only from the start of the reservation."""
from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import ReservationCase

WED = date(2026, 10, 14)


@tagged("post_install", "-at_install")
class TestFeedback2711(ReservationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.reception = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "T2711 recepce", "login": "t2711_reception",
            "groups_id": [(6, 0, [cls.env.ref("base.group_user").id,
                                  cls.env.ref("elite_vet_reservation.group_reservation_reception").id])]})

    def mails_to(self, email):
        return self.env["mail.mail"].search([("email_to", "ilike", email)])

    def logged(self, reservation, text):
        return any(text in (m.body or "") for m in reservation.message_ids)

    # ---------- cancel without the e-mail ----------
    def test_cancel_without_mail(self):
        r = self.reservation(start=self.dt(WED, 9, 0))
        before = len(self.mails_to("klient@example.cz"))
        r.with_context(ev_no_cancel_mail=True).action_cancel("clinic")
        self.assertEqual(r.state, "cancelled")
        self.assertEqual(len(self.mails_to("klient@example.cz")), before)
        self.assertTrue(self.logged(r, "Klient nebyl o zrušení informován."))

    def test_cancel_wizard_mail_switch(self):
        Wizard = self.env["elite.vet.reservation.cancel.wizard"]
        quiet = self.reservation(start=self.dt(WED, 9, 0))
        loud = self.reservation(start=self.dt(WED, 10, 0))
        before = self.mails_to("klient@example.cz")
        Wizard.create({"reservation_id": quiet.id, "send_email": False, "message": "nic"}).action_cancel()
        self.assertEqual(quiet.state, "cancelled")
        self.assertEqual(self.mails_to("klient@example.cz"), before)
        self.assertFalse(quiet.cancel_message)
        Wizard.create({"reservation_id": loud.id, "message": "Lékařka onemocněla."}).action_cancel()
        new = self.mails_to("klient@example.cz") - before
        self.assertEqual(len(new), 1)
        self.assertIn("Lékařka onemocněla.", new.body_html)

    # ---------- notes to the day ----------
    def test_day_note_on_the_board(self):
        Note = self.env["elite.vet.room.note"].with_user(self.reception)
        day = Note.create({"date": WED, "text": "Odpoledne porada"})
        room = Note.create({"date": WED, "text": "Jen očkování", "room_id": self.room1.id})
        data = self.env["elite.vet.reservation"].board_data(str(WED))
        self.assertEqual(data["day_notes"], [{"id": day.id, "text": "Odpoledne porada"}])
        rooms = {r["id"]: r for r in data["rooms"]}
        self.assertEqual(rooms[self.room1.id]["notes"], [{"id": room.id, "text": "Jen očkování"}])
        self.assertEqual(self.env["elite.vet.reservation"].board_data("2026-10-15")["day_notes"], [])
        # reception edits and deletes them as well
        day.write({"text": "Porada zrušena"})
        room.unlink()
        self.assertFalse(room.exists())

    def test_repeated_day_note(self):
        self.env["elite.vet.room.note"].create({"date": WED, "text": "Úklid", "repeat_rule": "daily",
                                               "repeat_end": "count", "repeat_count": 3})
        notes = self.env["elite.vet.room.note"].search([("text", "=", "Úklid")])
        self.assertEqual(len(notes), 3)
        self.assertFalse(notes.room_id)


@tagged("post_install", "-at_install")
class TestNoShowFromStart(ReservationCase):
    """Request 28. 11.: Nedorazil only once the reservation has started."""

    def test_no_show_not_before_start(self):
        now = fields.Datetime.now().replace(second=0, microsecond=0)
        later = self.reservation(start=now + timedelta(hours=2))
        self.assertFalse(later.has_started)
        with self.assertRaises(UserError):
            later.action_no_show()
        self.assertEqual(later.state, "confirmed")
        started = self.reservation(start=now - timedelta(minutes=5))
        self.assertTrue(started.has_started)
        started.action_no_show()
        self.assertEqual(started.state, "no_show")

    def test_delete_sends_nothing(self):
        """Request 30. 11.: deleting a reservation (Akce → Smazat) never tells the client."""
        r = self.reservation(start=self.dt(WED, 9, 0))
        before = self.env["mail.mail"].search([]).ids
        r.unlink()
        self.assertFalse(r.exists())
        # the unsent confirmation goes with the record; nothing new is queued
        self.assertFalse(self.env["mail.mail"].search([("id", "not in", before)]))


@tagged("post_install", "-at_install")
class TestBlockList(ReservationCase):
    """Request 30. 11.: Rezervace → Blokace, a list to select blocks and delete them at once."""

    def test_block_list_select_and_delete(self):
        from odoo.exceptions import AccessError
        R = self.env["elite.vet.reservation"]
        reception = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "T3011 recepce", "login": "t3011_reception",
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id,
                                  self.env.ref("elite_vet_reservation.group_reservation_reception").id])]})
        plain = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "T3011 bez práv", "login": "t3011_plain",
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id])]})
        blocks = R.create([{"kind": "block", "state": "confirmed", "block_reason": "Školení %d" % h,
                            "room_id": self.room1.id, "start": self.dt(WED, h), "stop": self.dt(WED, h, 30)}
                           for h in (12, 13, 14)])
        action = self.env.ref("elite_vet_reservation.action_block_list")
        views = R.with_user(reception).get_views([(v.view_id.id, v.view_mode) for v in action.view_ids]
                                                  + [(action.search_view_id.id, "search")])
        self.assertIn("block_reason", views["views"]["list"]["arch"])
        listed = R.with_user(reception).search(eval(action.domain))
        self.assertTrue(blocks <= listed)
        self.assertFalse(listed.filtered(lambda r: r.kind != "block"))
        with self.assertRaises(AccessError):
            blocks[:2].with_user(plain).unlink()
        blocks[:2].with_user(reception).unlink()
        self.assertEqual(blocks.exists(), blocks[2])
