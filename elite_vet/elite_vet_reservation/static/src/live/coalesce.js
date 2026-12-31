/** @odoo-module */
/**
 * Live reload of the boards without a reload storm (request 31. 12.: "it lags, I have to refresh").
 *
 * Every change of a reservation or of Rozpis služeb sends "elite_vet_reservation/changed". A screen
 * that reloaded on each message got dozens of them at once: when the websocket connects it delivers
 * the messages missed meanwhile (27 board reloads in one second were seen in the log), and editing
 * the plan sends one per click. Each reload re-renders the whole screen, so the browser froze.
 *
 * coalesce(load) returns a trigger to call on every message:
 * - messages within `delay` ms give one load,
 * - a message during a running load gives one more load after it, never two at once,
 * - a hidden tab loads once when it is shown again.
 * trigger.cancel() stops a pending load (call it in onWillUnmount).
 */
export function coalesce(load, delay = 400) {
    let timer = null;
    let running = false;
    let again = false;
    let waitingForTab = false;
    let cancelled = false;

    const onVisible = () => {
        if (document.hidden) return;
        document.removeEventListener("visibilitychange", onVisible);
        waitingForTab = false;
        trigger();
    };

    async function run() {
        timer = null;
        if (cancelled) return;
        if (document.hidden) {
            if (!waitingForTab) {
                waitingForTab = true;
                document.addEventListener("visibilitychange", onVisible);
            }
            return;
        }
        if (running) {
            again = true;
            return;
        }
        running = true;
        try {
            await load();
        } catch {
            // a failed reload (expired session, server down) waits for the next message or poll
        } finally {
            running = false;
            if (again) {
                again = false;
                trigger();
            }
        }
    }

    function trigger() {
        if (cancelled) return;
        clearTimeout(timer);
        timer = setTimeout(run, delay);
    }

    trigger.cancel = () => {
        cancelled = true;
        clearTimeout(timer);
        document.removeEventListener("visibilitychange", onVisible);
    };
    return trigger;
}
