from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.elite_vet_reservation.tests.common import ReservationCase


@tagged("post_install", "-at_install")
class TestPlanner(ReservationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["elite.vet.planning.row"].search([]).write({"active": False})
        Type = cls.env["elite.vet.shift.type"]
        cls.t_morning = Type.create({"name": "T Ranní", "time_from": 8, "time_to": 14})
        Row = cls.env["elite.vet.planning.row"]
        cls.ord1 = Row.create({"name": "Ord 1", "room_id": cls.room1.id, "slot_ids": [
            (0, 0, {"name": "Ranní", "type_id": cls.t_morning.id, "hour_from": 8, "hour_to": 16, "days": "all"}),
            (0, 0, {"name": "Odpolední", "type_id": cls.t_morning.id, "hour_from": 12, "hour_to": 20, "days": "all"}),
        ]})
        cls.helpers = Row.create({"name": "Stáž", "kind": "helpers", "slot_ids": [
            (0, 0, {"name": "Výpomoc", "type_id": cls.t_morning.id, "hour_from": 8, "hour_to": 16, "days": "all"})]})
        cls.morning, cls.afternoon = cls.ord1.slot_ids.sorted("id")
        cls.nurse = cls.env["elite.vet.doctor"].create({"name": "Sestra Plánová", "staff_role": "nurse"})
        cls.day = fields.Date.context_today(cls.env.user) + timedelta(days=10)
        cls.month = cls.day.replace(day=1)
        cls.P = cls.env["elite.vet.planner"]
        cls.Assignment = cls.env["elite.vet.doctor.assignment"]

    def assignments(self, doctor):
        return self.Assignment.search([("doctor_id", "=", doctor.id), ("date", "=", self.day)])

    def test_doctor_shift_goes_to_reservations(self):
        data = self.P.add_shift(self.month, self.morning.id, self.day, self.dr_a.id)
        a = self.assignments(self.dr_a)
        self.assertEqual((a.room_id, a.hour_from, a.hour_to), (self.room1, 8, 16))
        self.assertTrue(a.shift_id.web_visible)
        self.assertIn(a.shift_id.id, [s["id"] for s in data["shifts"]])

    def test_morning_and_afternoon_merge_into_one_service(self):
        self.P.add_shift(self.month, self.morning.id, self.day, self.dr_a.id)
        self.P.add_shift(self.month, self.afternoon.id, self.day, self.dr_a.id)
        a = self.assignments(self.dr_a)
        self.assertEqual(len(a), 1)
        self.assertEqual((a.hour_from, a.hour_to), (8, 20))
        # removing the morning leaves the afternoon as its own service
        morning = self.env["elite.vet.shift"].search([("planning_slot_id", "=", self.morning.id),
                                                      ("date", "=", self.day)])
        self.P.remove_shift(self.month, morning.id)
        a = self.assignments(self.dr_a)
        self.assertEqual((len(a), a.hour_from, a.hour_to), (1, 12, 20))
        data = self.P.load_month(self.month)
        self.assertEqual(data["balance"][self.dr_a.id]["shift_hours"], 8)

    def test_nurse_and_helper_not_in_reservations_nor_web(self):
        self.P.add_shift(self.month, self.morning.id, self.day, self.nurse.id)
        self.P.add_shift(self.month, self.helpers.slot_ids.id, self.day, False, "Praktikantka Eva")
        shifts = self.env["elite.vet.shift"].search([("date", "=", self.day), ("planning_slot_id", "!=", False)])
        self.assertEqual(len(shifts), 2)
        self.assertFalse(any(shifts.mapped("web_visible")))
        self.assertFalse(shifts.mapped("room_id"))
        self.assertFalse(self.assignments(self.nurse))
        with self.assertRaises(UserError):
            self.P.add_shift(self.month, self.morning.id, self.day, False, "Někdo")

    def test_requests_and_self_service(self):
        user = new_test_user(self.env, "sestra_planova", groups="base.group_user")
        self.nurse.user_id = user
        P = self.P.with_user(user)
        P.set_my_request(self.month, self.day, "morning", "do 14")
        req = self.env["elite.vet.staff.request"].search([("member_id", "=", self.nurse.id)])
        self.assertEqual((req.code, req.note, req.entered_by_member), ("morning", "do 14", True))
        with self.assertRaises(UserError):
            P.set_my_request(self.month, self.day, "D")
        with self.assertRaises(UserError):
            P.set_my_request(self.month, fields.Date.context_today(user) - timedelta(days=1), "can")
        with self.assertRaises(AccessError):
            P.load_month(self.month)
        # an absence from the management locks the day for her
        self.P.set_request(self.month, self.nurse.id, self.day, "D")
        with self.assertRaises(UserError):
            P.set_my_request(self.month, self.day, "can")
        mine = P.my_month(self.month)
        self.assertTrue(mine["requests"][fields.Date.to_string(self.day)]["locked"])

    def test_copy_previous_week_skips_absence(self):
        monday = self.day - timedelta(days=self.day.weekday())
        month = monday.replace(day=1)
        prev = monday - timedelta(days=7)
        self.P.add_shift(prev.replace(day=1), self.morning.id, prev, self.dr_a.id)
        self.P.add_shift(prev.replace(day=1), self.morning.id, prev, self.nurse.id)
        self.P.set_request(month, self.nurse.id, monday, "PN")
        result = self.P.copy_previous_week(month, monday)
        copied = self.env["elite.vet.shift"].search([("date", "=", monday), ("planning_slot_id", "=", self.morning.id)])
        if monday.month == month.month:
            self.assertEqual(copied.doctor_id, self.dr_a)
            self.assertTrue(self.assignments_on(self.dr_a, monday))
        self.assertIn("message", result)

    def assignments_on(self, doctor, day):
        return self.Assignment.search([("doctor_id", "=", doctor.id), ("date", "=", day)])

    def test_roster_shift_and_manual_service_are_shown(self):
        shift = self.env["elite.vet.shift"].create({
            "date": self.day, "doctor_id": self.dr_b.id, "type_id": self.t_morning.id,
            "room_id": self.room1.id, "hour_from": 12, "hour_to": 20})
        manual = self.assign(self.dr_a, self.room1, self.day, 8, 12)
        data = self.P.load_month(self.month)
        by_id = {v["id"]: v for v in data["shifts"]}
        self.assertEqual(by_id[shift.id]["slot_id"], self.afternoon.id)
        self.assertTrue(by_id[shift.id]["from_roster"])
        self.assertEqual(by_id[-manual.id]["slot_id"], self.morning.id)
        self.assertTrue(by_id[-manual.id]["assignment"])
        # time change and delete work on the manual service too
        self.P.update_shift(self.month, -manual.id, 8, 11)
        self.assertEqual(manual.hour_to, 11)
        self.P.remove_shift(self.month, -manual.id)
        self.assertFalse(manual.exists())

    def test_adopt_manual_services(self):
        manual = self.assign(self.dr_a, self.room1, self.day, 9, 15)
        result = self.P.adopt_assignments(self.month)
        self.assertIn("Took over 1", result["message"])
        self.assertTrue(manual.exists())
        self.assertEqual(manual.shift_id.planning_slot_id, self.morning)
        self.assertEqual((manual.hour_from, manual.hour_to, manual.room_id), (9, 15, self.room1))
        self.assertFalse([v for v in result["shifts"] if v.get("assignment")])

    def test_manual_service_counts_in_balance(self):
        self.assign(self.dr_a, self.room1, self.day, 8, 12)
        self.P.add_shift(self.month, self.afternoon.id, self.day, self.dr_a.id)   # 12–20, touches the manual 8–12
        b = self.P.load_month(self.month)["balance"][self.dr_a.id]
        self.assertEqual(b["shift_hours"], 12)

    def test_booking_status_says_why(self):
        self.P.add_shift(self.month, self.morning.id, self.day, self.dr_a.id)
        self.dr_b.write({"accepts_bookings": False, "staff_role": "doctor"})
        self.P.add_shift(self.month, self.afternoon.id, self.day, self.dr_b.id)
        self.P.add_shift(self.month, self.morning.id, self.day, self.nurse.id)
        status = {v["member_id"]: v["booking"] for v in self.P.load_month(self.month)["shifts"] if v["id"] > 0}
        self.assertTrue(status[self.dr_a.id]["ok"])
        self.assertFalse(status[self.dr_b.id]["ok"])
        self.assertIn("přijímá rezervace", status[self.dr_b.id]["text"])
        self.assertIsNone(status[self.nurse.id]["ok"])

    def test_labels_created_by_the_manager(self):
        """Request 3. 12. (Lucie): own labels in the requests table instead of a note."""
        data = self.P.set_request(self.month, self.nurse.id, self.day, "label", "celý den", False, "Svatba sestry")
        label = self.env["elite.vet.staff.label"].search([("name", "=", "Svatba sestry")])
        self.assertEqual(label.short, "SS")
        req = [r for r in data["requests"] if r["member_id"] == self.nurse.id][0]
        self.assertEqual((req["code"], req["label_id"], req["short"], req["note"]), ("label", label.id, "SS", "celý den"))
        self.assertIn(label.id, [lb["id"] for lb in data["labels"]])
        self.assertNotIn("label", [c["key"] for c in data["codes"]])
        pill = data["people"][self.nurse.id][fields.Date.to_string(self.day)][0]
        self.assertEqual((pill["kind"], pill["label"], pill["title"]), ("label", "SS", "Svatba sestry"))
        self.assertEqual(data["balance"][self.nurse.id]["credited"], 0, "a label is not worked time")
        # the same name again reuses the label; an existing one by id
        self.P.set_request(self.month, self.dr_a.id, self.day, "label", None, False, "svatba sestry")
        self.assertEqual(self.env["elite.vet.staff.label"].search_count([("name", "=ilike", "svatba sestry")]), 1)
        # note only on an empty day
        data = self.P.set_request(self.month, self.dr_b.id, self.day, "note", "přijde později")
        req = [r for r in data["requests"] if r["member_id"] == self.dr_b.id][0]
        self.assertEqual((req["code"], req["short"]), ("note", "✎"))
        user = new_test_user(self.env, "sestra_stitky", groups="base.group_user")
        with self.assertRaises(AccessError):
            self.env["elite.vet.staff.label"].with_user(user).create({"name": "Nesmí"})
        # the member cannot overwrite the management's label in Moje dostupnost
        self.nurse.user_id = user
        with self.assertRaises(UserError):
            self.P.with_user(user).set_my_request(self.month, self.day, "can")

    def test_read_only_roster_with_own_notes(self):
        """Request 3. 12.: everybody sees the roster; notes only into one's own row."""
        self.P.add_shift(self.month, self.morning.id, self.day, self.dr_a.id)
        self.P.set_request(self.month, self.dr_a.id, self.day + timedelta(days=1), "D", "tajná poznámka vedení")
        user = new_test_user(self.env, "sestra_rozpis", groups="base.group_user")
        self.nurse.user_id = user
        P = self.P.with_user(user)
        data = P.view_month(self.month)
        self.assertEqual(data["me"], self.nurse.id)
        self.assertEqual(data["editable"], [self.nurse.id], "a plain account writes only to itself")
        with self.assertRaises(AccessError):
            P.set_my_day_note(self.month, fields.Date.to_string(self.day), "cizí", self.dr_a.id)
        day = fields.Date.to_string(self.day)
        self.assertTrue(data["people"][self.dr_a.id][day])
        self.assertNotIn("balance", data)
        self.assertNotIn("tajná poznámka vedení", str(data), "the others' notes are not shown")
        data = P.set_my_day_note(self.month, day, "do 14:00")
        self.assertEqual(data["notes"][self.nurse.id][day], "do 14:00")
        req = self.env["elite.vet.staff.request"].search([("member_id", "=", self.nurse.id)])
        self.assertEqual((req.code, req.note, req.entered_by_member), ("note", "do 14:00", True))
        self.assertIn(("note", "do 14:00"), [(r["code"], r["note"]) for r in self.P.load_month(self.month)["requests"]])
        P.set_my_day_note(self.month, day, "")
        self.assertFalse(req.exists())
        # a note on a day with an absence keeps the absence
        self.P.set_request(self.month, self.nurse.id, self.day, "D")
        P.set_my_day_note(self.month, day, "svatba")
        req = self.env["elite.vet.staff.request"].search([("member_id", "=", self.nurse.id)])
        self.assertEqual((req.code, req.note), ("D", "svatba"))
        data = P.set_my_month_note(self.month, "v lednu nemůžu ve středy")
        self.assertEqual(data["month_notes"][self.nurse.id], "v lednu nemůžu ve středy")
        self.assertEqual(self.P.load_month(self.month)["notes"][self.nurse.id], "v lednu nemůžu ve středy")
        with self.assertRaises(AccessError):
            P.load_month(self.month)
        with self.assertRaises(AccessError):
            P.set_request(self.month, self.dr_a.id, day, "D")
        portal = new_test_user(self.env, "portal_rozpis", groups="base.group_portal")
        with self.assertRaises(AccessError):
            self.P.with_user(portal).view_month(self.month)

    def test_reception_writes_notes_for_people_without_account(self):
        """Request 6. 12.: nurses without an account write their notes at the reception; people with
        an account stay locked to themselves."""
        reception = new_test_user(self.env, "recepce_rozpis", groups="base.group_user")
        reception.groups_id |= self.env.ref("elite_vet_reservation.group_reservation_reception")
        doctor_user = new_test_user(self.env, "lekarka_rozpis", groups="base.group_user")
        self.dr_a.user_id = doctor_user
        P = self.P.with_user(reception)
        data = P.view_month(self.month)
        self.assertFalse(data["me"])
        self.assertIn(self.nurse.id, data["editable"])
        self.assertNotIn(self.dr_a.id, data["editable"])
        day = fields.Date.to_string(self.day)
        data = P.set_my_day_note(self.month, day, "do 12:00", self.nurse.id)
        self.assertEqual(data["notes"][self.nurse.id][day], "do 12:00")
        req = self.env["elite.vet.staff.request"].search([("member_id", "=", self.nurse.id)])
        self.assertEqual((req.code, req.note, req.entered_by_member), ("note", "do 12:00", False))
        data = P.set_my_month_note(self.month, "v lednu jen ranní", self.nurse.id)
        self.assertEqual(data["month_notes"][self.nurse.id], "v lednu jen ranní")
        with self.assertRaises(AccessError):
            P.set_my_day_note(self.month, day, "přepsáno", self.dr_a.id)
        with self.assertRaises(AccessError):
            P.set_my_month_note(self.month, "přepsáno", self.dr_a.id)
        # once the nurse gets her own account, the reception can no longer write for her
        self.nurse.user_id = new_test_user(self.env, "sestra_s_uctem", groups="base.group_user")
        self.assertNotIn(self.nurse.id, P.view_month(self.month)["editable"])
        with self.assertRaises(AccessError):
            P.set_my_day_note(self.month, day, "", self.nurse.id)

    def test_board_shows_nurses_on_duty(self):
        """Request 10. 12. (Lucie): nurses of the plan next to the doctor in the board header -
        the room comes from the plan section (a nurse's shift has no room of its own)."""
        self.P.add_shift(self.month, self.morning.id, self.day, self.nurse.id)
        rooms = {r["id"]: r for r in self.env["elite.vet.reservation"].board_data(
            fields.Date.to_string(self.day))["rooms"]}
        self.assertEqual([(n["name"], n["time_label"]) for n in rooms[self.room1.id]["staff"]],
                         [("Sestra Plánová", "8:00–16:00")])
        self.assertEqual(rooms[self.room2.id]["staff"], [])
        self.assertFalse(self.assignments(self.nurse), "a nurse never becomes a doctor's service")

