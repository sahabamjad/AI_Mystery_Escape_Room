/* link.js - talks to Python through the Streamlit component protocol.
   Every event has a number. Events stay in the outbox until Python confirms
   them, so nothing is lost when Streamlit merges two quick messages. */
"use strict";
const Link = {
  client: Math.random().toString(36).slice(2),
  nextId: 1, outbox: [], game: null, onView: null,

  post(type, extra) {
    window.parent.postMessage(Object.assign({ isStreamlitMessage: true, type }, extra), "*");
  },
  start(onView, height) {
    this.onView = onView;
    window.addEventListener("message", (e) => {
      if (e.data && e.data.type === "streamlit:render") this.receive(e.data.args);
    });
    this.post("streamlit:componentReady", { apiVersion: 1 });
    this.post("streamlit:setFrameHeight", { height });
  },
  receive(args) {
    const view = args.view;
    if (view.game !== this.game) { this.game = view.game; this.outbox = []; }
    else if (view.client === this.client) this.outbox = this.outbox.filter((e) => e.id > view.ack);
    this.onView(view, args.map, args.saves || []);
  },
  send(event) {
    event.id = this.nextId++;
    this.outbox.push(event);
    this.flush();
  },
  flush() {
    this.post("streamlit:setComponentValue", {
      dataType: "json",
      value: { game: this.game, client: this.client, events: this.outbox },
    });
  },
  get waiting() { return this.outbox.length > 0; },
};
