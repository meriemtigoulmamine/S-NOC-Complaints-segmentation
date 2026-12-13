// Global Event Bus for Real-Time Updates
// Simple pub/sub registry mapping event names to callback lists, used to
// notify decoupled UI parts (cards, badges, indicators) when data changes.
type EventCallback = (data?: any) => void;

class EventBus {
  // Map of event name -> registered callbacks.
  private events: Map<string, EventCallback[]> = new Map();

  // Subscribe a callback to an event; creates the entry on first use.
  on(event: string, callback: EventCallback) {
    if (!this.events.has(event)) {
      this.events.set(event, []);
    }
    this.events.get(event)!.push(callback);
  }

  // Unsubscribe a callback from an event (no-op if not subscribed).
  off(event: string, callback: EventCallback) {
    const callbacks = this.events.get(event);
    if (callbacks) {
      const index = callbacks.indexOf(callback);
      if (index > -1) callbacks.splice(index, 1);
    }
  }

  // Publish an event, calling every registered callback with the payload.
  emit(event: string, data?: any) {
    const callbacks = this.events.get(event);
    if (callbacks) {
      callbacks.forEach(cb => cb(data));
    }
  }

  // Subscribe a callback that auto-unsubscribes after its first invocation.
  once(event: string, callback: EventCallback) {
    const onceCallback = (data?: any) => {
      callback(data);
      this.off(event, onceCallback);
    };
    this.on(event, onceCallback);
  }
}

// Shared singleton instance used across the whole app.
export const eventBus = new EventBus();

// Event names
// Canonical names used by the bus; components emit/listen via these constants
// instead of raw strings to avoid typos.
export const RT_EVENTS = {
  ACCOUNT_LOCKED: 'account:locked',
  ACCOUNT_UNLOCKED: 'account:unlocked',
  PASSWORD_RESET: 'account:password_reset',
  OTP_UPDATED: 'account:otp_updated',
  VPN_CREATED: 'account:vpn_created',
  ACCOUNT_STATS_CHANGED: 'stats:accounts_changed',
  NOTIFICATION_NEW: 'notification:new',
  OPERATION_COMPLETED: 'operation:completed',
  KPI_REFRESH: 'kpi:refresh',
  SYSTEM_STATUS_REFRESH: 'system_status:refresh',
} as const;