/** @odoo-module */
/**
 * Keeps the till working when the connection to the server hangs instead of failing.
 *
 * Odoo 18 switches the till to offline mode only when a request fails or the
 * browser reports that it is offline. When the network silently drops packets
 * (router without internet, Wi-Fi still connected), the order sync at payment
 * never answers and the till waits forever on "Still loading". Odoo 20 solves this
 * with a heartbeat; this is the same idea: when the sync stalls and the server does
 * not answer a short ping, the till goes offline, prints the receipt and keeps
 * selling. Paid orders stay on the till and are synced, and sent to EET, once the
 * server answers again. Orders carry a uuid that the server keeps unique, so a sync
 * that did reach the server is never created twice.
 */
import { patch } from "@web/core/utils/patch";
import { ConnectionAbortedError, ConnectionLostError, rpc } from "@web/core/network/rpc";
import { PosData } from "@point_of_sale/app/models/data_service";
import { PosStore } from "@point_of_sale/app/store/pos_store";

export const SYNC_STALL_MS = 5000; // sync without answer -> ask whether the server is reachable
export const PING_TIMEOUT_MS = 5000; // ping without answer -> server unreachable
export const RETRY_MS = 5000; // while offline, try the server this often
const BACK_ONLINE_EVENT = "elite-eet-pos-online";

const STALLED = Symbol("stalled");

function stall(ms) {
    let timer;
    const promise = new Promise((resolve) => {
        timer = setTimeout(() => resolve(STALLED), ms);
    });
    return { promise, cancel: () => clearTimeout(timer) };
}

/** True when the server answers within PING_TIMEOUT_MS (any answer, even an error). */
export async function serverReachable() {
    const request = rpc("/web/webclient/version_info", {}, { silent: true });
    const timer = setTimeout(() => request.abort(), PING_TIMEOUT_MS);
    try {
        await request;
        return true;
    } catch (error) {
        return !(error instanceof ConnectionLostError || error instanceof ConnectionAbortedError);
    } finally {
        clearTimeout(timer);
    }
}

patch(PosData.prototype, {
    async execute(params) {
        if (params?.type !== "call" || params.method !== "sync_from_ui" || this.network.offline) {
            return super.execute(...arguments);
        }
        const call = super.execute(...arguments);
        for (;;) {
            const timer = stall(SYNC_STALL_MS);
            let result;
            try {
                result = await Promise.race([call, timer.promise]);
            } finally {
                timer.cancel();
            }
            if (result !== STALLED) {
                return result;
            }
            // Slow is fine (e.g. EET answering late); unreachable is not.
            if (!(await serverReachable())) {
                call.catch(() => {}); // the hung request may still settle later
                this.eliteEetGoOffline();
                throw new ConnectionLostError("/web/dataset/call_kw/pos.order/sync_from_ui");
            }
        }
    },

    eliteEetGoOffline() {
        this.network.offline = true;
        this.eliteEetScheduleProbe();
    },

    eliteEetScheduleProbe() {
        clearTimeout(this.eliteEetProbeTimer);
        this.eliteEetProbeTimer = setTimeout(() => this.eliteEetProbe(), RETRY_MS);
    },

    async eliteEetProbe() {
        if (!this.network.offline) {
            return;
        }
        if (!(await serverReachable())) {
            this.eliteEetScheduleProbe();
            return;
        }
        // Same steps as Odoo's own "online" handler, then the paid orders are synced.
        this.network.offline = false;
        this.network.warningTriggered = false;
        await this.syncData();
        window.dispatchEvent(new CustomEvent(BACK_ONLINE_EVENT));
    },
});

patch(PosStore.prototype, {
    async setup() {
        await super.setup(...arguments);
        window.addEventListener(BACK_ONLINE_EVENT, () => this.syncAllOrders());
    },
});
