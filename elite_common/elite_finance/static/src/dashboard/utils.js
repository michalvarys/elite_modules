/** @odoo-module **/
/** Formatting and periods shared by the overviews of the arena and the tobacco shop. */

export const COLORS = { play: "#4f46e5", sales: "#0d9488", expense: "#dc2626", result: "#0f172a", other: "#94a3b8" };
export const PALETTE = ["#0d9488", "#ea580c", "#2563eb", "#db2777", "#7c3aed", "#4d7c0f", "#b45309", "#0891b2", "#64748b"];
export const DAYS = ["Po", "Út", "St", "Čt", "Pá", "So", "Ne"];

const moneyFormat = new Intl.NumberFormat("cs-CZ", { style: "currency", currency: "CZK", maximumFractionDigits: 0 });
const numberFormat = new Intl.NumberFormat("cs-CZ", { maximumFractionDigits: 1 });

export const money = (v) => moneyFormat.format(v || 0);
export const number = (v) => numberFormat.format(v || 0);
export const sharePct = (value, total) => (total > 0 ? Math.max(0, Math.round((value / total) * 100)) : 0);

const pad = (n) => String(n).padStart(2, "0");
export const iso = (d) => d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
export const parseIso = (s) => new Date(s + "T12:00:00");
export function addDays(d, n) { const x = new Date(d); x.setDate(x.getDate() + n); return x; }
export function czDate(s) { const d = parseIso(s); return d.getDate() + ". " + (d.getMonth() + 1) + ". " + d.getFullYear(); }
export const periodLabel = (p) => (p.from === p.to ? czDate(p.from) : czDate(p.from) + " – " + czDate(p.to));

/** Periods of the toolbar; compareFrom/compareTo missing = the same number of days before. */
export function presets(today) {
    const y = today.getFullYear(), m = today.getMonth(), dayOfMonth = today.getDate();
    const prevMonthEnd = new Date(y, m, 0, 12);
    const week = addDays(today, -((today.getDay() + 6) % 7));
    return {
        today: { label: "Dnes", word: "dnes", from: today, to: today, compareFrom: addDays(today, -7), compareTo: addDays(today, -7) },
        yesterday: { label: "Včera", word: "včera", from: addDays(today, -1), to: addDays(today, -1),
                     compareFrom: addDays(today, -8), compareTo: addDays(today, -8) },
        week: { label: "Tento týden", word: "tento týden", from: week, to: today, compareFrom: addDays(week, -7), compareTo: addDays(today, -7) },
        last_week: { label: "Minulý týden", word: "minulý týden", from: addDays(week, -7), to: addDays(week, -1) },
        month: { label: "Tento měsíc", word: "tento měsíc", from: new Date(y, m, 1, 12), to: today, compareFrom: new Date(y, m - 1, 1, 12),
                 compareTo: new Date(y, m - 1, Math.min(dayOfMonth, prevMonthEnd.getDate()), 12) },
        last_month: { label: "Minulý měsíc", word: "minulý měsíc", from: new Date(y, m - 1, 1, 12), to: prevMonthEnd,
                      compareFrom: new Date(y, m - 2, 1, 12), compareTo: new Date(y, m - 1, 0, 12) },
        days30: { label: "30 dní", word: "za posledních 30 dní", from: addDays(today, -29), to: today },
        year: { label: "Letos", word: "letos", from: new Date(y, 0, 1, 12), to: today,
                compareFrom: new Date(y - 1, 0, 1, 12), compareTo: new Date(y - 1, m, dayOfMonth, 12) },
        all: { label: "Od začátku", word: "od začátku", from: null, to: null },
    };
}

/** Change against the comparison period. `costly`: growth is bad (expenses), so it is red. */
export function delta(now, prev, costly = false) {
    const up = costly ? "text-danger" : "text-success", down = costly ? "text-success" : "text-danger";
    now = now || 0; prev = prev || 0;
    if (!prev) return now ? { text: "nové", cls: "text-muted" } : { text: "", cls: "" };
    if (prev < 0 || now < 0) {  // the difference can be negative: percentages would mislead
        const diff = now - prev;
        return { text: (diff >= 0 ? "▲ " : "▼ ") + money(Math.abs(diff)), cls: diff >= 0 ? up : down };
    }
    const ratio = now / prev;
    if (ratio > 10) return { text: "▲ víc než 10×", cls: up };
    if (Math.abs(ratio - 1) < 0.005) return { text: "beze změny", cls: "text-muted" };
    return { text: (ratio > 1 ? "▲ " : "▼ ") + Math.abs((ratio - 1) * 100).toFixed(0) + " %", cls: ratio > 1 ? up : down };
}

