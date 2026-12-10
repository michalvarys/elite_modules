import uuid
from datetime import timedelta

import pytz
from babel.dates import format_date

from odoo import _, api, fields, models
from odoo.addons.base.models.res_partner import _lang_get
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import get_lang

from .holidays import holiday_name
from .pet import SPECIES
from .recurrence import occurrence_dates

STATES = [
    ("web_new", "Čekající z webu"), ("confirmed", "Potvrzená"), ("done", "Proběhla"),
    ("cancelled", "Zrušená"), ("no_show", "Nedorazil"),
]
BUSY_STATES = ("confirmed", "done")
INACTIVE_STATES = ("cancelled", "no_show")
# Clinic opening hours timezone; must not depend on the acting user's timezone (cron, sudo, web).
TZ = pytz.timezone("Europe/Prague")
WEEKDAY_FIELDS = ("repeat_mon", "repeat_tue", "repeat_wed", "repeat_thu", "repeat_fri", "repeat_sat", "repeat_sun")
# Czech day names hard-coded: must not depend on the user or browser language.
WEEKDAY_ABBR = ["po", "út", "st", "čt", "pá", "so", "ne"]
# Reception books far ahead (vaccination in a year); the website has its own horizon in settings.
RECEPTION_HORIZON_DAYS = 400
# Block scope: "web" closes the time for online booking only, "full" for everyone.
BLOCK_SCOPES = [("web", "Jen web"), ("full", "Úplná")]
# Stable doctor colors on the board (by id), readable with white text.
DOCTOR_COLORS = ["#7c3aed", "#db2777", "#ea580c", "#0891b2", "#4d7c0f", "#b45309", "#2563eb", "#be123c"]
# Blocks (kind "block") are created, moved, edited and deleted by Správce rezervací only (task 16);
# reception and everyone above it (nurse, doctor, room accounts) only see them.
RECEPTION_GROUP = "elite_vet_reservation.group_reservation_reception"
TITLES = {"mvdr.", "mudr.", "dr.", "ing.", "bc.", "mgr.", "phd.", "dipl.", "ph.d."}


def name_initials(full_name):
    """'MVDr. Dana Pokorná' -> 'DP' (titles and dotted abbreviations are skipped)."""
    words = [w for w in (full_name or "").replace(",", " ").split()
             if w.lower() not in TITLES and not w.endswith(".")]
    if not words:
        return ""
    picked = [words[0], words[-1]] if len(words) > 1 else words[:1]
    return "".join(w[0].upper() for w in picked)


