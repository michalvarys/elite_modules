from datetime import date

from odoo.tests import TransactionCase, tagged

from odoo.addons.elite_vet_planning.models.planner import day_hours, month_balance, working_days


@tagged("post_install", "-at_install")
class TestBalance(TransactionCase):

    def test_day_hours_overlap_counted_once(self):
        self.assertEqual(day_hours([(8, 16), (12, 20)]), 12)
        self.assertEqual(day_hours([(8, 12), (14, 18)]), 8)
        self.assertEqual(day_hours([(8, 16), (9, 15)]), 8)

    def test_night_shift_counts_past_midnight(self):
        """Request 16. 12.: a night 19:30–7:30 is 12 h, not the 4.5 h until midnight."""
        t = self.env["elite.vet.shift.type"].create({"name": "T Noc", "time_from": 19.5, "time_to": 7.5})
        member = self.env["elite.vet.doctor"].create({"name": "Sestra Noc", "weekly_hours": 40})
        shifts = self.env["elite.vet.shift"].create([
            {"date": day, "doctor_id": member.id, "type_id": t.id}
            for day in ("2026-11-02", "2026-11-03", "2026-11-07", "2026-11-30")])
        b = month_balance(member, shifts, self.env["elite.vet.staff.request"],
                          date(2026, 11, 1), date(2026, 11, 30))[member.id]
        self.assertEqual(b["shift_hours"], 48, "also the night that ends in the next month")
        self.assertEqual(b["weekend_hours"], 12)
        self.assertEqual((b["full_day"], b["morning"], b["afternoon"], b["weekend"]), (0, 0, 0, 1))
        self.assertEqual(b["night"], 4, "nights have their own column, weekend nights included")

    def test_day_shift_and_night_on_one_day(self):
        """Request 30. 12.: morning + night on one day is 1 morning and 1 night, not a full day."""
        Type = self.env["elite.vet.shift.type"]
        night = Type.create({"name": "T Noc 2", "time_from": 19.5, "time_to": 7.5})
        morning = Type.create({"name": "T Ranní 2", "time_from": 8, "time_to": 16})
        member = self.env["elite.vet.doctor"].create({"name": "Sestra Den a noc", "weekly_hours": 40})
        shifts = self.env["elite.vet.shift"].create([
            {"date": "2026-11-02", "doctor_id": member.id, "type_id": morning.id},
            {"date": "2026-11-02", "doctor_id": member.id, "type_id": night.id},
            {"date": "2026-11-03", "doctor_id": member.id, "type_id": night.id},
        ])
        b = month_balance(member, shifts, self.env["elite.vet.staff.request"],
                          date(2026, 11, 1), date(2026, 11, 30))[member.id]
        self.assertEqual(b["shift_hours"], 8 + 12 + 12)
        self.assertEqual((b["full_day"], b["morning"], b["afternoon"], b["night"]), (0, 1, 0, 2))

    def test_november_2026_has_20_working_days(self):
        # 17. 11. 2026 is a Tuesday holiday.
        self.assertEqual(len(working_days(date(2026, 11, 1), date(2026, 11, 30))), 20)

    def test_month_balance(self):
        Doctor = self.env["elite.vet.doctor"]
        Type = self.env["elite.vet.shift.type"]
        t = Type.create({"name": "T Bilance", "time_from": 8, "time_to": 16})
        member = Doctor.create({"name": "Sestra Bilance", "weekly_hours": 30})
        Shift = self.env["elite.vet.shift"]
        shifts = Shift.create([
            {"date": "2026-11-02", "doctor_id": member.id, "type_id": t.id, "hour_from": 8, "hour_to": 16},
            {"date": "2026-11-02", "doctor_id": member.id, "type_id": t.id, "hour_from": 12, "hour_to": 20},
            {"date": "2026-11-03", "doctor_id": member.id, "type_id": t.id, "hour_from": 12, "hour_to": 20},
            {"date": "2026-11-04", "doctor_id": member.id, "type_id": t.id, "hour_from": 8, "hour_to": 16},
            {"date": "2026-11-07", "doctor_id": member.id, "type_id": t.id, "hour_from": 10, "hour_to": 18},
        ])
        Req = self.env["elite.vet.staff.request"]
        requests = Req.create([
            {"member_id": member.id, "date": "2026-11-05", "code": "D"},
            {"member_id": member.id, "date": "2026-11-06", "code": "NV"},
            {"member_id": member.id, "date": "2026-11-09", "code": "PN"},
            {"member_id": member.id, "date": "2026-11-08", "code": "D"},   # Sunday: no fond, no credit
            {"member_id": member.id, "date": "2026-11-10", "code": "S"},   # training: not worked (16. 11.)
            {"member_id": member.id, "date": "2026-11-11", "code": "L"},   # doctor's visit: worked
        ])
        b = month_balance(member, shifts, requests, date(2026, 11, 1), date(2026, 11, 30))[member.id]
        self.assertEqual(b["fond"], 120)            # 20 days × 6 h
        self.assertEqual(b["shift_hours"], 12 + 8 + 8 + 8)
        self.assertEqual(b["credited"], 12)         # one D and one L on working days, Š adds nothing
        self.assertEqual((b["full_day"], b["morning"], b["afternoon"], b["weekend"]), (1, 1, 1, 1))
        self.assertEqual(b["absences"]["D"], 2)
        self.assertEqual(b["saldo"], 36 + 12 - 120)
