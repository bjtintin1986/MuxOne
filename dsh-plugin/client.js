window.__ModuleLoader__.load({
  id: "dsh-muxone",
  factory: (require) => {
    const module = { exports: {} };
    const exports = module.exports;
    const React = require("react");
    const { createElement: h, useState, useEffect, useCallback } = React;

    const API = "/api/dsh-muxone";
    const GATEWAY = "http://127.0.0.1:8792";

    const FALLBACK = [
      { id: "trae", name: "TRAE", vendor: "字节 · trae.cn", icon: "TR", color: "#111827", connected: true, accounts: 1, connectedAccounts: 1, models: 28, modelsTotal: 28, enabled: true, rotation: "priority" },
      { id: "loomy", name: "Loomy", vendor: "讯飞", icon: "LO", color: "#2563eb", connected: true, accounts: 1, connectedAccounts: 1, models: 8, modelsTotal: 8, enabled: true, rotation: "priority" },
      { id: "minimax", name: "MiniMax Code", vendor: "MiniMax · minimax.cn", icon: "MM", color: "#ec4899", connected: true, accounts: 1, connectedAccounts: 1, models: 4, modelsTotal: 4, enabled: true, rotation: "priority" },
      { id: "scnet", name: "SCNet", vendor: "超算互联网", icon: "SC", color: "#0f766e", connected: false, accounts: 0, connectedAccounts: 0, models: 0, modelsTotal: 0, enabled: true, rotation: "round-robin" },
    ];

    const CSS = `
.mxo_panel{margin-top:20px;border:1px solid var(--dsw-alias-border-l1);border-radius:12px;background:var(--dsw-alias-bg-layer-1);padding:16px 18px 18px;display:flex;flex-direction:column;gap:14px;color:var(--dsw-alias-label-primary);box-sizing:border-box}
.mxo_head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.mxo_title{margin:0;font-size:16px;font-weight:600}
.mxo_desc{margin:6px 0 0;font-size:12px;line-height:1.6;color:var(--dsw-alias-label-secondary)}
.mxo_btn{appearance:none;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;background:var(--dsw-alias-bg-layer-2);color:inherit;padding:7px 12px;font-size:12px;cursor:pointer;white-space:nowrap}
.mxo_btn:hover{border-color:var(--dsw-alias-border-l2)}
.mxo_btn:disabled{opacity:.5;cursor:default}
.mxo_cards{display:flex;flex-direction:column;gap:12px}
.mxo_card{border:1px solid var(--dsw-alias-border-l1);border-radius:10px;padding:14px 16px;background:var(--dsw-alias-bg-layer-1);display:flex;flex-direction:column;gap:10px}
.mxo_row{display:flex;align-items:center;gap:12px;justify-content:space-between;flex-wrap:wrap}
.mxo_id{display:flex;align-items:center;gap:10px;min-width:180px}
.mxo_icon{width:34px;height:34px;border-radius:8px;display:flex;align-items:center;justify-content:center;color:#fff;font-size:12px;font-weight:700;letter-spacing:.5px}
.mxo_name{font-size:14px;font-weight:600;line-height:1.3}
.mxo_vendor{font-size:12px;color:var(--dsw-alias-label-secondary);margin-top:2px}
.mxo_state{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_dot{width:8px;height:8px;border-radius:50%;background:#9ca3af}
.mxo_dot.on{background:#22c55e}
.mxo_switch{display:inline-flex;align-items:center;gap:8px;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_track{width:34px;height:20px;border-radius:999px;background:#d1d5db;position:relative;transition:background .15s;cursor:pointer;border:0;padding:0}
.mxo_track.on{background:#111827}
.mxo_track:disabled{opacity:.45;cursor:default}
.mxo_knob{position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:#fff;transition:transform .15s}
.mxo_track.on .mxo_knob{transform:translateX(14px)}
.mxo_meta{display:flex;align-items:center;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_pill{display:inline-flex;align-items:center;gap:5px;border-radius:6px;padding:3px 8px;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary)}
.mxo_pill.on{background:rgba(34,197,94,.12);color:#16a34a}
.mxo_footer{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
.mxo_hint{margin:0;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_err{margin:0;font-size:12px;color:#dc2626}
.mxo_loading{margin:0;font-size:12px;color:var(--dsw-alias-label-secondary)}
`;

    function useChannels() {
      const [data, setData] = useState(null);
      const [error, setError] = useState("");
      const load = useCallback(async () => {
        try {
          const response = await fetch(`${API}/channels`, { headers: { accept: "application/json" } });
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          const payload = await response.json();
          if (Array.isArray(payload.channels)) setData(payload.channels);
          else throw new Error("响应中没有 channels");
          setError("");
        } catch (err) {
          setError(String(err?.message || err));
        }
      }, []);
      useEffect(() => {
        void load();
      }, [load]);
      return { data, error, load };
    }

    function ChannelCard({ channel, onToggle }) {
      const enabled = channel.enabled !== false;
      const isScnet = channel.id === "scnet";
      const models = channel.models ?? 0;
      const total = channel.modelsTotal ?? models;
      const accounts = channel.accounts ?? 0;
      const connectedAccounts = channel.connectedAccounts ?? 0;
      return h(
        "div",
        { className: "mxo_card", style: { borderLeft: `3px solid ${channel.color || "#64748b"}` } },
        h(
          "div",
          { className: "mxo_row" },
          h(
            "div",
            { className: "mxo_id" },
            h("div", { className: "mxo_icon", style: { background: channel.color || "#64748b" } }, channel.icon || "MX"),
            h(
              "div",
              null,
              h("div", { className: "mxo_name" }, channel.name || channel.id),
              h("div", { className: "mxo_vendor" }, channel.vendor || channel.id),
            ),
          ),
          h(
            "div",
            { className: "mxo_state" },
            h("span", { className: `mxo_dot${channel.connected ? " on" : ""}` }),
            channel.connected ? "已连接" : "未连接",
            !isScnet
              ? h(
                  "button",
                  {
                    type: "button",
                    className: `mxo_track${enabled ? " on" : ""}`,
                    disabled: channel.busy,
                    title: enabled ? "点击停用该渠道" : "点击启用该渠道",
                    onClick: () => onToggle(channel),
                  },
                  h("span", { className: "mxo_knob" }),
                )
              : null,
          ),
        ),
        h(
          "div",
          { className: "mxo_meta" },
          h("span", null, `账号 ${connectedAccounts}/${accounts}`),
          h("span", null, `模型 ${models}/${total}`),
          h("span", { className: `mxo_pill${channel.connected ? " on" : ""}` }, channel.rotation || "priority"),
          h("span", null, channel.tagline || ""),
        ),
        h(
          "div",
          { className: "mxo_footer" },
          h("p", { className: "mxo_hint" }, channel.loginHint || ""),
          h(
            "button",
            {
              type: "button",
              className: "mxo_btn",
              onClick: () => window.open(`${GATEWAY}/`, "_blank", "noopener,noreferrer"),
            },
            "管理",
          ),
        ),
      );
    }

    function MuxOnePanel() {
      const { data, error, load } = useChannels();
      const [saving, setSaving] = useState("");

      const toggle = async (channel) => {
        if (channel.id === "scnet") return;
        const next = !(channel.enabled !== false);
        setSaving(channel.id);
        try {
          const response = await fetch(`${API}/settings`, {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ provider: channel.id, enabled: next }),
          });
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          await load();
        } catch (err) {
          setSaving("");
          window.alert(`切换渠道失败：${err?.message || err}`);
          return;
        }
        setSaving("");
      };

      const channels = (data || FALLBACK).map((item) => ({ ...item, busy: saving === item.id }));

      return h(
        "div",
        { className: "mxo_panel", "aria-label": "MuxOne Model Hub" },
        h(
          "div",
          { className: "mxo_head" },
          h(
            "div",
            null,
            h("h2", { className: "mxo_title" }, "MuxOne Model Hub"),
            h(
              "p",
              { className: "mxo_desc" },
              "四个渠道各自独立分组：TRAE (MuxOne)、Loomy (MuxOne)、MiniMax Code (MuxOne)、曙光 (MuxOne)。每个渠道独立启停、独立账号池。",
            ),
          ),
          h(
            "div",
            { style: { display: "flex", gap: "8px", flexWrap: "wrap" } },
            h("button", { type: "button", className: "mxo_btn", onClick: () => void load() }, "刷新"),
            h(
              "button",
              { type: "button", className: "mxo_btn", onClick: () => window.open(`${GATEWAY}/`, "_blank", "noopener,noreferrer") },
              "打开控制台",
            ),
          ),
        ),
        error ? h("p", { className: "mxo_err" }, `读取 MuxOne 状态失败：${error}`) : null,
        !data && !error ? h("p", { className: "mxo_loading" }, "加载中…") : null,
        h(
          "div",
          { className: "mxo_cards" },
          channels.map((channel) => h(ChannelCard, { key: channel.id, channel, onToggle: toggle })),
        ),
        h("p", { className: "mxo_hint" }, "账号登录与 API Key 管理请点击卡片右下角「管理」打开 MuxOne 控制台。"),
      );
    }

    function apply(ctx) {
      ctx.effect(() => {
        const style = document.createElement("style");
        style.setAttribute("data-plugin", "dsh-muxone");
        style.textContent = CSS;
        document.head.appendChild(style);
        return () => style.remove();
      }, "dsh-muxone: styles");

      ctx.slots.inject("settings.models.footer", () =>
        ctx.slots.register(
          { name: "settings.models.footer", id: "dsh-muxone-models", order: 12, label: () => "MuxOne Model Hub" },
          () => h(MuxOnePanel),
        ),
      );

      ctx.slots.inject("settings.section", () =>
        ctx.slots.register(
          { name: "settings.section", id: "muxone", order: 45, label: () => "MuxOne Model Hub" },
          () => h(MuxOnePanel),
        ),
      );
    }

    exports.apply = apply;
    exports.inject = ["slots"];
    exports.name = "dsh-muxone";

    return module.exports;
  },
});
