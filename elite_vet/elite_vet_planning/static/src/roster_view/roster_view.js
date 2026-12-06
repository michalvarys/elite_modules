/** @odoo-module **/
/**
 * Rozpis služeb (client action elite_vet_planning.roster_view, request 3. 12.): the month's
 * shifts and absences of the whole team, read-only, for everybody. The logged-in team member
 * writes notes into her own row (a day note, the month note); the others' notes are not shown.
 * Server: elite.vet.planner.view_month / set_my_day_note / set_my_month_note.
 */
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, useState, onWillStart } from "@odoo/owl";
import { dayTitle, monthTitle, textOn } from "@elite_vet_planning/planner/planner";

const { Info } = luxon;

function pad(n) { return String(n).padStart(2, "0"); }
function shiftMonth(iso, delta) {
    const [y, m] = iso.split("-").map(Number);
    const d = new Date(y, m - 1 + delta, 1);
    return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-01";
}

export class RosterView extends Component {
    static template = "elite_vet_planning.RosterView";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        const now = new Date();
        this.state = useState({
            month: now.getFullYear() + "-" + pad(now.getMonth() + 1) + "-01",
            data: null, busy: false, edit: null,   // edit = {day, note} of the open day note
        });
        onWillStart(() => this.load());
    }

    async call(method, ...args) {
        this.state.busy = true;
        try {
            this.state.data = await this.orm.call("elite.vet.planner", method, [this.state.month, ...args]);
        } finally {
            this.state.busy = false;
        }
    }
    load() { return this.call("view_month"); }
    async goMonth(delta) {
        this.state.month = shiftMonth(this.state.month, delta);
        this.state.edit = null;
        await this.load();
    }
    get monthLabel() { return monthTitle(this.state.month); }
    get staffGroups() {
        const data = this.state.data;
        return data.roles.map((r) => ({ ...r, staff: data.staff.filter((s) => s.role === r.key) }))
            .filter((g) => g.staff.length);
    }
    weekdayAbbr(day) { return Info.weekdays("short")[day.weekday]; }
    dayTitle(day) { return dayTitle(day.date); }
    textOn(hex) { return textOn(hex); }
    dayClass(day, extra = "") {
        return [extra, day.weekend ? "evp-we" : "", day.holiday ? "evp-hol" : "", day.today ? "evp-today" : ""].join(" ");
    }
    isMe(member) { return member.id === this.state.data.me; }
    // own row, and for the Recepce account also people without an account (request 6. 12.)
    canNote(member) { return this.state.data.editable.includes(member.id); }
    personDay(member, day) {
        const person = this.state.data.people[member.id] || this.state.data.people[String(member.id)] || {};
        return person[day.date] || [];
    }
    pillStyle(p) { return p.color ? `background:${p.color};color:${textOn(p.color)};border-color:${p.color}` : null; }
    note(member, day) {
        const notes = this.state.data.notes[member.id] || this.state.data.notes[String(member.id)] || {};
        return notes[day.date] || "";
    }
    monthNote(member) {
        const notes = this.state.data.month_notes;
        return notes[member.id] || notes[String(member.id)] || "";
    }

    openNote(member, day) {
        if (!this.canNote(member)) return;
        this.state.edit = { member, day, note: this.note(member, day) };
    }
    async saveNote() {
        const { member, day, note } = this.state.edit;
        this.state.edit = null;
        await this.call("set_my_day_note", day.date, note, this.isMe(member) ? false : member.id);
    }
    async saveMonthNote(member, ev) {
        await this.call("set_my_month_note", ev.target.value, this.isMe(member) ? false : member.id);
    }
}

registry.category("actions").add("elite_vet_planning.roster_view", RosterView);
