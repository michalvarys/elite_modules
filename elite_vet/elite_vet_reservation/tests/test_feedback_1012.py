"""Requests of 9. and 10. 12. (Lucie): the shift's own time on /rozpis-lekaru, doctors booked
only by the reception, "Podle specializace" without unrelated procedures, nurses on the board."""
import json
from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged

from .common import ReservationCase


@tagged("post_install", "-at_install")
class TestFeedback1012(ReservationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.A = cls.env["elite.vet.availability"]
        cls.Type = cls.env["elite.vet.shift.type"]
        cls.noon = cls.Type.create({"name": "T Polední", "time_from": 10.0, "time_to": 18.0})
        cls.day = fields.Date.context_today(cls.A) + timedelta(days=7)
        for wd in range(7):
            cls.hours(cls, cls.room1, wd, 8.0, 18.0)
        cls.env["elite.vet.setting"].nastaveni().write({
            "booking_require_doctor": True, "booking_max_days_ahead": 60,
            "booking_min_hours_before": 0, "booking_slot_step": 15})

    def test_web_roster_shows_the_shift_time(self):
        """Zika 9–18 with the type Polední 10–18: the website said 10:00–18:00."""
        Shift = self.env["elite.vet.shift"]
        a = Shift.create({"date": self.day, "type_id": self.noon.id, "doctor_id": self.dr_a.id,
                          "hour_from": 9.0, "hour_to": 18.0, "room_id": self.room1.id})
        b = Shift.create({"date": self.day, "type_id": self.noon.id, "doctor_id": self.dr_b.id,
                          "room_id": self.room2.id})
        groups = (a | b).roster_groups()
        self.assertEqual([(g[0], g[1], g[2]) for g in groups],
                         [(self.noon, a, "9:00–18:00"), (self.noon, b, "10:00–18:00")])
        b.hour_from = 9.0
        self.assertEqual([(g[1], g[2]) for g in (a | b).roster_groups()], [(a | b, "9:00–18:00")])

    def test_reception_only_doctor_not_offered_online(self):
        self.assign(self.dr_a, self.room1, self.day, 8.0, 18.0)
        self.assertTrue(self.A.slots(self.vacc, self.day, self.dr_a, scope="web"))
        self.dr_a.booking_via_reception = True
        self.assertFalse(self.A.slots(self.vacc, self.day, self.dr_a, scope="web"))
        self.assertTrue(self.A.slots(self.vacc, self.day, self.dr_a, scope="internal"), "the reception still books her")


@tagged("post_install", "-at_install")
class TestFillTranslations(ReservationCase):

    def test_new_view_texts_get_translated_hand_made_stay(self):
        """A new text of an existing view stays in English after -u (the view already has a
        translation); the migration helper fills it from the PO, a text edited by hand stays."""
        from odoo.addons.elite_vet_reservation.i18n_fill import fill_missing_term_translations
        self.env["res.lang"]._activate_lang("de_DE")
        view = self.env.ref("elite_vet_reservation.booking_widget")
        new, edited = "via reception", "On duty"
        view.update_field_translations("arch_db", {"de_DE": {new: new, edited: "Dienst (von Hand)"}})
        fill_missing_term_translations(self.env, "elite_vet_reservation")
        german = {t["source"]: t["value"] for t in view.get_field_translations("arch_db", langs=["de_DE"])[0]}
        self.assertEqual(german[new], "über die Rezeption")
        self.assertEqual(german[edited], "Dienst (von Hand)")


@tagged("post_install", "-at_install")
class TestFeedback1012Options(HttpCase):

    def options(self):
        resp = self.url_open("/rezervace/api/options",
                             data=json.dumps({"jsonrpc": "2.0", "method": "call", "params": {}}),
                             headers={"Content-Type": "application/json"})
        return resp.json()["result"]

    def test_options_reception_only_and_specializations(self):
        self.env["elite.vet.setting"].nastaveni().write({"web_booking_source": "elite"})
        room = self.env["elite.vet.room"].create({"name": "Ordinace S", "color": "teal"})
        section = self.env["elite.vet.team.section"].create({"name": "Sekce 1012"})
        icon = self.env["elite.vet.team.icon"].search([], limit=1)
        Spec = self.env["elite.vet.team.specialization"]
        cardio = Spec.create({"name": "Kardio 1012", "icon_id": icon.id})
        dental = Spec.create({"name": "Zuby 1012", "icon_id": icon.id})
        Member, Doctor = self.env["elite.vet.team.member"], self.env["elite.vet.doctor"]
        regular = Doctor.create({"name": "MVDr. Běžná 1012", "accepts_bookings": True, "member_id": Member.create(
            {"name": "MVDr. Běžná 1012", "section_id": section.id, "specialization_ids": [(6, 0, dental.ids)]}).id})
        specialist = Doctor.create({"name": "MVDr. Specialistka 1012", "accepts_bookings": True,
                                    "booking_via_reception": True, "member_id": Member.create(
            {"name": "MVDr. Specialistka 1012", "section_id": section.id,
             "specialization_ids": [(6, 0, cardio.ids)]}).id})
        self.env["elite.vet.procedure"].create({"name": "Zubní 1012", "duration": 30, "online": True,
                                                "specialization_ids": [(6, 0, dental.ids)]})
        day = fields.Date.context_today(regular) + timedelta(days=2)
        Assignment = self.env["elite.vet.doctor.assignment"]
        for doctor in (regular, specialist):
            Assignment.create({"doctor_id": doctor.id, "room_id": room.id, "date": day, "hour_from": 9, "hour_to": 17})
        data = self.options()
        doctors = {d["id"]: d for d in data["doctors"]}
        self.assertFalse(doctors[regular.id]["reception_only"])
        self.assertTrue(doctors[specialist.id]["reception_only"])
        self.assertEqual(doctors[specialist.id]["services"],
                         [{"date": fields.Date.to_string(day), "time": "9:00–17:00"}])
        self.assertTrue(all(specialist.id not in p["doctor_ids"] for p in data["procedures"]))
        spec_ids = [s["id"] for s in data["specializations"]]
        self.assertIn(dental.id, spec_ids, "a field with its own procedure")
        # request 10. 12.: the field of a reception-only doctor is offered (the tab says to call)
        self.assertIn(cardio.id, spec_ids, "reception-only doctor's field, no own procedure")
        ortho = Spec.create({"name": "Orto 1012", "icon_id": icon.id})
        no_duty = Doctor.create({"name": "MVDr. Bez služby 1012", "accepts_bookings": True,
                                 "booking_via_reception": True, "member_id": Member.create(
            {"name": "MVDr. Bez služby 1012", "section_id": section.id,
             "specialization_ids": [(6, 0, ortho.ids)]}).id})
        data = self.options()
        doctors = {d["id"]: d for d in data["doctors"]}
        self.assertEqual(doctors[no_duty.id]["services"], [], "listed even without a planned duty")
        self.assertIn(ortho.id, [s["id"] for s in data["specializations"]])
