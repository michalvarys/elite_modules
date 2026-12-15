/** @odoo-module **/
/**
 * Přehled herny (client action "elite_arena_ggleap.dashboard").
 * Figures come from elite.arena.ggleap.dashboard.get_data(); charts use Odoo's Chart.js bundle.
 * Two sources that are never added up: ggLeap (playing and visits) and money (till sales and
 * expenses entered by hand, module elite_finance). The mode switch shows both or one of them.
 * The page starts with one plain sentence about the period, then cards (with the change
 * against the comparison period), then panels. Every card, bar and row opens the records.
 */
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadBundle } from "@web/core/assets";
import { ExpensePanels, SalesPanels, useFinanceActions } from "@elite_finance/dashboard/panels";
import { COLORS as MONEY_COLORS, expenseBars, firstSaleNote, moneyChartOptions, stackValues, timeRows } from "@elite_finance/dashboard/utils";
import { Component, onMounted, onPatched, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";

const COLORS = { time: "#4f46e5", visits: "#0f172a" };
const MODES = [
    { key: "all", label: "Vše" },
    { key: "play", label: "Jen hraní (ggLeap)" },
    { key: "sales", label: "Jen prodej (PoS)" },
    { key: "money", label: "Příjmy a výdaje" },
];
const PALETTE = ["#4f46e5", "#ea580c", "#0891b2", "#db2777", "#4d7c0f", "#64748b"];
const MONTHS = ["leden", "únor", "březen", "duben", "květen", "červen", "červenec", "srpen", "září", "říjen", "listopad", "prosinec"];
const DAYS = ["Po", "Út", "St", "Čt", "Pá", "So", "Ne"];
const DAY_NAMES = ["v pondělí", "v úterý", "ve středu", "ve čtvrtek", "v pátek", "v sobotu", "v neděli"];
const SEGMENT_COLORS = {
    aktivni_stali: "#16a34a", jednou_nedavno: "#0891b2", ohrozeni: "#d97706",
    ztraceni: "#dc2626", jednou_davno: "#9ca3af", nikdy: "#cbd5e1",
};

const money = new Intl.NumberFormat("cs-CZ", { style: "currency", currency: "CZK", maximumFractionDigits: 0 });
const number = new Intl.NumberFormat("cs-CZ", { maximumFractionDigits: 1 });
const whole = new Intl.NumberFormat("cs-CZ", { maximumFractionDigits: 0 });

function pad(n) { return String(n).padStart(2, "0"); }
function iso(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }
function parseIso(s) { return new Date(s + "T12:00:00"); }
function addDays(d, n) { const x = new Date(d); x.setDate(x.getDate() + n); return x; }
function startOfWeek(d) { return addDays(d, -((d.getDay() + 6) % 7)); }
function czDate(s) { const d = parseIso(s); return d.getDate() + ". " + (d.getMonth() + 1) + ". " + d.getFullYear(); }
/** Czech plural: 1 návštěva, 2–4 návštěvy, 5+ návštěv. */
function plural(n, one, few, many) {
    const v = Math.round(n);
    return whole.format(v) + " " + (v === 1 ? one : v >= 2 && v <= 4 ? few : many);
}

function presets(today) {
    const y = today.getFullYear(), m = today.getMonth();
    const monthStart = new Date(y, m, 1, 12), prevMonthStart = new Date(y, m - 1, 1, 12);
    const prevMonthEnd = new Date(y, m, 0, 12);
    const dayOfMonth = today.getDate();
    const sameDayPrevMonth = new Date(y, m - 1, Math.min(dayOfMonth, prevMonthEnd.getDate()), 12);
    const week = startOfWeek(today);
    return {
        today: { label: "Dnes", from: today, to: today, compareFrom: addDays(today, -7), compareTo: addDays(today, -7), word: "dnes" },
        yesterday: { label: "Včera", from: addDays(today, -1), to: addDays(today, -1), compareFrom: addDays(today, -8), compareTo: addDays(today, -8), word: "včera" },
        week: { label: "Tento týden", from: week, to: today, compareFrom: addDays(week, -7), compareTo: addDays(today, -7), word: "tento týden" },
        last_week: { label: "Minulý týden", from: addDays(week, -7), to: addDays(week, -1), word: "minulý týden" },
        month: { label: "Tento měsíc", from: monthStart, to: today, compareFrom: prevMonthStart, compareTo: sameDayPrevMonth, word: "tento měsíc" },
        last_month: { label: "Minulý měsíc", from: prevMonthStart, to: prevMonthEnd,
                      compareFrom: new Date(y, m - 2, 1, 12), compareTo: new Date(y, m - 1, 0, 12), word: "minulý měsíc" },
        days30: { label: "30 dní", from: addDays(today, -29), to: today, word: "za posledních 30 dní" },
        year: { label: "Letos", from: new Date(y, 0, 1, 12), to: today, compareFrom: new Date(y - 1, 0, 1, 12), compareTo: new Date(y - 1, m, dayOfMonth, 12), word: "letos" },
        all: { label: "Od začátku", from: null, to: null, word: "od začátku" },
    };
}

export class GgleapDashboard extends Component {
    static template = "elite_arena_ggleap.Dashboard";
    static components = { ExpensePanels, SalesPanels };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.today = new Date(); this.today.setHours(12, 0, 0, 0);
        this.presets = presets(this.today);
        this.state = useState({ preset: "month", from: "", to: "", data: null, loading: true, trendStep: "weeks", mode: "all" });
        this.refs = { daily: useRef("daily"), trend: useRef("trend"), payments: useRef("payments"), machines: useRef("machines") };
        this.charts = [];
        this.reload = () => this.load();
        this.finance = useFinanceActions(() => this.state.data.finance, () => this.state.data.period, this.reload);
        this.chartsDirty = true;
        const drawIfDirty = () => { if (this.chartsDirty && !this.state.loading) { this.chartsDirty = false; this.renderCharts(); } };
        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
            await this.load();
        });
        onMounted(drawIfDirty);
        onPatched(drawIfDirty);
        onWillUnmount(() => this.destroyCharts());
    }

    // ---------- data ----------
    get presetList() { return Object.entries(this.presets).map(([key, p]) => ({ key, label: p.label })); }

    async load() {
        this.state.loading = true;
        let args;
        if (this.state.preset === "custom") {
            args = [this.state.from || null, this.state.to || null, null, null, true];
        } else {
            const p = this.presets[this.state.preset];
            args = [p.from ? iso(p.from) : null, p.to ? iso(p.to) : null,
                    p.compareFrom ? iso(p.compareFrom) : null, p.compareTo ? iso(p.compareTo) : null,
                    this.state.preset !== "all"];
        }
        const data = await this.orm.call("elite.arena.ggleap.dashboard", "get_data", args);
        this.chartsDirty = true;
        this.state.data = data;
        this.state.from = data.period.from;
        this.state.to = data.period.to;
        this.state.loading = false;
    }
    async setPreset(key) { this.state.preset = key; await this.load(); }
    setMode(mode) { this.chartsDirty = true; this.state.mode = mode; }
    /** Without the right to expenses "Příjmy a výdaje" would only repeat the sales. */
    get modes() { return MODES.filter((m) => m.key !== "money" || this.seesExpenses); }
    get seesExpenses() { return this.state.data.finance.can_see_expenses; }
    get showPlay() { return ["all", "play"].includes(this.state.mode); }
    get showSales() { return ["all", "sales"].includes(this.state.mode); }
    get showExpenses() { return this.seesExpenses && ["all", "money"].includes(this.state.mode); }
    setTrendStep(step) { this.chartsDirty = true; this.state.trendStep = step; }
    async onDateChange(field, ev) {
        this.state[field] = ev.target.value;
        this.state.preset = "custom";
        await this.load();
    }

    // ---------- formatting ----------
    money(v) { return money.format(v || 0); }
    number(v) { return number.format(v || 0); }
    whole(v) { return whole.format(v || 0); }
    periodLabel(p) { return p.from === p.to ? czDate(p.from) : czDate(p.from) + " – " + czDate(p.to); }
    syncLabel() {
        const s = this.state.data.sync;
        if (!s.last_success_at) return "data z ggLeapu zatím nejsou";
        const at = new Date(s.last_success_at.replace(" ", "T") + "Z");
        const minutes = Math.round((Date.now() - at.getTime()) / 60000);
        if (minutes < 2) return "data z ggLeapu aktuální";
        if (minutes < 120) return "data z ggLeapu před " + minutes + " min";
        return "data z ggLeapu z " + at.toLocaleString("cs-CZ", { dateStyle: "short", timeStyle: "short" });
    }
    get periodWord() {
        const p = this.presets[this.state.preset];
        return p ? p.word : "v období " + this.periodLabel(this.state.data.period);
    }
    when(text) {
        const word = this.periodWord;
        return word.charAt(0).toUpperCase() + word.slice(1) + text;
    }
    /** " To je o 12 % víc než…" for one figure. */
    compared(key) {
        const k = this.state.data.kpi, previous = this.state.data.kpi_previous;
        if (!previous || !(previous[key] > 0)) return "";
        const pct = Math.round((k[key] / previous[key] - 1) * 100);
        if (Math.abs(pct) < 3) return " Zhruba stejně jako ve srovnávaném období.";
        return " To je o " + Math.abs(pct) + " % " + (pct > 0 ? "víc" : "míň") + " než ve srovnávaném období.";
    }
    /** Money in plain words: only the till and the expenses. */
    get moneyHeadline() {
        const k = this.state.data.kpi;
        if (this.state.mode === "play") return "";
        let text = this.when(" jsme v pokladně utržili ") + this.money(k.sales) + "." + this.compared("sales");
        if (this.state.mode === "sales" || !this.seesExpenses) return text;
        if (!k.expense_count) return text + " Výdaje zatím nejsou zapsané, proto nejde říct, kolik zbylo.";
        text += " Výdaje byly " + this.money(k.expenses) + ", ";
        return text + (k.result >= 0 ? "zbývá " + this.money(k.result) + "." : "to je o " + this.money(-k.result) + " víc než tržby.");
    }
    /** Playing in plain words: only ggLeap. */
    get playHeadline() {
        const k = this.state.data.kpi;
        if (!this.showPlay) return "";
        if (!k.visits && !k.revenue) return this.when(" nejsou v ggLeapu žádné návštěvy.");
        // after the sentence about money the period would only repeat
        let text = (this.moneyHeadline ? "Ve stejné době k nám přišlo " : this.when(" k nám přišlo ")) + plural(k.visits, "návštěva", "návštěvy", "návštěv");
        if (k.players) text += " od " + plural(k.players, "hráče", "hráčů", "hráčů");
        if (k.new_players) text += " (z toho " + plural(k.new_players, "nový", "noví", "nových") + ")";
        return text + "." + this.compared("visits") + " Odehráli " + this.whole(k.hours_played) + " hodin.";
    }
    get salesNote() { return this.showPlay && this.state.mode === "play" ? "" : firstSaleNote(this.state.data.finance, this.state.data.period); }
    delta(key, plain = false, costly = false) {
        const d = this.state.data;
        const up = costly ? "text-danger" : "text-success", down = costly ? "text-success" : "text-danger";
        if (!d.kpi_previous) return { text: "", cls: "" };
        const now = d.kpi[key] || 0, prev = d.kpi_previous[key] || 0;
        if (!prev) return now ? { text: "nové", cls: costly ? "text-muted" : up } : { text: "", cls: "" };
        if (plain) {  // percentages: show the difference in points
            const diff = Math.round(now - prev);
            return { text: (diff >= 0 ? "▲ " : "▼ ") + Math.abs(diff) + " b.", cls: diff >= 0 ? up : down };
        }
        if (now < 0 || prev < 0) {  // the result can be negative: percentages would mislead
            const diff = now - prev;
            return { text: (diff >= 0 ? "▲ " : "▼ ") + this.money(Math.abs(diff)), cls: diff >= 0 ? up : down };
        }
        const pct = ((now / prev) - 1) * 100;
        if (pct > 900) return { text: "▲ víc než 10×", cls: up };
        return { text: (pct >= 0 ? "▲ " : "▼ ") + Math.abs(pct).toFixed(0) + " %", cls: pct >= 0 ? up : down };
    }
    /** Cards in two groups, so money and ggLeap figures are not mixed up. */
    get cardGroups() {
        const k = this.state.data.kpi;
        const sales = { key: "sales", label: "Tržby v pokladně", value: this.money(k.sales),
                        hint: "bez DPH " + this.money(k.sales_untaxed), open: () => this.finance.openReceipts() };
        const orders = [
            { key: "sales_orders", label: "Účtenek", value: this.whole(k.sales_orders),
              hint: "za den " + this.number(k.sales_orders / this.state.data.period.days), open: () => this.finance.openReceipts() },
            { key: "avg_order", label: "Průměrná účtenka", value: this.money(k.avg_order), hint: "",
              open: () => this.finance.openReceipts() },
        ];
        const expenses = !this.seesExpenses ? [] : [
            { key: "expenses", label: "Výdaje", value: this.money(k.expenses), costly: true,
              hint: "bez DPH " + this.money(k.expenses_untaxed), open: () => this.finance.openExpenses() },
            { key: "result", label: "Zbývá (tržby − výdaje)", value: this.money(k.result), hint: "obojí včetně DPH",
              cls: k.result < 0 ? "text-danger" : "", open: () => this.finance.openExpenses() },
        ];
        const play = [
            { key: "revenue", label: "Hodnota hraní v ggLeapu", value: this.money(k.revenue), hint: "není to tržba, nikam se nepřičítá",
              open: () => this.openLines() },
            { key: "visits", label: "Návštěvy", value: this.whole(k.visits),
              hint: "den, kdy hráč přišel · herních sezení " + this.whole(k.sessions),
              open: () => this.openVisits() },
            { key: "players", label: "Různých hráčů", value: this.whole(k.players),
              hint: "průměrně utratil " + this.money(k.avg_per_player), open: () => this.openVisits() },
            { key: "new_players", label: "Noví hráči", value: this.whole(k.new_players),
              hint: "poprvé u nás v tomto období", open: () => this.openNewPlayers() },
            { key: "new_returned_pct", label: "Noví, kteří se vrátili", value: (k.new_players ? k.new_returned_pct : 0) + " %",
              hint: k.new_players ? this.whole(k.new_returned) + " z " + this.whole(k.new_players) + " přišlo znovu do 30 dní" : "žádní noví hráči",
              plain: true, open: () => this.openNewPlayers() },
            { key: "hours_played", label: "Odehráno hodin", value: this.whole(k.hours_played),
              hint: "průměrné sezení " + this.number(k.avg_visit_hours) + " h", open: () => this.openVisits() },
            { key: "hours_free", label: "Rozdáno hodin zdarma", value: this.whole(k.hours_free),
              hint: "dárky, akce a odměny", open: () => this.openLines([["kind", "=", "free"]], "Hraní zdarma") },
            { key: "bookings", label: "Rezervace", value: this.whole(k.bookings),
              hint: k.bookings_noshow ? "nedorazilo: " + this.whole(k.bookings_noshow) : "všichni dorazili nebo teprve přijdou",
              open: () => this.openBookings() },
        ];
        const money = { key: "money", title: "Peníze z pokladny (PoS)" + (this.showExpenses ? " a výdaje" : "") };
        return [
            { ...money, cards: { all: [sales, ...expenses, ...orders], sales: [sales, ...orders], money: [sales, ...expenses] }[this.state.mode] },
            { key: "play", title: "Hraní a návštěvy z ggLeapu", cards: this.showPlay ? play : null },
        ].filter((g) => g.cards);
    }
    get timeChart() {
        const split = "Hodiny koupené dnes se můžou odehrát jindy, proto tržby a hraní nikdy nesedí na korunu.";
        return {
            all: ["Tržby, hraní" + (this.seesExpenses ? " a výdaje" : "") + " v čase",
                  "Každý sloupec je samostatný údaj: tržby z pokladny, hodnota hraní z ggLeapu" + (this.seesExpenses ? " a výdaje" : "") + ". Nesčítají se. " + split],
            play: ["Hraní a návštěvy v čase (ggLeap)", "Sloupce jsou hodnota hraní v ggLeapu, čára je počet návštěv. Nejsou to tržby. " + split],
            sales: ["Tržby v čase (PoS)", "Všechno, co se namarkovalo v pokladně, včetně herních hodin."],
            money: ["Příjmy a výdaje v čase", "Vlevo tržby z pokladny, vpravo výdaje rozdělené podle kategorií. Čára ukazuje, kolik zbývá."],
        }[this.state.mode];
    }
    sharePct(value, total) { return total ? Math.round((value / total) * 100) : 0; }

    // ---------- heatmap ----------
    get heat() {
        const grid = this.state.data.heatmap;
        let max = 0, best = null;
        const used = new Set();
        grid.forEach((row, d) => row.forEach((v, h) => {
            if (v) used.add(h);
            if (v > max) { max = v; best = { d, h, v }; }
        }));
        // show the hours the arena is used (from the first to the last used hour), at least 10–23
        let hours = [...used].sort((a, b) => a - b);
        const from = Math.min(hours.length ? hours[0] : 10, 10), to = Math.max(hours.length ? hours[hours.length - 1] : 23, 23);
        hours = [];
        for (let h = from; h <= to; h++) hours.push(h);
        const rows = grid.map((row, d) => ({
            day: DAYS[d], d,
            cells: hours.map((h) => ({ h, v: row[h], style: this.heatStyle(row[h], max) })),
        }));
        let sentence = "";
        if (best) {
            sentence = "Nejvíc lidí přichází " + DAY_NAMES[best.d] + " kolem " + best.h + ":00.";
        }
        return { hours, rows, max, sentence };
    }
    heatStyle(v, max) {
        if (!v || !max) return "background:#f8fafc;color:transparent";
        const a = 0.12 + 0.88 * (v / max);
        return "background:rgba(79,70,229," + a.toFixed(2) + ");color:" + (a > 0.55 ? "#fff" : "#1e1b4b");
    }

    // ---------- segments ----------
    get segments() {
        const rows = this.state.data.segments;
        const total = rows.reduce((s, r) => s + r.count, 0);
        return rows.map((r) => ({ ...r, color: SEGMENT_COLORS[r.key], pct: this.sharePct(r.count, total) }));
    }
    get segmentSentence() {
        const s = Object.fromEntries(this.state.data.segments.map((r) => [r.key, r]));
        /** Czech verb agreement: 1 přestal, 2–4 přestali, 5+ přestalo. */
        const verb = (n, one, few, many) => (n === 1 ? one : n >= 2 && n <= 4 ? few : many);
        const leaving = (s.ohrozeni?.count || 0) + (s.ztraceni?.count || 0);
        let text = "";
        if (leaving) {
            text += plural(leaving, "pravidelný hráč", "pravidelní hráči", "pravidelných hráčů") + " k nám " +
                verb(leaving, "přestal", "přestali", "přestalo") + " chodit";
            if (s.ohrozeni?.count) {
                text += " (" + this.whole(s.ohrozeni.count) + " z nich teprve nedávno, ty má smysl pozvat zpátky hned)";
            }
            text += ". ";
        }
        const once = s.jednou_davno?.count || 0;
        if (once) {
            text += plural(once, "hráč", "hráči", "hráčů") + " " + verb(once, "přišel", "přišli", "přišlo") +
                " jen jednou a už se " + verb(once, "nevrátil", "nevrátili", "nevrátilo") + ".";
        }
        return text;
    }

    // ---------- games ----------
    get games() {
        const g = this.state.data.games;
        const max = g.rows.length ? g.rows[0].players : 0;
        const rows = g.rows.map((r) => {
            let change = "", cls = "";
            if (r.previous !== null && r.previous !== undefined) {
                const diff = r.players - r.previous;
                if (!r.previous) { change = "nová"; cls = "text-success"; }
                else if (diff) { change = (diff > 0 ? "▲ " : "▼ ") + Math.abs(diff); cls = diff > 0 ? "text-success" : "text-danger"; }
            }
            return { ...r, pct: this.sharePct(r.players, max), change, cls };
        });
        let sentence = "";
        if (rows.length) {
            const top = rows[0];
            sentence = "Nejvíc hráčů hraje " + top.name + ": " + plural(top.players, "hráč", "hráči", "hráčů") +
                ", to je " + top.share + " % všech, kdo u nás na PC něco hráli.";
            if (rows.length > 1) {
                sentence += " Za ní " + rows.slice(1, 3).map((r) => r.name + " (" + r.share + " %)").join(" a ") + ".";
            }
        }
        return { rows, sentence, players: g.players };
    }
    openGame(row) {
        this.action.doAction({
            type: "ir.actions.act_window", name: "Kontakty · hrají " + row.name, res_model: "res.partner",
            views: [[false, "list"], [false, "form"]], domain: [["ggleap_game_ids", "in", [row.id]]],
        });
    }

    // ---------- drill-down ----------
    utcDomain(field) {
        const p = this.state.data.period;
        return [[field, ">=", p.utc_from], [field, "<", p.utc_to]];
    }
    title(text) { return text + " · " + this.periodLabel(this.state.data.period); }
    openLines(extra = [], title = "Tržby podle položek") {
        this.action.doAction({
            type: "ir.actions.act_window", name: this.title(title), res_model: "elite.arena.ggleap.transaction.line",
            views: [[false, "pivot"], [false, "graph"], [false, "list"]],
            domain: [["is_paid", "=", true], ...this.utcDomain("date"), ...extra],
            context: { pivot_row_groupby: ["name"] },
        });
    }
    openTransactions(extra = [], title = "Prodeje") {
        this.action.doAction({
            type: "ir.actions.act_window", name: this.title(title), res_model: "elite.arena.ggleap.transaction",
            views: [[false, "list"], [false, "pivot"], [false, "form"]],
            domain: [["is_paid", "=", true], ...this.utcDomain("date"), ...extra],
        });
    }
    openVisits(extra = [], title = "Herní sezení") {
        this.action.doAction({
            type: "ir.actions.act_window", name: this.title(title), res_model: "elite.arena.ggleap.visit",
            views: [[false, "list"], [false, "pivot"], [false, "graph"], [false, "form"]],
            domain: [...this.utcDomain("start"), ...extra],
        });
    }
    openNewPlayers() {
        this.action.doAction({
            type: "ir.actions.act_window", name: this.title("Noví hráči"), res_model: "elite.arena.ggleap.player",
            views: [[false, "list"], [false, "form"]], domain: this.utcDomain("first_visit"),
        });
    }
    openBookings() {
        this.action.doAction({
            type: "ir.actions.act_window", name: this.title("Rezervace"), res_model: "elite.arena.ggleap.booking",
            views: [[false, "list"], [false, "calendar"]], domain: this.utcDomain("start"),
        });
    }
    openSegment(row) {
        this.action.doAction({
            type: "ir.actions.act_window", name: "Hráči · " + row.label, res_model: "elite.arena.ggleap.player",
            views: [[false, "list"], [false, "form"]],
            domain: [["segment", "=", row.key], ["deleted", "=", false]],
        });
    }
    openPlayer(row) {
        this.action.doAction({
            type: "ir.actions.act_window", res_model: "elite.arena.ggleap.player", res_id: row.id,
            views: [[false, "form"]],
        });
    }
    openProduct(row) { this.openLines([["name", "=", row.name]], row.name); }

    // ---------- segment trend ----------
    /** Points of the chosen step: end of every week, or end of every month (the current one so far). */
    get trendPoints() { return this.state.data.segment_trend[this.state.trendStep]; }
    trendLabel(p, i, pts) {
        const x = parseIso(p.date);
        if (this.state.trendStep === "weeks") return x.getDate() + ". " + (x.getMonth() + 1) + ".";
        const partial = i === pts.length - 1 && addDays(x, 1).getDate() !== 1;
        return MONTHS[x.getMonth()] + " " + x.getFullYear() + (partial ? " (zatím)" : "");
    }
    /** Change over the last 4 weeks / 3 months per group (regulars up = good, leaving/lost up = bad),
     *  and the regulars since the last campaign started. */
    get trend() {
        const t = this.state.data.segment_trend, monthly = this.state.trendStep === "months";
        const pts = this.trendPoints, last = pts[pts.length - 1], base = pts[Math.max(0, pts.length - (monthly ? 4 : 5))];
        const steps = pts.length - 1 - pts.indexOf(base);
        const good = { aktivni_stali: 1, jednou_nedavno: 1, ohrozeni: -1, ztraceni: -1 };
        const changes = Object.keys(good).map((key) => {
            const diff = last[key] - base[key];
            const better = diff * good[key] > 0;
            return { key, label: t.labels[key], color: SEGMENT_COLORS[key], now: last[key],
                     text: !steps ? "" : diff ? " (" + (diff > 0 ? "+" : "−") + this.whole(Math.abs(diff)) + ")" : " (beze změny)",
                     cls: !diff || !steps ? "text-muted" : better ? "text-success" : "text-danger" };
        });
        const regulars = (diff) => diff > 0 ? "pravidelných hráčů přibylo " + this.whole(diff)
            : diff < 0 ? "pravidelných hráčů ubylo " + this.whole(-diff) : "počet pravidelných hráčů se nezměnil";
        let sentence = "";
        if (steps) {
            const leaving = last.ohrozeni + last.ztraceni - base.ohrozeni - base.ztraceni;
            // steps is 1–4 weeks or 1–3 months
            const span = monthly ? (steps === 1 ? "Za poslední měsíc" : "Za poslední " + steps + " měsíce")
                : (steps === 1 ? "Za poslední týden" : "Za poslední " + steps + " týdny");
            sentence = span + " (do " + czDate(last.date) + ") " + regulars(last.aktivni_stali - base.aktivni_stali);
            sentence += leaving > 0 ? " a odcházejících (přestává chodit + ztracení) přibylo " + this.whole(leaving) + ". "
                : leaving < 0 ? " a odcházejících (přestává chodit + ztracení) ubylo " + this.whole(-leaving) + ". "
                : " a odcházejících je stejně. ";
        }
        // the last campaign: compare the regulars at its start (last point before it) with now
        let campaign = "";
        const camp = t.campaigns[t.campaigns.length - 1];
        if (camp) {
            const before = [...t.weeks].reverse().find((p) => p.date < camp.date) || t.weeks[0];
            const now = t.weeks[t.weeks.length - 1];
            const diff = now.aktivni_stali - before.aktivni_stali;
            campaign = "Od spuštění kampaně „" + camp.label + "“ (" + czDate(camp.date) + ") " + regulars(diff) +
                " (z " + this.whole(before.aktivni_stali) + " na " + this.whole(now.aktivni_stali) + "). " +
                "Počty ovlivňují i prázdniny nebo počasí, proto porovnejte i průběh před kampaní.";
        }
        let note = "";
        if (t.lost_from > pts[0].date) {
            note = "Návštěvy máme od " + czDate(t.first) + ", proto ztracené (" + t.lost_days + " dní bez návštěvy) umíme poznat až od " +
                czDate(t.lost_from) + " a jejich počet do té doby roste i proto, že se historie teprve plní.";
        }
        return { sentence, campaign, note, changes };
    }

    // ---------- charts ----------
    destroyCharts() { this.charts.forEach((c) => c.destroy()); this.charts = []; }
    renderCharts() {
        this.destroyCharts();
        const d = this.state.data;
        if (!d || !window.Chart) return;
        const Chart = window.Chart;
        if (this.refs.daily.el) {
            const mode = this.state.mode;
            const { rows, labels } = timeRows(d.daily, ["time", "food", "other", "visits", "sales", "expense"]);
            const bar = (label, value, color, stack) => ({ label, data: rows.map(value), backgroundColor: color, stack, yAxisID: "y", order: 2 });
            const line = (label, value, color, yAxisID) => ({ type: "line", label, data: rows.map(value), borderColor: color, backgroundColor: color,
                borderWidth: 2, pointRadius: 2, tension: 0.25, yAxisID, stack: "line", order: 1 });
            const sales = bar("Tržby v pokladně (PoS)", (r) => r.sales, MONEY_COLORS.sales, "sales");
            const play = bar("Hodnota hraní (ggLeap)", (r) => r.time + r.food + r.other, MONEY_COLORS.play, "play");
            const visits = line("Návštěvy (ggLeap)", (r) => r.visits, COLORS.visits, "y2");
            const datasets = {
                all: () => [sales, play, ...(this.seesExpenses ? [bar("Výdaje", (r) => r.expense, MONEY_COLORS.expense, "expense")] : []), visits],
                play: () => [play, visits],
                sales: () => [sales],
                money: () => [sales, ...expenseBars(rows, d.finance.expense_categories),
                              line("Zbývá", (r) => r.sales - r.expense, MONEY_COLORS.result, "y")],
            }[mode]();
            const withVisits = datasets.includes(visits);
            this.charts.push(new Chart(this.refs.daily.el, {
                type: "bar", plugins: [stackValues], data: { labels, datasets },
                options: moneyChartOptions(withVisits ? { y2: { position: "right", grid: { drawOnChartArea: false }, beginAtZero: true,
                                                                title: { display: true, text: "Návštěvy" } } } : {}),
            }));
        }
        if (this.refs.trend.el && d.segment_trend) {
            const t = d.segment_trend, pts = this.trendPoints, monthly = this.state.trendStep === "months";
            const keys = ["aktivni_stali", "jednou_nedavno", "ohrozeni", "ztraceni", "jednou_davno"];
            // a campaign is drawn at the first point after it started (the first one that can show its effect)
            const marks = t.campaigns.map((c) => ({ ...c, index: pts.findIndex((p) => p.date >= c.date) }))
                .filter((c) => c.index >= 0);
            const campaignLines = {
                id: "egdCampaigns",
                afterDatasetsDraw(chart) {
                    const { ctx, chartArea, scales } = chart;
                    ctx.save();
                    ctx.strokeStyle = "#7c3aed"; ctx.fillStyle = "#7c3aed"; ctx.setLineDash([4, 4]);
                    ctx.font = "11px sans-serif"; ctx.textAlign = "left";
                    marks.forEach((m, n) => {
                        const x = scales.x.getPixelForValue(m.index);
                        ctx.beginPath(); ctx.moveTo(x, chartArea.top); ctx.lineTo(x, chartArea.bottom); ctx.stroke();
                        ctx.fillText(m.label, x + 4, chartArea.top + 10 + 13 * (n % 3));
                    });
                    ctx.restore();
                },
            };
            this.charts.push(new Chart(this.refs.trend.el, {
                type: "line",
                plugins: [campaignLines],
                data: {
                    labels: pts.map((p, i) => this.trendLabel(p, i, pts)),
                    datasets: keys.map((k) => ({
                        label: t.labels[k], data: pts.map((p) => p[k]), borderColor: SEGMENT_COLORS[k],
                        backgroundColor: SEGMENT_COLORS[k], borderWidth: 2, pointRadius: monthly ? 3 : 2, tension: 0.25,
                        hidden: k === "jednou_davno" })),
                },
                options: {
                    maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
                    plugins: { legend: { position: "bottom" }, tooltip: { callbacks: {
                        title: (items) => (monthly ? "Konec měsíce, " : "Konec týdne, ") + czDate(pts[items[0].dataIndex].date),
                        label: (ctx) => {
                            const i = ctx.dataIndex, k = keys[ctx.datasetIndex];
                            const diff = i ? pts[i][k] - pts[i - 1][k] : 0;
                            return ctx.dataset.label + ": " + whole.format(ctx.parsed.y) + (i && diff
                                ? " (" + (diff > 0 ? "+" : "−") + whole.format(Math.abs(diff)) + (monthly ? " za měsíc)" : " za týden)") : "");
                        },
                        afterBody: (items) => marks.filter((m) => m.index === items[0].dataIndex)
                            .map((m) => "Kampaň " + czDate(m.date) + ": " + m.label) } } },
                    scales: { y: { beginAtZero: true, title: { display: true, text: "Hráčů" } } },
                },
            }));
        }
        if (this.refs.payments.el && d.payment_methods.length) {
            const pm = d.payment_methods;
            this.charts.push(new Chart(this.refs.payments.el, {
                type: "doughnut",
                data: { labels: pm.map((r) => r.label), datasets: [{ data: pm.map((r) => r.amount), backgroundColor: pm.map((_r, i) => PALETTE[i]) }] },
                options: { maintainAspectRatio: false, plugins: { legend: { position: "right" },
                           tooltip: { callbacks: { label: (ctx) => ctx.label + ": " + money.format(ctx.parsed) } } },
                           onClick: (_e, els) => {
                               if (!els.length) return;
                               const field = { cash: "paid_cash", card: "paid_card", balance: "paid_balance" }[pm[els[0].index].method];
                               this.openTransactions([[field, ">", 0]], pm[els[0].index].label);
                           } },
            }));
        }
        if (this.refs.machines.el && d.machines.length) {
            const ms = d.machines;
            this.charts.push(new Chart(this.refs.machines.el, {
                type: "bar",
                data: { labels: ms.map((m) => m.name), datasets: [{ label: "Odehráno hodin", data: ms.map((m) => m.hours), backgroundColor: COLORS.time }] },
                options: { indexAxis: "y", maintainAspectRatio: false, plugins: { legend: { display: false },
                           tooltip: { callbacks: { label: (ctx) => number.format(ctx.parsed.x) + " h, " + ms[ctx.dataIndex].visits + " návštěv" } } },
                           onClick: (_e, els) => { if (els.length) { const m = ms[els[0].index]; this.openVisits([["place", "=", m.name]], m.name); } } },
            }));
        }
    }
    get machinesHeight() { return Math.max(160, 22 * (this.state.data.machines.length || 1) + 40); }
}

registry.category("actions").add("elite_arena_ggleap.dashboard", GgleapDashboard);