/** Rows of the time chart with their labels: days, or months for a period over 62 days.
 *  `keys` are the numeric columns to add up; by_category (expenses) is added up as well. */
export function timeRows(daily, keys) {
    if (daily.length <= 62) {
        return { rows: daily, labels: daily.map((r) => {
            const x = parseIso(r.date);
            return DAYS[(x.getDay() + 6) % 7] + " " + x.getDate() + ". " + (x.getMonth() + 1) + ".";
        }) };
    }
    const months = {};
    for (const r of daily) {
        const key = r.date.slice(0, 7);
        const row = (months[key] = months[key] || { date: key, by_category: {}, ...Object.fromEntries(keys.map((k) => [k, 0])) });
        for (const k of keys) row[k] += r[k] || 0;
        for (const [id, v] of Object.entries(r.by_category || {})) row.by_category[id] = (row.by_category[id] || 0) + v;
    }
    const rows = Object.values(months);
    return { rows, labels: rows.map((r) => r.date.slice(5, 7) + "/" + r.date.slice(0, 4)) };
}

/** Writes the amount above every stack of bars (in thousands of CZK when it would not fit). Each stack is
 *  one value (till, ggLeap, expenses), so the numbers can be read without hovering. */
export const stackValues = {
    id: "efdStackValues",
    afterDatasetsDraw(chart) {
        const { ctx, scales } = chart, tops = {};
        chart.data.datasets.forEach((ds, i) => {
            if (ds.type === "line" || !chart.isDatasetVisible(i)) return;
            chart.getDatasetMeta(i).data.forEach((el, n) => {
                const value = ds.data[n];
                if (!value) return;
                const top = (tops[ds.stack + "|" + n] = tops[ds.stack + "|" + n] || { total: 0, x: el.x, y: el.y, width: el.width });
                top.total += value;
                top.y = Math.min(top.y, el.y, scales.y.getPixelForValue(0));
            });
        });
        ctx.save();
        ctx.font = "600 11px sans-serif"; ctx.fillStyle = "#334155"; ctx.textAlign = "center"; ctx.textBaseline = "bottom";
        ctx.strokeStyle = "#fff"; ctx.lineWidth = 3; ctx.lineJoin = "round";  // readable over the line of the chart
        for (const t of Object.values(tops)) {
            const k = t.total / 1000, short = number(k), rounded = String(Math.round(k));
            const text = [money(t.total), short + " tis.", short, rounded].find((v) => ctx.measureText(v).width <= t.width + 6);
            if (text) { ctx.strokeText(text, t.x, t.y - 3); ctx.fillText(text, t.x, t.y - 3); }
        }
        ctx.restore();
    },
};

/** "Prodeje z pokladny jsou v Odoo až od …" for a period that starts earlier. */
export function firstSaleNote(finance, period) {
    if (!finance.first_sale || finance.first_sale <= period.from) return "";
    return "Prodeje z pokladny jsou v Odoo až od " + czDate(finance.first_sale) + ", dřívější tržby tu nejsou.";
}

/** Expense bars split by category, in the colours of the categories. */
export function expenseBars(rows, categories) {
    return categories.map((c) => ({
        label: c.label, data: rows.map((r) => (r.by_category || {})[String(c.id)] || 0),
        backgroundColor: c.color, stack: "expense", yAxisID: "y", order: 2 }));
}

/** Options of a stacked money bar chart. */
export function moneyChartOptions(scales = {}) {
    return {
        maintainAspectRatio: false, layout: { padding: { top: 16 } }, interaction: { mode: "index", intersect: false },
        plugins: { legend: { position: "bottom" }, tooltip: {
            filter: (item) => item.parsed.y !== 0,
            callbacks: { label: (ctx) => ctx.dataset.label + ": " + (ctx.dataset.yAxisID === "y2" ? number(ctx.parsed.y) : money(ctx.parsed.y)) } } },
        scales: { x: { stacked: true }, y: { stacked: true, ticks: { callback: (v) => money(v) } }, ...scales },
    };
}

export function doughnutConfig(rows, colors, onPick) {
    return {
        type: "doughnut",
        data: { labels: rows.map((r) => r.label), datasets: [{ data: rows.map((r) => r.amount), backgroundColor: colors }] },
        options: { maintainAspectRatio: false, plugins: { legend: { position: "right" },
                   tooltip: { callbacks: { label: (ctx) => ctx.label + ": " + money(ctx.parsed) } } },
                   onClick: (_e, els) => { if (els.length && onPick) onPick(rows[els[0].index]); } },
    };
}
