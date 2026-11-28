"use client";

import { isServerEvent, type ClientEvent, type ServerEvent } from "../contract";
import type { ConnectionState } from "./store";

const PING_MS = 15_000;
const BACKOFF_START_MS = 500;
const BACKOFF_MAX_MS = 8_000;

export interface RideSocketHandlers {
  onEvent: (event: ServerEvent) => void;
  onState: (state: ConnectionState) => void;
}

/**
 * The ride WebSocket. Keeps itself alive with pings and reconnects with exponential backoff
 * (0.5 s, 1 s, 2 s … 8 s). Messages sent while disconnected are queued and flushed on reconnect,
 * so a location update or a turn in a dead zone isn't lost.
 */
export class RideSocket {
  private ws: WebSocket | null = null;
  private backoff = BACKOFF_START_MS;
  private pingTimer: number | null = null;
  private retryTimer: number | null = null;
  private closedByUs = false;
  private outbox: string[] = [];

  constructor(
    private readonly url: string,
    private readonly handlers: RideSocketHandlers,
  ) {}

  connect(): void {
    this.closedByUs = false;
    this.handlers.onState("connecting");
    let ws: WebSocket;
    try {
      ws = new WebSocket(this.url);
    } catch {
      this.scheduleReconnect();
      return;
    }
    this.ws = ws;

    ws.onopen = () => {
      this.backoff = BACKOFF_START_MS;
      this.handlers.onState("open");
      const pending = this.outbox;
      this.outbox = [];
      pending.forEach((m) => ws.send(m));
      this.pingTimer = window.setInterval(() => this.send({ type: "ping" }), PING_MS);
    };

    ws.onmessage = (msg) => {
      if (typeof msg.data !== "string") return;
      let parsed: unknown;
      try {
        parsed = JSON.parse(msg.data);
      } catch {
        return;
      }
      if (isServerEvent(parsed)) this.handlers.onEvent(parsed);
    };

    ws.onclose = () => {
      this.stopPing();
      this.ws = null;
      if (this.closedByUs) {
        this.handlers.onState("closed");
        return;
      }
      this.scheduleReconnect();
    };

    ws.onerror = () => {
      // onclose follows; reconnection happens there.
    };
  }

  send(event: ClientEvent): void {
    const data = JSON.stringify(event);
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(data);
    else if (event.type !== "ping") this.outbox.push(data);
  }

  close(): void {
    this.closedByUs = true;
    if (this.retryTimer !== null) window.clearTimeout(this.retryTimer);
    this.stopPing();
    this.ws?.close();
    this.ws = null;
    this.outbox = [];
    this.handlers.onState("closed");
  }

  private scheduleReconnect() {
    this.handlers.onState("connecting");
    const delay = this.backoff;
    this.backoff = Math.min(this.backoff * 2, BACKOFF_MAX_MS);
    this.retryTimer = window.setTimeout(() => this.connect(), delay);
  }

  private stopPing() {
    if (this.pingTimer !== null) window.clearInterval(this.pingTimer);
    this.pingTimer = null;
  }
}