def minutes_label(minute):
    return "%d:%02d" % (minute // 60, minute % 60)


def doctor_color(doctor):
    """Doctor color on the board: the one chosen on her form, otherwise a stable color by id.

    Accepts a record or a bare id (id = automatic color) so it can be called from anywhere."""
    if hasattr(doctor, "calendar_color"):
        if doctor.calendar_color:
            return doctor.calendar_color
        doctor = doctor.id
    return DOCTOR_COLORS[(doctor or 0) % len(DOCTOR_COLORS)]


def shift_bands(shifts):
    """Shifts in one room -> (shifts with `lane`, number of lanes, overlaps).

    `shifts` = [{"id", "from", "to", ...}]. Overlapping shifts get different
    lanes (side by side); overlaps = periods when several different doctors
    are on duty: [{"from", "to", "count", "label": "2 lékařky 10:00–14:00"}].
    """
    lane_ends = []   # end of the last shift in each lane
    for s in sorted(shifts, key=lambda x: (x["from"], x["to"])):
        lane = next((i for i, end in enumerate(lane_ends) if end <= s["from"]), None)
        if lane is None:
            lane = len(lane_ends)
            lane_ends.append(0)
        lane_ends[lane] = s["to"]
        s["lane"] = lane
    points = sorted({s["from"] for s in shifts} | {s["to"] for s in shifts})
    overlaps = []
    for f, t in zip(points, points[1:]):
        count = len({s["id"] for s in shifts if s["from"] <= f and t <= s["to"]})
        if count >= 2:
            if overlaps and overlaps[-1]["to"] == f and overlaps[-1]["count"] == count:
                overlaps[-1]["to"] = t
            else:
                overlaps.append({"from": f, "to": t, "count": count})
    for x in overlaps:
        x["label"] = "%d lékařky %s–%s" % (x["count"], minutes_label(x["from"]), minutes_label(x["to"]))
    return shifts, len(lane_ends), overlaps



class DoctorRuleError(UserError):
    """The board's doctor / room rule refused a move (nobody on duty who does the procedure, the
    procedure is not done in that room). Unlike a collision it can be overridden: the move dialog
    offers "Přesto přesunout" and calls again with force=True."""

class OverlapRuleError(ValidationError):
    """The time is taken by another reservation or a WinVet entry. Request 4. 11. (Lucie): unlike a
    full block this can be overridden; the wizard, the move dialog and the till ask first and call
    again with the context key ev_allow_overlap (Recepce and up only)."""

class VetReservation(models.Model):
    """Reservations and blocks in one table so the board reads a single source.

    Overlaps are enforced here, not only in the availability engine: the engine
    suggests what to offer, but the write under the room lock has the final say.
    """

    _name = "elite.vet.reservation"
    _description = "Rezervace"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "start, id"

    name = fields.Char(compute="_compute_name", store=True)
    kind = fields.Selection([("reservation", "Rezervace"), ("block", "Blokace")], required=True, default="reservation")
    state = fields.Selection(STATES, string="Stav", required=True, default="confirmed", tracking=True, index=True)
    # Task 24: "Klinika" (was "Interně") - the word of the board legend and the list filters.
    source = fields.Selection([("web", "Web"), ("internal", "Klinika")], string="Zdroj", required=True,
                              default="internal")
    # Who booked it at the clinic: create_uid of internal users only. A web request is created by the
    # website's public user - shown as nobody, the source Web says where it came from.
    created_by_id = fields.Many2one("res.users", string="Založil(a)", compute="_compute_created_by_id",
                                    compute_sudo=True)
    room_id = fields.Many2one("elite.vet.room", string="Ordinace", ondelete="restrict", index=True, tracking=True)
    doctor_id = fields.Many2one("elite.vet.doctor", string="Lékařka", ondelete="set null", tracking=True)
    procedure_id = fields.Many2one("elite.vet.procedure", string="Úkon", ondelete="restrict", tracking=True)
    start = fields.Datetime(string="Začátek", required=True, index=True, tracking=True)
    stop = fields.Datetime(string="Konec", required=True, tracking=True)
    duration_minutes = fields.Integer(compute="_compute_duration", string="Minut")
    partner_id = fields.Many2one("res.partner", string="Klient", ondelete="set null", tracking=True)
    pet_id = fields.Many2one("elite.vet.pet", string="Mazlíček", ondelete="set null", domain="[('partner_id', '=', partner_id)]")
    contact_name = fields.Char(string="Jméno a příjmení")
    contact_email = fields.Char(string="E-mail")
    contact_phone = fields.Char(string="Telefon")
    # Request 3. 11. (Lucie): with a pet selected, its card is the source (read-only on the form);
    # without one they hold what the client typed (web, wizard).
    pet_name = fields.Char(string="Jméno mazlíčka", compute="_compute_pet_details", store=True, readonly=False)
    pet_species = fields.Selection(SPECIES, string="Druh zvířete", compute="_compute_pet_details", store=True,
                                   readonly=False)
    # Request 1. 11. (Lucie): a short text of reception, e.g. for a reservation without a client;
    # it leads the name (board, till).
    title = fields.Char(string="Popis", help="Nepovinný krátký popis – ukáže se jako první v názvu rezervace "
                                             "v kalendáři. Hodí se hlavně pro rezervaci bez klienta.")
    problem = fields.Text(string="Důvod návštěvy")
    note = fields.Text(string="Interní poznámka")
    # Internal note (request 25. 10.): not translatable, the reason typed in any UI language is the
    # one everybody sees (it used to be stored only in the language of the user who typed it).
    block_reason = fields.Char(string="Důvod blokace")
    block_scope = fields.Selection(
        BLOCK_SCOPES, string="Druh blokace", default="full",
        help="Úplná: v tom čase nikdo nic nevytvoří (web ani recepce).\n"
             "Jen web: web v tom čase nenabízí termíny, recepce tam rezervaci vložit smí.")
    is_future_day = fields.Boolean(string="Je v dalších dnech", compute="_compute_is_future_day")
    # Request 28. 11.: Nedorazil only once the reservation has started.
    has_started = fields.Boolean(string="Už začala", compute="_compute_is_future_day")
    # The reservation form's yes to a taken time: never stored, create() and write() turn it into
    # the context key ev_allow_overlap.
    allow_overlap = fields.Boolean(string="Přesto uložit", store=False)
    overlap_warning = fields.Char(string="Upozornění na obsazený termín", compute="_compute_overlap_warning")
    overlap_can_override = fields.Boolean(compute="_compute_overlap_warning")
    repeat_weekly_until = fields.Date(string="Opakovat týdně do", help="Jen u blokace: založí kopie na stejný den v týdnu až do tohoto data.")
    # Repetition of a new block as in WinVet (B1, 31. 10.): used once in create() and cleared,
    # the copies are ordinary blocks (models/recurrence.py).
    repeat_rule = fields.Selection(
        [("none", "Neopakovat"), ("daily", "Denně"), ("weekly", "Týdně"),
         ("monthly", "Měsíčně"), ("yearly", "Ročně")],
        string="Opakování", default="none")
    repeat_interval = fields.Integer(string="Opakovat každý", default=1)
    repeat_mon = fields.Boolean(string="po")
    repeat_tue = fields.Boolean(string="út")
    repeat_wed = fields.Boolean(string="st")
    repeat_thu = fields.Boolean(string="čt")
    repeat_fri = fields.Boolean(string="pá")
    repeat_sat = fields.Boolean(string="so")
    repeat_sun = fields.Boolean(string="ne")
    repeat_end = fields.Selection(
        [("never", "Bez konce"), ("count", "Konec po"), ("until", "Konec v")],
        string="Konec opakování", default="never",
        help="Bez konce: blokace se založí na rok dopředu.")
    repeat_count = fields.Integer(string="Počet opakování", default=10)
    repeat_until = fields.Date(string="Opakovat do")
    # The block form shows it instead of room_id: one block per checked room, all rooms checked =
    # one clinic-wide block (room_id empty). Not stored: create() and write() turn it into room_id;
    # an existing block shows the rooms of its group (_block_group: the blocks created together).
    block_room_ids = fields.Many2many(
        "elite.vet.room", string="Ordinace", store=False, readonly=False,
        compute="_compute_block_room_ids",
        help="Blokace platí v každé zaškrtnuté ordinaci. Všechny zaškrtnuté = blokace celé kliniky.")
    cancel_token = fields.Char(default=lambda self: uuid.uuid4().hex, index=True, copy=False)
    # Request of Lucie: the link in the e-mail only asks, reception decides on the board (models/mailing.py).
    cancel_requested_at = fields.Datetime(string="Klient žádá o zrušení", readonly=True, copy=False)
    cancel_reason = fields.Selection([("client", "Klient"), ("clinic", "Klinika"), ("no_show", "Nedorazil")], string="Důvod zrušení")
    # Request 1. 11. (Lucie): the clinic's own words to the client, added to the cancellation e-mail.
    cancel_message = fields.Text(
        string="Zpráva klientovi při zrušení", copy=False,
        help="Napište důvod nebo cokoli dalšího – vloží se do e-mailu o zrušení, který klient dostane.")
    deposit_state = fields.Selection([("none", "Bez zálohy"), ("pending", "Čeká na zálohu"), ("paid", "Zaplaceno"), ("refunded", "Vráceno")], default="none", string="Záloha")
    transaction_id = fields.Many2one("payment.transaction", string="Platba", ondelete="set null")
    # Request 4. 11.: the language of the client's e-mails, chosen per reservation.
    lang = fields.Selection(_lang_get, string="Jazyk rezervace", default="cs_CZ")
    color_hex = fields.Char(compute="_compute_color_hex")
    # Two-doctor procedure: a copy of the reservation in a second room (logic in second_room.py).
    linked_reservation_id = fields.Many2one("elite.vet.reservation", string="Společně s", copy=False, readonly=True,
                                 ondelete="set null",
                                 help="Druhá rezervace téhož zákroku v jiné ordinaci. Přesun a zrušení platí pro obě, dokud je neodpárujete.")
    is_second_room = fields.Boolean(string="Druhá ordinace", copy=False, readonly=True,
                                    help="Kopie pro druhou lékařku. Klientovi se z ní neposílají e-maily.")

    _sql_constraints = [
        ("cancel_token_uniq", "unique(cancel_token)", "Token rezervace musí být jedinečný."),
        ("start_before_stop", "check(start < stop)", "Začátek musí být dřív než konec."),
    ]

    # ---------- compute ----------
    @api.model
    def _clinic_lang(self):
        """The reservation name and the board use the clinic language, not the language
        of whoever created the reservation (a client from the German site, an admin in English)."""
        installed = dict(self.env["res.lang"].get_installed())
        return "cs_CZ" if "cs_CZ" in installed else (self.env.lang or "en_US")

    @api.depends("kind", "title", "contact_name", "partner_id.name", "pet_name", "pet_id.name", "procedure_id.name",
                 "block_reason")
    def _compute_name(self):
        lang = self._clinic_lang()
        for rec in self:
            loc = rec.with_context(lang=lang)
            if rec.kind == "block":
                rec.name = loc.block_reason or loc.env._("Blokace")
                continue
            client = rec.partner_id.name or rec.contact_name
            parts = [rec.title or "", client or ("" if rec.title else loc.env._("Bez jména")),
                     rec.pet_id.name or rec.pet_name or "", loc.procedure_id.name or ""]
            rec.name = " / ".join(p for p in parts if p)

    @api.model
    def _drop_pet_details(self, vals, has_pet):
        """With a pet the name and species come from its card (_compute_pet_details), never from vals."""
        if has_pet:
            vals.pop("pet_name", None)
            vals.pop("pet_species", None)

    @api.depends("pet_id.name", "pet_id.species")
    def _compute_pet_details(self):
        for rec in self:
            if rec.pet_id:
                rec.pet_name = rec.pet_id.name
                rec.pet_species = rec.pet_id.species
            else:
                rec.pet_name = rec.pet_name
                rec.pet_species = rec.pet_species

    @api.depends("kind", "room_id")
    def _compute_block_room_ids(self):
        all_rooms = self.env["elite.vet.room"].search([])
        for rec in self:
            if rec.kind != "block":
                rec.block_room_ids = False
            elif not rec.room_id:
                rec.block_room_ids = all_rooms   # also a new block: all rooms checked
            else:
                origin = rec._origin
                rec.block_room_ids = origin._block_group().room_id if origin else rec.room_id

    def _block_group(self):
        """The block and the blocks created together with it in other rooms: same reason, kind and
        time. A clinic-wide block (no room) has no group."""
        self.ensure_one()
        if self.kind != "block" or not self.room_id:
            return self
        return self | self.search([
            ("kind", "=", "block"), ("state", "not in", INACTIVE_STATES), ("id", "!=", self.id),
            ("room_id", "!=", False), ("room_id", "!=", self.room_id.id),
            ("block_reason", "=", self.block_reason), ("block_scope", "=", self.block_scope),
            ("start", "=", self.start), ("stop", "=", self.stop)])

    def web_save(self, vals, specification, next_id=None):
        # Saved from the form: a block is edited with its group (see write()).
        return super(VetReservation, self.with_context(ev_block_group=True)).web_save(
            vals, specification, next_id=next_id)

    @api.depends("create_uid")
    def _compute_created_by_id(self):
        for rec in self:
            user = rec.create_uid
            rec.created_by_id = user if user and not user.share else False

    def _board_origin(self):
        """{source, created_by, created_by_initials, created_at} of a reservation for the boards.

        The second-room copy of a two-doctor procedure shows its main reservation (a web booking
        stays WEB in both rooms). The creator's name is read under sudo (internal users only)."""
        self.ensure_one()
        main = self.linked_reservation_id if self.is_second_room and self.linked_reservation_id else self
        user = main.sudo().created_by_id
        created_at = ""
        if main.create_date:
            local = pytz.utc.localize(main.create_date).astimezone(TZ)
            created_at = "%d. %d. %d %s" % (local.day, local.month, local.year, local.strftime("%H:%M"))
        return {"source": main.source, "created_by": user.name or "",
                "created_by_initials": name_initials(user.name) if user else "", "created_at": created_at}

    @api.depends("start", "stop")
    def _compute_duration(self):
        for rec in self:
            rec.duration_minutes = int((rec.stop - rec.start).total_seconds() // 60) if rec.start and rec.stop else 0

    @api.depends("kind", "procedure_id.color_hex")
    def _compute_color_hex(self):
        # The card has the procedure color; the doctor is shown by the left stripe (doctor_color on the board).
        for rec in self:
            if rec.kind == "block":
                rec.color_hex = "#64748b"
            else:
                rec.color_hex = rec.procedure_id.color_hex or "#64748b"

    @api.onchange("procedure_id", "start")
    def _onchange_stop(self):
        """Konec follows Začátek. Task 28: a saved reservation moved in the form keeps its own
        length (it may have been made longer or shorter); a new one / another procedure takes the
        procedure's duration. Konec can then be changed by hand."""
        if not (self.start and self.kind == "reservation"):
            return
        origin = self._origin
        if origin.start and origin.stop and origin.procedure_id == self.procedure_id:
            self.stop = self.start + (origin.stop - origin.start)
        elif self.procedure_id:
            self.stop = self.start + timedelta(minutes=self.procedure_id.duration)

    @api.depends("start")
    def _compute_is_future_day(self):
        today = pytz.utc.localize(fields.Datetime.now()).astimezone(TZ).date()
        now = fields.Datetime.now()
        for rec in self:
            rec.is_future_day = bool(rec.start) and pytz.utc.localize(rec.start).astimezone(TZ).date() > today
            rec.has_started = bool(rec.start) and rec.start <= now

    # ---------- overlaps ----------
    @api.model
    def _busy_domain(self, room_ids, start, stop, exclude_ids=None, scope="internal"):
        """Records that actually occupy rooms at the given time (confirmed + blocks).

        The single place defining what counts as busy:
        - scope="web" (public website): both block types, "web only" and full;
        - scope="internal" (reception, overlap check on write): full blocks only.
        """
        if scope not in ("web", "internal"):
            raise ValueError("scope must be 'web' or 'internal'")
        block_domain = ["&", ("kind", "=", "block"), ("state", "not in", INACTIVE_STATES)]
        if scope == "internal":
            block_domain = ["&"] + block_domain + [("block_scope", "=", "full")]
        domain = [
            ("start", "<", stop), ("stop", ">", start),
            # A block is busy until cancelled; a reservation only when confirmed / done.
            "|", *block_domain,
            "&", ("kind", "=", "reservation"), ("state", "in", BUSY_STATES),
            # Without a room only a block is busy (clinic-wide); a reservation without a room blocks nobody.
            "|", "&", ("room_id", "=", False), ("kind", "=", "block"), ("room_id", "in", list(room_ids)),
        ]
        if exclude_ids:
            domain.append(("id", "not in", list(exclude_ids)))
        return domain

    @api.model
    def _busy_external(self, room_ids, start, stop):
        """Entries outside this model that occupy rooms at the given time - the second half of the
        busy rule next to `_busy_domain` (extension point: elite_vet_winvet adds the timed events
        of the WinVet calendar). Returns a recordset of any model whose records have `start`,
        `stop`, `name` and `room_ids`; reservations only (blocks may be placed over them).
        Callers: availability.busy_minutes (web, chat, wizard, POS Objednat), _check_overlap
        (every save, board drop) and the wizard's manual-time collision check."""
        return self.browse()

    @api.constrains("kind", "state", "room_id")
    def _check_room_required(self):
        for rec in self:
            if rec.kind == "reservation" and rec.state in BUSY_STATES and not rec.room_id:
                raise ValidationError(_("Potvrzená rezervace musí mít ordinaci."))

    @api.model
    def _lock_rooms(self, room_ids):
        """Lock rooms against a double write of the same slot.

        Odoo runs on REPEATABLE READ: the snapshot is fixed by the first query of the
        transaction. SELECT ... FOR UPDATE alone is not enough: the second writer waits
        for the lock, but once it is released it looks for overlaps in its old snapshot
        and does not see the winner's reservation. PostgreSQL raises a serialization
        error only if the locked row was *modified*, so after locking we also do a dummy
        update of the room rows. The loser gets SerializationFailure, the request is
        retried with a fresh snapshot and _check_overlap then sees the winner's
        reservation. We always lock in id order so two writers cannot deadlock.
        """
        ids = sorted(set(room_ids)) or self.env["elite.vet.room"].search([]).ids
        if ids:
            cr = self.env.cr
            cr.execute("SELECT id FROM elite_vet_room WHERE id IN %s ORDER BY id FOR UPDATE", (tuple(ids),))
            cr.execute("UPDATE elite_vet_room SET write_date = write_date WHERE id IN %s", (tuple(ids),))

    def _after_web_submit(self):
        """Hook for e-mails after a web submission; implemented by task 11."""
        return True

    def _overlap_rooms(self):
        """Ids of the rooms the record occupies; empty when it cannot collide."""
        self.ensure_one()
        if self.state in INACTIVE_STATES:
            return []
        if not self.room_id and self.kind == "reservation":
            return []   # a pending web request without a room is not placed anywhere yet
        if self.kind == "block" and self.block_scope == "web":
            return []   # a web-only block does not get in anyone's way; it can be created any time
        return [self.room_id.id] if self.room_id else self.env["elite.vet.room"].search([]).ids

    def _overlap_clash(self, rooms):
        """What occupies `rooms` at the time of the record (empty if nothing).

        A full block clashes with other full blocks only (request 16. 11., Lucie): it is placed
        under the reservations already there, which stay, and nothing new is booked over it."""
        self.ensure_one()
        busy = self._busy_domain(rooms, self.start, self.stop, exclude_ids=[self._origin.id or 0])
        if self.kind == "block":
            return self.search(busy + [("kind", "=", "block")], limit=1)
        # A block first: nothing goes over it, so it must not hide behind a reservation.
        clash = self.search(busy + [("kind", "=", "block")], limit=1) or self.search(busy, limit=1)
        if not clash and self.kind == "reservation":
            clash = self._busy_external(rooms, self.start, self.stop)[:1]
        return clash

    def _overlap_overridable(self, clash):
        return self.kind == "reservation" and getattr(clash, "kind", False) != "block"

    # ---------- the doctor elsewhere at the same time (request 23. 11., Lucie) ----------
    @api.model
    def _doctor_busy(self, doctor, start, stop, room=None, exclude_ids=()):
        """The doctor's confirmed reservation in another room overlapping start–stop (empty if none).

        Only a warning: the reservation can still be saved after a yes (Recepce and up, like a taken
        time). The same room is the room overlap rule's job."""
        if not (doctor and start and stop):
            return self.browse()
        domain = [("kind", "=", "reservation"), ("state", "in", BUSY_STATES), ("doctor_id", "=", doctor.id),
                  ("start", "<", stop), ("stop", ">", start), ("id", "not in", [i for i in exclude_ids if i])]
        if room:
            domain.append(("room_id", "!=", room.id))
        return self.search(domain, order="start, id", limit=1)

    def _doctor_clash(self):
        self.ensure_one()
        if self.kind != "reservation" or self.state in INACTIVE_STATES or not self.room_id:
            return self.browse()
        own = self._origin.id
        # the two rooms of a two-doctor procedure are one visit
        linked = self.linked_reservation_id | (self.search([("linked_reservation_id", "=", own)]) if own else self.browse())
        return self._doctor_busy(self.doctor_id, self.start, self.stop, self.room_id, [own] + linked.ids)

    @api.model
    def _doctor_clash_text(self, doctor, clash):
        return _("%(doctor)s má v tu dobu jinou rezervaci v ordinaci %(room)s: %(other)s (%(time)s).",
                 doctor=doctor.name, room=clash.room_id.name or "", other=clash.name,
                 time="%s–%s" % (fields.Datetime.context_timestamp(clash, clash.start).strftime("%H:%M"),
                                 fields.Datetime.context_timestamp(clash, clash.stop).strftime("%H:%M")))

    @api.depends("kind", "state", "block_scope", "room_id", "start", "stop", "doctor_id")
    def _compute_overlap_warning(self):
        """Live warning in the form, only while the time, the room or the doctor is being changed."""
        for rec in self:
            rec.overlap_warning, rec.overlap_can_override = False, False
            origin = rec._origin
            moved = (rec.start, rec.stop, rec.room_id) != (origin.start, origin.stop, origin.room_id)
            rooms = rec._overlap_rooms() if rec.kind == "reservation" and moved and rec.start and rec.stop else []
            clash = rec._overlap_clash(rooms) if rooms else False
            if clash:
                rec.overlap_can_override = rec._overlap_overridable(clash)
                rec.overlap_warning = _("Termín je obsazený: %s.") % clash.name
                continue
            if rec.kind == "reservation" and (moved or rec.doctor_id != origin.doctor_id):
                doctor_clash = rec._doctor_clash()
                if doctor_clash:
                    rec.overlap_can_override = True
                    rec.overlap_warning = rec._doctor_clash_text(rec.doctor_id, doctor_clash)

    def _check_overlap(self):
        reception = self.env.user.has_group(RECEPTION_GROUP)
        allowed = self.env.context.get("ev_allow_overlap") and reception
        # The yes to a taken time also covers the doctor; the wizard's summary shows only the doctor.
        doctor_allowed = (allowed or self.env.context.get("ev_allow_doctor_clash")) and reception
        for rec in self:
            rooms = rec._overlap_rooms()
            if not rooms:
                continue
            self._lock_rooms(rooms)
            clash = rec._overlap_clash(rooms)
            if clash:
                overridable = rec._overlap_overridable(clash)
                if not (overridable and allowed):
                    error = OverlapRuleError if overridable else ValidationError
                    raise error(_(
                        "Termín %s–%s v ordinaci %s je obsazený: %s."
                    ) % (fields.Datetime.context_timestamp(rec, rec.start).strftime("%d.%m. %H:%M"),
                         fields.Datetime.context_timestamp(rec, rec.stop).strftime("%H:%M"),
                         rec.room_id.name or _("všechny"), clash.name))
                rec._message_log(body=_("Uloženo přes obsazený termín: %s") % clash.name)
            doctor_clash = rec._doctor_clash()
            if not doctor_clash:
                continue
            text = rec._doctor_clash_text(rec.doctor_id, doctor_clash)
            if not doctor_allowed:
                raise OverlapRuleError(text)
            rec._message_log(body=_("Uloženo i přes upozornění: %s") % text)

    # ---------- block rights ----------
    @api.model
    def _can_edit_blocks(self):
        return self.env.su or self.env.user.has_group(RECEPTION_GROUP)

    def _check_block_rights(self, vals=None):
        """Request 4. 11. (Lucie): Recepce and the roles that imply it (Sestra, Lékařka, room accounts,
        Správce rezervací) change blocks; anyone else gets this clear message."""
        if self._can_edit_blocks():
            return
        if (vals and vals.get("kind") == "block") or any(rec.kind == "block" for rec in self):
            raise AccessError(_("Blokace může měnit jen recepce nebo správce rezervací."))

    # ---------- create / write ----------
    @api.model_create_multi
    def create(self, vals_list):
        if any([vals.pop("allow_overlap", False) for vals in vals_list]):
            self = self.with_context(ev_allow_overlap=True)
        # Before super(): its record rule check would answer first, with the generic message.
        # The group flag of the form (web_save) is for editing; the writes of a new block's
        # splitting and repetition below concern only the new blocks.
        if self.env.context.get("ev_block_group"):
            self = self.with_context(ev_block_group=False)
        # "Nová blokace" passes the kind as a context default (default_kind).
        default_kind = self.env.context.get("default_kind")
        for vals in vals_list:
            self._check_block_rights({"kind": vals.get("kind", default_kind)})
        other_rooms = self._expand_block_rooms(vals_list, default_kind)
        other = self.env["elite.vet.procedure"]._other()
        for vals in vals_list:
            self._drop_pet_details(vals, bool(vals.get("pet_id")))
            # Request 3. 11. (Lucie): the procedure is optional, an empty one is Jiné.
            if vals.get("kind", default_kind or "reservation") == "reservation" and not vals.get("procedure_id"):
                vals["procedure_id"] = other.id or False
            if vals.get("start") and not vals.get("stop"):
                proc = self.env["elite.vet.procedure"].browse(vals.get("procedure_id"))
                minutes = proc.duration if proc else 30
                vals["stop"] = fields.Datetime.to_datetime(vals["start"]) + timedelta(minutes=minutes)
        records = super().create(vals_list)
        records._check_block_rights()   # any other default of the kind
        # Copies of a repeated block are created from the original input (all rooms),
        # hence before splitting; each copy is then split according to its own week.
        records._repeat_blocks()
        records._split_all_rooms_block()
        records._check_overlap()
        if other_rooms:
            # the other checked rooms: created on their own, create() returns one record per vals
            self.create(other_rooms)
        return records

    @api.model
    def _expand_block_rooms(self, vals_list, default_kind=None):
        """block_room_ids of a new block (in place): all rooms -> one block without a room, otherwise
        the vals get the first room and the vals of the other rooms' blocks are returned."""
        all_rooms = None
        out = []
        for vals in vals_list:
            if "block_room_ids" not in vals:
                continue
            room_ids = self._command_ids(vals.pop("block_room_ids"))
            if vals.get("kind", default_kind) != "block":
                continue
            if not room_ids:
                raise ValidationError(self.env._("Zaškrtněte aspoň jednu ordinaci."))
            if all_rooms is None:
                all_rooms = self.env["elite.vet.room"].search([])
            if set(all_rooms.ids) <= set(room_ids):
                vals["room_id"] = False
                continue
            rooms = all_rooms.filtered(lambda r: r.id in room_ids)
            vals["room_id"] = rooms[0].id
            # the form sends its default cancel_token; the other rooms' blocks get their own
            copy = {k: v for k, v in vals.items() if k != "cancel_token"}
            out.extend(dict(copy, kind="block", room_id=room.id) for room in rooms[1:])
        return out

    @staticmethod
    def _command_ids(commands, current=()):
        """Record ids out of x2many commands (as the web client sends them, relative to `current`)
        or a plain id list."""
        ids = list(current)
        for cmd in commands or []:
            if isinstance(cmd, int):
                ids.append(cmd)
            elif cmd[0] == 6:
                ids = list(cmd[2])
            elif cmd[0] == 4:
                ids.append(cmd[1])
            elif cmd[0] in (2, 3):
                ids = [i for i in ids if i != cmd[1]]
            elif cmd[0] == 5:
                ids = []
        return list(dict.fromkeys(ids))

    def _split_all_rooms_block(self):
        """A full "all rooms" block over time that is already blocked.

        When some room already has its own (or another clinic-wide) full block at
        that time, the whole input is not rejected: the block is split per room and
        fills only the still-free periods. Reservations do not matter: the block goes under them
        (request 16. 11.).
        """
        for rec in self.filtered(lambda r: r.kind == "block" and r.block_scope == "full"
                                 and not r.room_id and r.state not in INACTIVE_STATES):
            rooms = self.env["elite.vet.room"].search([])
            self._lock_rooms(rooms.ids)
            existing = self.search(self._busy_domain(rooms.ids, rec.start, rec.stop, exclude_ids=[rec.id])
                                   + [("kind", "=", "block")])
            if not existing:
                continue   # no other full block there, keep a single clinic-wide block
            pieces = []
            for room in rooms:
                taken = sorted((max(b.start, rec.start), min(b.stop, rec.stop))
                               for b in existing if not b.room_id or b.room_id == room)
                cursor = rec.start
                for b_start, b_stop in taken:
                    if b_start > cursor:
                        pieces.append((room, cursor, b_start))
                    cursor = max(cursor, b_stop)
                if cursor < rec.stop:
                    pieces.append((room, cursor, rec.stop))
            if not pieces:
                raise ValidationError(self.env._("Ve všech ordinacích už je v tomto čase úplná blokace."))
            (room, start, stop), rest = pieces[0], pieces[1:]
            rec.write({"room_id": room.id, "start": start, "stop": stop})
            if rest:
                self.create([{
                    "kind": "block", "state": rec.state, "block_reason": rec.block_reason,
                    "block_scope": "full", "note": rec.note,
                    "room_id": r.id, "start": s, "stop": e} for r, s, e in rest])

    def write(self, vals):
        vals = dict(vals)
        if vals.pop("allow_overlap", False):
            self = self.with_context(ev_allow_overlap=True)
        self._check_block_rights(vals)
        self._drop_pet_details(vals, bool(vals["pet_id"]) if "pet_id" in vals else bool(self) and all(self.mapped("pet_id")))
        room_cmds = vals.pop("block_room_ids", None)
        # From the block form (web_save, the form's Zrušit blokaci): the change applies to the
        # whole group; the board (dragging one block) changes only that block.
        siblings = {}
        if self.env.context.get("ev_block_group") or room_cmds is not None:
            siblings = {rec: rec._block_group() - rec for rec in self if rec.kind == "block"}
        # Overlapping reservations stay allowed: a state change checks only what starts to occupy the room.
        arriving = self.filtered(lambda r: r.kind == "block" or r.state not in BUSY_STATES)
        res = super().write(vals)
        if {"procedure_id", "kind"} & set(vals):
            # a procedure cleared in the form is Jiné too
            missing = self.filtered(lambda r: r.kind == "reservation" and not r.procedure_id)
            other = self.env["elite.vet.procedure"]._other()
            if missing and other:
                missing.write({"procedure_id": other.id})
        if {"start", "stop", "room_id", "kind", "block_scope", "doctor_id"} & set(vals):
            self._check_overlap()
        elif "state" in vals:
            arriving._check_overlap()
        shared = {k: v for k, v in vals.items() if k != "room_id"}
        for rec, others in siblings.items():
            others = others.with_context(ev_block_group=False)
            if shared and others:
                others.write(shared)
            if room_cmds is not None:
                # the web client sends add / remove relative to the rooms the form showed
                current = (rec | others).room_id.ids if rec.room_id else self.env["elite.vet.room"].search([]).ids
                rec.with_context(ev_block_group=False)._set_block_rooms(
                    self._command_ids(room_cmds, current), others)
        return res

    def _set_block_rooms(self, room_ids, siblings):
        """Checked rooms of an edited block: the block keeps its room (or takes the first checked one),
        the group's blocks in unchecked rooms are deleted, checked rooms without one get a copy.
        All rooms checked = this block clinic-wide, the rest of the group deleted."""
        self.ensure_one()
        if not room_ids:
            raise ValidationError(self.env._("Zaškrtněte aspoň jednu ordinaci."))
        all_rooms = self.env["elite.vet.room"].search([])
        if set(all_rooms.ids) <= set(room_ids):
            siblings.unlink()
            if self.room_id:
                self.write({"room_id": False})
            return
        wanted = all_rooms.filtered(lambda r: r.id in room_ids)
        by_room = {}
        for b in siblings:
            by_room.setdefault(b.room_id, b)
        if self.room_id in wanted:
            my_room = self.room_id
        else:
            my_room = wanted.filtered(lambda r: r not in by_room)[:1] or wanted[:1]
        stale = siblings.filtered(lambda b: b.room_id not in wanted or b.room_id == my_room
                                  or by_room[b.room_id] != b)
        stale.unlink()
        if self.room_id != my_room:
            self.write({"room_id": my_room.id})
        missing = wanted - my_room - (siblings - stale).room_id
        if missing:
            self.create([{
                "kind": "block", "state": self.state, "block_reason": self.block_reason,
                "block_scope": self.block_scope, "note": self.note,
                "room_id": room.id, "start": self.start, "stop": self.stop} for room in missing])

    def unlink(self):
        self._check_block_rights()
        return super().unlink()

    def _repeat_blocks(self):
        """Repeated block = materialized copies, no rrule (the rule: models/recurrence.py).

        The block itself stays as entered; the copies are the rule's other dates. "Konec po N"
        counts the block itself. The old "Opakovat týdně do" = weekly on the same day until."""
        for rec in self.filtered(lambda r: r.kind == "block" and (r.repeat_rule != "none" or r.repeat_weekly_until)):
            rule, interval, end, until = rec.repeat_rule, rec.repeat_interval, rec.repeat_end, rec.repeat_until
            weekdays = [wd for wd, name in enumerate(WEEKDAY_FIELDS) if rec[name]]
            if rule == "none":
                rule, interval, weekdays, end, until = "weekly", 1, [], "until", rec.repeat_weekly_until
            count = rec.repeat_count
            rec.write(dict({name: False for name in WEEKDAY_FIELDS},
                           repeat_rule="none", repeat_weekly_until=False, repeat_until=False))
            # Shift by days in local time so 12:00 stays 12:00 across daylight-saving changes.
            tz_start = pytz.utc.localize(rec.start).astimezone(TZ).replace(tzinfo=None)
            tz_stop = pytz.utc.localize(rec.stop).astimezone(TZ).replace(tzinfo=None)
            if interval < 1:
                raise ValidationError(_("Opakovat každý: zadejte aspoň 1."))
            if end == "count" and count < 1:
                raise ValidationError(_("Konec po: zadejte aspoň 1 opakování."))
            if end == "until" and (not until or until < tz_start.date()):
                raise ValidationError(_("Konec opakování musí být v den blokace nebo později."))
            dates = occurrence_dates(tz_start.date(), rule, interval, weekdays, end, count=count, until=until)
            if end == "count":
                dates = [d for d in dates if d != tz_start.date()][:count - 1]
            vals_list = []
            for day in dates:
                if day == tz_start.date():
                    continue
                shift = timedelta(days=(day - tz_start.date()).days)
                vals_list.append({
                    "kind": "block", "block_reason": rec.block_reason, "block_scope": rec.block_scope,
                    "room_id": rec.room_id.id, "note": rec.note,
                    "start": TZ.localize(tz_start + shift).astimezone(pytz.utc).replace(tzinfo=None),
                    "stop": TZ.localize(tz_stop + shift).astimezone(pytz.utc).replace(tzinfo=None)})
            if vals_list:
                self.create(vals_list)

    # ---------- actions ----------
    def action_confirm(self):
        for rec in self:
            if rec.kind != "reservation":
                continue
            if not rec.room_id:
                raise UserError(_("Vyberte ordinaci, do které rezervaci zapsat."))
            if rec.state not in ("web_new", "confirmed"):
                raise UserError(_("Potvrdit jde jen čekající rezervaci."))
            if not rec.partner_id:
                rec.action_match_client()
            rec.write({"state": "confirmed"})

    def action_confirm_ask(self):
        """"Potvrdit" on the form. Request 11. 11. (Lucie): a web request whose time got taken
        meanwhile asks first instead of failing; the yes confirms over it like the board does."""
        self.ensure_one()
        rooms = self._overlap_rooms() if self.kind == "reservation" and self.state == "web_new" else []
        clash = self._overlap_clash(rooms) if rooms else False
        warning = clash and self._overlap_overridable(clash) and _("Termín je obsazený: %s.") % clash.name
        if rooms and not clash:
            doctor_clash = self._doctor_clash()
            warning = doctor_clash and self._doctor_clash_text(self.doctor_id, doctor_clash)
        if warning:
            return {
                "type": "ir.actions.act_window", "res_model": "elite.vet.reservation.confirm.wizard",
                "name": _("Potvrdit do obsazeného termínu"), "view_mode": "form", "views": [[False, "form"]],
                "target": "new", "context": {"default_reservation_id": self.id,
                                             "default_overlap_warning": warning},
            }
        return self.action_confirm()

    def action_cancel(self, reason="clinic", message=None):
        """`message`: the clinic's text for the client (cancellation e-mail); None leaves the field as it is."""
        vals = {"state": "cancelled", "cancel_reason": reason}
        if message is not None:
            vals["cancel_message"] = (message or "").strip() or False
        self.write(vals)

    def action_open_cancel_wizard(self):
        """"Zrušit" with an e-mail to the client: a dialog asks first and takes the clinic's message."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "res_model": "elite.vet.reservation.cancel.wizard",
            "name": _("Zrušit rezervaci"), "view_mode": "form", "views": [[False, "form"]],
            "target": "new", "context": {"default_reservation_id": self.id},
        }

    def action_done(self):
        self.write({"state": "done"})

    def action_no_show(self):
        # request 28. 11.: not before the reservation starts (it stays on the board, struck through)
        now = fields.Datetime.now()
        if any(rec.start and rec.start > now for rec in self):
            raise UserError(_("Rezervace ještě nezačala – jako nedorazil ji jde označit až od jejího začátku."))
        self.write({"state": "no_show", "cancel_reason": "no_show"})

    def action_reschedule(self, start, room_id=None, doctor_id=None, stop=None):
        """New start (+ room / doctor). `stop` (task 28): the new end; without it the duration is kept."""
        self.ensure_one()
        start = fields.Datetime.to_datetime(start)
        stop = fields.Datetime.to_datetime(stop) if stop else start + (self.stop - self.start)
        if stop <= start:
            raise UserError(_("Konec musí být po začátku."))
        vals = {"start": start, "stop": stop}
        if room_id:
            vals["room_id"] = room_id
        if doctor_id is not None:
            vals["doctor_id"] = doctor_id or False
        self.write(vals)

    def action_match_client(self):
        """Find / create the client and the pet from the data submitted on the website."""
        Partner = self.env["res.partner"]
        Pet = self.env["elite.vet.pet"]
        for rec in self:
            if not rec.partner_id:
                rec.partner_id = Partner.find_or_create_client(rec.contact_name, rec.contact_email, rec.contact_phone,
                                                               lang=rec.lang)
            if not rec.pet_id and rec.pet_name:
                rec.pet_id = Pet.find_or_create(rec.partner_id, rec.pet_name, rec.pet_species)

    # ---------- board ----------
    @api.model
    def _staff_shift_room(self, shift):
        """Room of a nurse's shift for the board header: the shift's own room (planning adds
        the room of its plan section)."""
        return shift.room_id

    @api.model
    def _board_room_staff(self, day):
        """Request 10. 12.: {room id: [{name, initials, color, time_label}]} - shifts of the roster
        of people who do not take reservations (nurses) in a room that day. Only shown, they change
        nothing in booking."""
        shifts = self.env["elite.vet.shift"].sudo().search([("date", "=", day), ("doctor_id", "!=", False)])
        fmt = self.env["elite.vet.shift.type"]._format_hour
        out = {}
        for shift in shifts.sorted(lambda s: (s.hour_from, s.doctor_id.name or "")):
            if shift.type_id.is_note or shift.doctor_id.accepts_bookings:
                continue
            room = self._staff_shift_room(shift)
            if room:
                out.setdefault(room.id, []).append({
                    "id": shift.id, "name": shift.doctor_id.name, "initials": name_initials(shift.doctor_id.name),
                    "color": doctor_color(shift.doctor_id),
                    "time_label": "%s–%s" % (fmt(shift.hour_from), fmt(shift.hour_to))})
        return out

    @api.model
    def board_data(self, day_str):
        day = fields.Date.from_string(day_str)
        A = self.env["elite.vet.availability"]
        s = self.env["elite.vet.setting"].nastaveni()
        lang = self._clinic_lang()
        rooms = self.env["elite.vet.room"].search([])
        start, stop = A.local_to_utc(day, 0), A.local_to_utc(day, 1440)
        assignments = self.env["elite.vet.doctor.assignment"].search([("date", "=", day)])
        # sudo: the till's board reads the day without the Reception group
        room_notes = self.env["elite.vet.room.note"].sudo().search([("date", "=", day)])
        rooms_out, axis_from, axis_to = [], 8 * 60, 20 * 60
        room_staff = self._board_room_staff(day)
        for room in rooms:
            open_iv = A.open_minutes(room, day)
            for f, t in open_iv:
                axis_from, axis_to = min(axis_from, f), max(axis_to, t)
            # Doctor shifts = vertical bands on the left of the column; two concurrent doctors side by side.
            shifts, lanes, overlaps = shift_bands([
                {"id": a.id, "doctor_id": a.doctor_id.id, "name": a.doctor_id.name,
                 "initials": name_initials(a.doctor_id.name), "color": doctor_color(a.doctor_id),
                 "from": int(round(a.hour_from * 60)), "to": int(round(a.hour_to * 60)),
                 "from_roster": bool(a.shift_id), "shift_id": a.shift_id.id or False,
                 "note": a.note or ""}
                for a in assignments if a.room_id == room])
            for d in shifts:
                d["time_label"] = "%s–%s" % (minutes_label(d["from"]), minutes_label(d["to"]))
            rooms_out.append({
                "id": room.id, "name": room.name, "color_hex": room.color_hex, "online": room.online,
                "open": [[f, t] for f, t in open_iv],
                "doctors": shifts, "lanes": lanes, "overlaps": overlaps,
                # request 10. 12. (Lucie): nurses on duty next to the doctor, for information
                "staff": room_staff.get(room.id, []),
                "notes": [{"id": n.id, "text": n.text} for n in room_notes if n.room_id == room],
            })
        events = []
        for r in self.search([("start", "<", stop), ("stop", ">", start),
                              "|", "&", ("kind", "=", "block"), ("state", "not in", INACTIVE_STATES),
                              ("state", "in", BUSY_STATES + ("no_show",))]):
            # Request 28. 11.: Nedorazil stays on the board, struck through; it does not occupy the
            # time (BUSY_STATES), so the slot can be booked again.
            ev_start, ev_end = A.utc_to_local_minutes(r.start, day), A.utc_to_local_minutes(r.stop, day)
            events.append({
                "id": r.id, "name": r.name, "kind": r.kind, "state": r.state,
                "title": (r.title or "") if r.kind == "reservation" else "",
                "cancel_requested": r.state == "confirmed" and bool(r.cancel_requested_at),
                "block_scope": r.block_scope if r.kind == "block" else False,
                "room_id": r.room_id.id or False,
                "start": ev_start, "end": ev_end,
                "time_label": "%s–%s" % (minutes_label(ev_start), minutes_label(ev_end)),
                "pet": r.pet_id.name or r.pet_name or "",
                "owner": r.partner_id.name or r.contact_name or "",
                "color_hex": r.color_hex, "symbol": r.procedure_id.symbol or "",
                "phone": r.contact_phone or r.partner_id.phone or "", "email": r.contact_email or r.partner_id.email or "",
                "problem": r.problem or "", "procedure": r.procedure_id.with_context(lang=lang).name or "",
                "note": r.note or "",
                "doctor": r.doctor_id.name or "", "doctor_initials": name_initials(r.doctor_id.name),
                "doctor_color": doctor_color(r.doctor_id) if r.doctor_id else False,
                "linked": r._linked_label(),
                # Task 24: WEB / Klinika (initials of who booked it) on the card; for blocks only "source".
                **(r._board_origin() if r.kind == "reservation" else {"source": r.source}),
                # Request 25. 10.: the drop asks first; it says whether the client gets an e-mail
                # about the new time (mailing.write: a confirmed reservation with a contact e-mail).
                "mail_on_move": r._mail_on_move(),
            })
        waiting = []
        # Only reception and up may confirm over a taken time (_check_overlap).
        can_overlap = self.env.user.has_group(RECEPTION_GROUP)
        for w in self.search([("state", "=", "web_new"), ("stop", ">=", fields.Datetime.now())], order="start"):
            suggestions = w.board_suggestions(w.id)
            # Clinic local time (module TZ), not the logged-in user's tz - that may not be set.
            local = pytz.utc.localize(w.start).astimezone(TZ)
            waiting.append({
                "id": w.id, "name": w.name, "date": local.strftime("%Y-%m-%d"), "time": local.strftime("%H:%M"),
                "minute": local.hour * 60 + local.minute,
                "date_label": "%s %d. %d. %s" % (format_date(local, "EEE", locale=get_lang(self.env).code), local.day, local.month,
                                                 local.strftime("%H:%M")),
                "procedure": w.procedure_id.with_context(lang=lang).name or "", "duration": w.duration_minutes,
                "phone": w.contact_phone or "", "email": w.contact_email or "", "problem": w.problem or "",
                "doctor": w.doctor_id.name or "",
                # for the question before confirming (board.js confirmQuestion)
                "pet": w.pet_id.name or w.pet_name or "", "owner": w.partner_id.name or w.contact_name or "",
                "past": w.start <= fields.Datetime.now(),
                # Suggestions computed here: one request per board refresh, not one per card.
                "suggestions": suggestions,
                # Nothing free: rooms where it can go over another reservation (orange button).
                "busy_suggestions": w.board_busy_suggestions(w.id) if can_overlap and not suggestions else [],
            })
        cancel_requests = []
        for c in self.search([("state", "=", "confirmed"), ("cancel_requested_at", "!=", False),
                              ("stop", ">=", fields.Datetime.now())], order="start"):
            local = pytz.utc.localize(c.start).astimezone(TZ)
            cancel_requests.append({
                "id": c.id, "name": c.name, "date": local.strftime("%Y-%m-%d"),
                "date_label": "%s %d. %d. %s" % (format_date(local, "EEE", locale=get_lang(self.env).code), local.day, local.month,
                                                 local.strftime("%H:%M")),
                "phone": c.contact_phone or "", "email": c.contact_email or ""})
        # Grid lines start at the axis, slots at multiples of the step: keep the two aligned.
        axis_from -= axis_from % s.booking_slot_step
        return {"date": day_str, "step": s.booking_slot_step,
                # Rozpis služeb managers edit shifts from the board (click on a doctor, + Služba)
                "can_edit_shifts": self.env.user.has_group("elite_vet_calendar.group_calendar_manager"),
                # Request 3. 12.: Recepce writes the note to a doctor's service (click on the doctor)
                "can_edit_shift_notes": self.env.user.has_group(RECEPTION_GROUP),
                # Nová blokace, dragging and editing blocks: Správce rezervací only
                "can_edit_blocks": self._can_edit_blocks(),
                "axis": {"from": axis_from, "to": axis_to},
                "rooms": rooms_out, "events": events, "waiting": waiting, "cancel_requests": cancel_requests,
                # Weekend / public holiday when the website does not book (label only; reception still books).
                "day_note": A.web_day_note(day) or "",
                # Request 27. 11.: reception's notes to the whole day (room notes without a room).
                "day_notes": [{"id": n.id, "text": n.text} for n in room_notes if not n.room_id],
                # Public holiday of the day (always, also when the website books): badge in the day header.
                "holiday": self._board_holiday(day, s),
                # {"YYYY-MM-DD": name} of the holidays of the shown week (Mon-Sun): the weekday chips.
                "week_holidays": self._week_holidays(day)}

    @api.model
    def _board_holiday(self, day, settings=None):
        """{name, label, web_closed} of a public holiday on `day`, otherwise False.

        Reception is only warned, never blocked (the clinic works nights and weekends);
        `web_closed` = the website does not book on holidays (setting booking_block_holidays)."""
        name = holiday_name(day)
        if not name:
            return False
        settings = settings or self.env["elite.vet.setting"].nastaveni()
        web_closed = bool(settings.booking_block_holidays)
        label = "Státní svátek: %s" % name
        return {"name": name, "web_closed": web_closed,
                "label": label + (" · web neobjednává" if web_closed else "")}

    @api.model
    def _week_holidays(self, day):
        monday = day - timedelta(days=day.weekday())
        out = {}
        for offset in range(7):
            current = monday + timedelta(days=offset)
            name = holiday_name(current)
            if name:
                out[current.isoformat()] = name
        return out

    @api.model
    def board_suggestions(self, res_id):
        """Where a pending request can be confirmed at exactly the requested time.

        Rooms where the time is free and a doctor who does the procedure is on duty
        (or the one the client chose). Doctor = the chosen one, otherwise the first on duty.
        A procedure that does not need a doctor (same rule as in slots) is also
        offered in a room with no shift - without a doctor.
        """
        rec = self.browse(res_id).exists()
        if not rec or rec.kind != "reservation" or not rec.procedure_id or rec.state != "web_new":
            return []
        A = self.env["elite.vet.availability"]
        proc = rec.procedure_id
        local = pytz.utc.localize(rec.start).astimezone(TZ)
        day, minute = local.date(), local.hour * 60 + local.minute
        doctor = rec.doctor_id or None
        # Reception may confirm a request closer than the website's "minimum hours ahead":
        # min_hours=0 keeps everything that has not started yet.
        # scope="internal": web-only blocks, weekends and holidays do not restrict reception.
        slot = next((x for x in A.slots(proc, day, doctor=doctor, min_hours=0, max_days=RECEPTION_HORIZON_DAYS,
                                        scope="internal")
                     if x["minute"] == minute), None)
        if not slot:
            return []
        Room, Doctor = self.env["elite.vet.room"], self.env["elite.vet.doctor"]
        out = []
        for room_id, doc_id in A.room_doctors(proc, day, slot, doctor):
            doc = Doctor.browse(doc_id)
            out.append({"room_id": room_id, "room": Room.browse(room_id).name,
                        "doctor_id": doc.id or False, "doctor": doc.name or ""})
        return out

    @api.model
    def board_busy_suggestions(self, res_id):
        """Request 12. 11. (Lucie): rooms where the requested time is taken by another reservation,
        but where the request could otherwise go (the room is open, a doctor who does the procedure
        is on duty when one is needed). The board offers them as an orange "confirm over a taken
        time" button, so reception does not have to open the request and move it first.
        Never a room under a full block - nothing goes over a block."""
        rec = self.browse(res_id).exists()
        if not rec or rec.kind != "reservation" or not rec.procedure_id or rec.state != "web_new" \
                or rec.start <= fields.Datetime.now():
            return []
        A = self.env["elite.vet.availability"]
        proc, doctor = rec.procedure_id, rec.doctor_id or None
        local = pytz.utc.localize(rec.start).astimezone(TZ)
        day, minute = local.date(), local.hour * 60 + local.minute
        duration = rec.duration_minutes or proc.duration
        need = A.need_doctor(proc, doctor)
        serving = A.assignment_minutes(day, proc, doctor)
        out = []
        for room in proc.rooms_for_booking():
            if not any(f <= minute and minute + duration <= t for f, t in A.open_minutes(room, day)):
                continue
            doc_ids = A.serving_doctors(proc, day, room.id, minute, doctor, serving=serving, duration=duration)
            if need and not doc_ids:
                continue
            busy = self.search(self._busy_domain([room.id], rec.start, rec.stop, exclude_ids=[rec.id]))
            if any(b.kind == "block" for b in busy):
                continue
            clash = busy[:1] or self._busy_external([room.id], rec.start, rec.stop)[:1]
            if not clash:
                continue   # free: a green suggestion (board_suggestions) when everything else fits
            doc = self.env["elite.vet.doctor"].browse(doc_ids[:1])
            out.append({"room_id": room.id, "room": room.name, "doctor_id": doc.id or False,
                        "doctor": doc.name or "", "clash": clash.name})
        return out

    @api.model
    def board_slot_utc(self, day_str, minute):
        A = self.env["elite.vet.availability"]
        return fields.Datetime.to_string(A.local_to_utc(fields.Date.from_string(day_str), int(minute)))

    def _board_doctor_check(self, day_str, minute, room_id, doctor=None, strict=True, duration=None):
        """May the reservation go on the board into room `room_id` at `minute`?

        Same rule as suggestions and the wizard: a doctor who does the procedure
        (with `strict`, exactly `doctor`) must be on duty in the room for the whole
        procedure if the procedure needs a doctor; the room must be one of the
        procedure's reception rooms. Collisions are checked on write (_check_overlap).
        Returns the doctor id to set (the only one on duty), False = clear, None = keep.
        `duration` (minutes, task 28: a new end chosen in the move dialog) replaces the procedure's
        duration for the "on duty for the whole time" rule.
        """
        self.ensure_one()
        proc = self.procedure_id
        if self.kind != "reservation" or not proc or not room_id:
            return None
        A = self.env["elite.vet.availability"]
        day, minute = fields.Date.from_string(day_str), int(minute)
        room = self.env["elite.vet.room"].browse(room_id)
        proc_name = proc.with_context(lang=self._clinic_lang()).name
        if room not in proc.rooms_for_reception():
            raise DoctorRuleError(_("Úkon %s se v %s nedělá.") % (proc_name, room.name))
        wanted = doctor if strict else None
        doc_ids = A.serving_doctors(proc, day, room.id, minute, wanted or None, duration=duration)
        if not doc_ids and A.need_doctor(proc, wanted or None):
            if wanted:
                raise DoctorRuleError(_("V %s v %s neslouží %s.") % (minutes_label(minute), room.name, wanted.name))
            raise DoctorRuleError(_("V %s v %s neslouží lékařka, která dělá %s.")
                            % (minutes_label(minute), room.name, proc_name))
        if doctor and doctor.id in doc_ids:
            return None
        if len(doc_ids) == 1:
            return doc_ids[0]
        # The original doctor is not on duty at the new time/room: do not leave a wrong name.
        return False if doctor else None

    def _board_doctor_check_or_force(self, day_str, minute, room_id, force=False, **kwargs):
        """_board_doctor_check; with `force` (the user chose "Přesto přesunout") a refused rule only
        leaves the doctor as she is and the reservation's history says what was overridden."""
        try:
            return self._board_doctor_check(day_str, minute, room_id, **kwargs)
        except DoctorRuleError as error:
            if not force:
                raise
            self.message_post(body=_("Přesunuto i přes upozornění: %s") % error.args[0])
            return None

    @api.model
    def _board_interval(self, day_str, minute, end_minute):
        """(start, stop or None, duration or None) in UTC for the board methods; `end_minute`
        (minutes from midnight of the same day, task 28) must be after `minute`."""
        minute = int(minute)
        if end_minute in (None, False, ""):
            return self.board_slot_utc(day_str, minute), None, None
        try:
            end_minute = int(end_minute)
        except (TypeError, ValueError):
            raise UserError(_("Neplatný čas konce: %s") % end_minute) from None
        if not minute < end_minute <= 1440:
            raise UserError(_("Konec musí být po začátku."))
        return (self.board_slot_utc(day_str, minute), self.board_slot_utc(day_str, end_minute),
                end_minute - minute)

    @api.model
    def board_move(self, res_id, day_str, minute, room_id, notify=True, end_minute=None, force=False,
                   force_overlap=False):
        """Move on the board. A reservation only where a doctor who does the procedure is on duty
        (if the current doctor has no shift at the new place, she is replaced); a block anywhere.
        notify=False (task 25, the dialog's e-mail checkbox unticked): no e-mail about the new time,
        a chatter note instead. end_minute (task 28): the new end on that day; without it the
        duration is kept. The collision and on-duty rules apply to the whole new interval.
        force=True: the on-duty / room rule (DoctorRuleError) is overridden.
        force_overlap=True: so is a collision with a reservation (OverlapRuleError), not with a block."""
        rec = self.browse(res_id).with_context(ev_allow_overlap=bool(force_overlap))
        if rec.state in INACTIVE_STATES:
            raise UserError(_("Zrušenou rezervaci ani rezervaci, kam klient nedorazil, nejde přesunout."))
        if not notify:
            rec = rec.with_context(ev_no_reschedule_mail=True)
        start, stop, duration = self._board_interval(day_str, minute, end_minute)
        doctor_id = rec._board_doctor_check_or_force(day_str, minute, room_id or rec.room_id.id, force=force,
                                                     doctor=rec.doctor_id, strict=False, duration=duration)
        rec.action_reschedule(start, room_id=room_id or None, doctor_id=doctor_id, stop=stop)
        return True

    def _mail_on_move(self):
        """E-mail address the client is told about a new time at (moving changes the time),
        or False. The second-room copy tells the client through its main reservation."""
        self.ensure_one()
        main = self.linked_reservation_id if self.is_second_room and self.linked_reservation_id else self
        if self.kind != "reservation" or self.state != "confirmed" or main.state != "confirmed":
            return False
        return main.contact_email or False

    @api.model
    def board_confirm(self, res_id, day_str, minute, room_id, doctor_id=None, notify=True, end_minute=None,
                      force=False, force_overlap=False):
        """doctor_id=None keeps the doctor; a number sets it (suggestion from the Waiting panel).
        Checks that a doctor who does the procedure (or the one the client chose) is on
        duty at that time and room; if only one is on duty, she is set.
        notify=False (task 25): no confirmation e-mail, a chatter note instead.
        end_minute (task 28): the end chosen in the dialog (otherwise the duration is kept).
        force, force_overlap: as in board_move."""
        rec = self.browse(res_id).with_context(ev_allow_overlap=bool(force_overlap))
        if not notify:
            rec = rec.with_context(ev_no_mail=True, ev_no_confirm_mail_note=True)
        doctor = self.env["elite.vet.doctor"].browse(doctor_id) if doctor_id else rec.doctor_id
        start, stop, duration = self._board_interval(day_str, minute, end_minute)
        found = rec._board_doctor_check_or_force(day_str, minute, room_id, force=force,
                                                 doctor=doctor, duration=duration)
        if doctor_id:
            found = doctor_id
        rec.action_reschedule(start, room_id=room_id, doctor_id=found, stop=stop)
        rec.action_confirm()
        return True
