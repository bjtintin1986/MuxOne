window.__ModuleLoader__.load({
  id: "dsh-muxone",
  factory: (require) => {
    const module = { exports: {} };
    const exports = module.exports;
    const React = require("react");
    const { createElement: h, useState, useEffect, useCallback } = React;

    const API = "/api/dsh-muxone";

    const FALLBACK = [
      { id: "trae", name: "TRAE", vendor: "字节 · trae.cn", icon: "TR", color: "#111827", connected: true, accounts: 1, connectedAccounts: 1, models: 28, modelsTotal: 28, enabled: true, rotation: "priority" },
      { id: "loomy", name: "Loomy", vendor: "讯飞", icon: "LO", color: "#2563eb", connected: true, accounts: 1, connectedAccounts: 1, models: 8, modelsTotal: 8, enabled: true, rotation: "priority" },
      { id: "minimax", name: "MiniMax Code", vendor: "MiniMax · minimax.cn", icon: "MM", color: "#ec4899", connected: true, accounts: 1, connectedAccounts: 1, models: 4, modelsTotal: 4, enabled: true, rotation: "priority" },
      { id: "scnet", name: "SCNet", vendor: "超算互联网", icon: "SC", color: "#0f766e", connected: false, accounts: 0, connectedAccounts: 0, models: 6, modelsTotal: 6, enabled: true, rotation: "round-robin" },
      { id: "dumate", name: "DuMate", vendor: "百度千帆 · 桌面端", icon: "DM", color: "#1d4ed8", connected: true, accounts: 1, connectedAccounts: 1, models: 1, modelsTotal: 1, enabled: true, rotation: "local" },
      { id: "teleagent", name: "TeleAgent", vendor: "中国电信 · TeleAgent", icon: "TA", color: "#0ea5e9", connected: true, accounts: 1, connectedAccounts: 1, models: 3, modelsTotal: 3, enabled: true, rotation: "local", local: true },
      { id: "freebuff", name: "Freebuff", vendor: "Codebuff · Freebuff", icon: "FB", color: "#f59e0b", connected: true, accounts: 1, connectedAccounts: 1, models: 6, modelsTotal: 6, enabled: true, rotation: "local", local: true },
    ];

    const CSS = `
.mxo_panel{position:relative;margin-top:20px;border:1px solid var(--dsw-alias-border-l1);border-radius:14px;background:radial-gradient(900px 300px at 5% 0%,rgba(56,189,248,.10),transparent 55%),radial-gradient(700px 240px at 100% 0%,rgba(139,92,246,.10),transparent 55%),var(--dsw-alias-bg-layer-1);padding:16px 18px 18px;display:flex;flex-direction:column;gap:14px;color:var(--dsw-alias-label-primary);box-sizing:border-box;box-shadow:0 18px 40px rgba(2,8,23,.14)}
.mxo_panel::before{content:"";position:absolute;inset:0 0 auto 0;height:1px;background:linear-gradient(90deg,transparent,#38bdf8,#8b5cf6,transparent);opacity:.9}
.mxo_head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.mxo_title{margin:0;font-size:16px;font-weight:600;color:var(--dsw-alias-label-primary);text-shadow:0 0 18px rgba(56,189,248,.18)}
.mxo_desc{margin:6px 0 0;font-size:12px;line-height:1.6;color:var(--dsw-alias-label-secondary)}
.mxo_btn{appearance:none;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary);padding:7px 12px;font-size:12px;cursor:pointer;white-space:nowrap;transition:border-color .15s,color .15s,background .15s}
.mxo_btn:hover{border-color:#38bdf8;color:var(--dsw-alias-label-primary)}
.mxo_btn:disabled{opacity:.5;cursor:default}
.mxo_btn.primary{background:linear-gradient(135deg,#38bdf8,#8b5cf6);color:#fff;border-color:transparent;font-weight:700}
.mxo_btn.danger{color:#fb7185}
.mxo_cards{display:flex;flex-direction:column;gap:12px}
.mxo_card{border:1px solid var(--dsw-alias-border-l1);border-radius:10px;padding:14px 16px;background:var(--dsw-alias-bg-layer-2);display:flex;flex-direction:column;gap:10px}
.mxo_card:hover{border-color:#38bdf8}
.mxo_row{display:flex;align-items:center;gap:12px;justify-content:space-between;flex-wrap:wrap}
.mxo_id{display:flex;align-items:center;gap:10px;min-width:180px}
.mxo_icon{width:34px;height:34px;border-radius:8px;display:flex;align-items:center;justify-content:center;color:#fff;font-size:12px;font-weight:700;letter-spacing:.5px}
.mxo_name{font-size:14px;font-weight:600;line-height:1.3}
.mxo_vendor{font-size:12px;color:var(--dsw-alias-label-secondary);margin-top:2px}
.mxo_state{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_dot{width:8px;height:8px;border-radius:50%;background:#9ca3af}
.mxo_dot.on{background:#22c55e}
.mxo_track{width:34px;height:20px;border-radius:999px;background:var(--dsw-alias-border-l2);position:relative;transition:background .15s;cursor:pointer;border:0;padding:0}
.mxo_track.on{background:#38bdf8}
.mxo_track:disabled{opacity:.45;cursor:default}
.mxo_knob{position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:#fff;transition:transform .15s}
.mxo_track.on .mxo_knob{transform:translateX(14px)}
.mxo_meta{display:flex;align-items:center;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_pill{display:inline-flex;align-items:center;gap:5px;border-radius:6px;padding:3px 8px;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary)}
.mxo_pill.on{background:rgba(52,211,153,.14);color:#34d399}
.mxo_footer{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
.mxo_hint{margin:0;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_err{margin:0;font-size:12px;color:#dc2626}
.mxo_loading{margin:0;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_manage{border-top:1px dashed var(--dsw-alias-border-l1);padding-top:10px;display:flex;flex-direction:column;gap:10px}
.mxo_accounts{display:flex;flex-direction:column;gap:8px}
.mxo_account{display:flex;align-items:center;justify-content:space-between;gap:10px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:8px 10px}
.mxo_account small{display:block;color:var(--dsw-alias-label-secondary);font-size:11px}
.mxo_form{display:flex;gap:8px;flex-wrap:wrap}
.mxo_input{flex:1;min-width:160px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:7px 9px;font:inherit;font-size:12px;background:var(--dsw-alias-bg-layer-2);color:inherit}
.mxo_login{border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:10px 12px;display:flex;flex-direction:column;gap:6px;background:var(--dsw-alias-bg-layer-2);font-size:12px;line-height:1.6}
.mxo_login a{color:#38bdf8;word-break:break-all}
.mxo_msg{font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_update{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:9px 12px;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_update.available{border-color:#38bdf8;background:rgba(56,189,248,.1);color:var(--dsw-alias-label-primary)}
.mxo_update .mxo_actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.mxo_actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.mxo_tabs{display:flex;gap:8px;border-bottom:1px solid var(--dsw-alias-border-l1);padding-bottom:8px}
.mxo_tab{appearance:none;border:0;background:transparent;color:var(--dsw-alias-label-secondary);padding:6px 12px;border-radius:8px;font-size:12px;cursor:pointer}
.mxo_tab:hover{color:#cfe3ff}
.mxo_tab.active{background:linear-gradient(135deg,#38bdf8,#8b5cf6);color:#06121f;font-weight:700}
.mxo_tab_body{display:flex;flex-direction:column;gap:14px}
.mxo_usage{display:flex;flex-direction:column;gap:12px}
.mxo_usage_top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.mxo_usage_top h3{margin:0;font-size:14px}
.mxo_usage_top p{margin:4px 0 0;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px}
.mxo_stat{border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:10px 12px;background:var(--dsw-alias-bg-layer-2)}
.mxo_stat small{display:block;font-size:11px;color:var(--dsw-alias-label-secondary)}
.mxo_stat strong{display:block;font-size:18px;margin-top:3px}
.mxo_usage_rows{display:flex;flex-direction:column;gap:8px}
.mxo_usage_row{display:flex;justify-content:space-between;align-items:center;gap:10px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:8px 10px;font-size:12px}
.mxo_usage_row small{color:var(--dsw-alias-label-secondary)}
.mxo_usage_row .mxo_numbers{display:flex;gap:14px;flex-wrap:wrap;justify-content:flex-end}
.mxo_chart{display:flex;align-items:stretch;gap:4px;height:120px;padding:6px 0 0;border-bottom:1px solid var(--dsw-alias-border-l1)}
.mxo_bar_wrap{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:4px;min-width:0}
.mxo_bar{width:100%;background:#2563eb;border-radius:4px 4px 0 0;min-height:3px}
.mxo_bar_wrap small{font-size:10px;color:var(--dsw-alias-label-secondary);white-space:nowrap;transform:scale(.9)}
.mxo_quota{display:flex;flex-direction:column;gap:14px}
.mxo_quota_card{border:1px solid var(--dsw-alias-border-l1);border-radius:10px;padding:14px 16px;background:var(--dsw-alias-bg-layer-2);display:flex;flex-direction:column;gap:10px}
.mxo_quota_head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.mxo_quota_head small,.mxo_quota_record small{display:block;margin-top:2px}
.mxo_quota_remain{font-size:26px;font-weight:700;line-height:1.1}
.mxo_progress{height:8px;border-radius:999px;background:var(--dsw-alias-border-l1);overflow:hidden}
.mxo_progress > div{height:100%;border-radius:999px;background:linear-gradient(90deg,#22d3ee,#8b5cf6)}
.mxo_quota_small{display:flex;justify-content:space-between;gap:10px;font-size:12px;color:var(--dsw-alias-label-secondary);flex-wrap:wrap}
.mxo_quota_records{display:flex;flex-direction:column;gap:8px}
.mxo_quota_record{display:flex;justify-content:space-between;gap:10px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:8px 10px;font-size:12px}
.mxo_quota_record small{color:var(--dsw-alias-label-secondary)}
.mxo_dash{background:var(--dsw-alias-bg-layer-2);border:1px solid var(--dsw-alias-border-l1);border-radius:14px;padding:16px;display:flex;flex-direction:column;gap:14px;color:var(--dsw-alias-label-primary);box-shadow:inset 0 1px 0 rgba(255,255,255,.05)}
.mxo_dash_head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.mxo_dash_title{font-size:16px;font-weight:650;color:var(--dsw-alias-label-primary)}
.mxo_dash_sub{font-size:12px;color:var(--dsw-alias-label-secondary);margin-top:4px}
.mxo_dash .mxo_btn{background:var(--dsw-alias-bg-layer-1);border-color:var(--dsw-alias-border-l1);color:var(--dsw-alias-label-primary)}
.mxo_dash_stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.mxo_dash_card{background:var(--dsw-alias-bg-layer-1);border:1px solid var(--dsw-alias-border-l1);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:8px;min-height:112px}
.mxo_dash_card .label{font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_dash_card .value{font-size:24px;font-weight:700;color:var(--dsw-alias-label-primary);line-height:1.1}
.mxo_dash_card .meta{font-size:11px;color:var(--dsw-alias-label-secondary)}
.mxo_dash_grid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:12px}
.mxo_dash_chart{background:var(--dsw-alias-bg-layer-1);border:1px solid var(--dsw-alias-border-l1);border-radius:12px;padding:12px 14px;min-width:0}
.mxo_dash_chart h4{margin:0 0 10px;font-size:13px;color:var(--dsw-alias-label-primary);font-weight:600}
.mxo_rank{display:flex;flex-direction:column;gap:10px}
.mxo_rank_row{display:flex;align-items:center;gap:10px;font-size:12px}
.mxo_rank_label{width:120px;flex:0 0 120px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--dsw-alias-label-primary)}
.mxo_rank_bar{flex:1;height:16px;border-radius:6px;background:var(--dsw-alias-border-l1);overflow:hidden;min-width:30px}
.mxo_rank_fill{height:100%;border-radius:6px;background:linear-gradient(90deg,#8b5cf6,#22d3ee)}
.mxo_rank_value{width:74px;flex:0 0 74px;text-align:right;color:var(--dsw-alias-label-primary)}
.mxo_logs{width:100%;border-collapse:collapse;font-size:12px;color:var(--dsw-alias-label-primary)}
.mxo_logs th{text-align:left;font-weight:500;color:var(--dsw-alias-label-secondary);padding:6px 8px;border-bottom:1px solid var(--dsw-alias-border-l1)}
.mxo_logs td{padding:6px 8px;border-bottom:1px solid var(--dsw-alias-border-l1);white-space:nowrap}
.mxo_logs .ok{color:#34d399}
.mxo_logs .fail{color:#f87171}
@media (max-width: 760px){.mxo_dash_stats{grid-template-columns:repeat(2,minmax(0,1fr))}.mxo_dash_grid{grid-template-columns:1fr}}
.mxo_ch_count{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:13px;color:var(--dsw-alias-label-secondary);margin:0 2px 2px}
.mxo_ch_list{display:flex;flex-direction:column;gap:14px}
.mxo_ch_card{position:relative;border:1px solid var(--dsw-alias-border-l1);border-left:3px solid #94a3b8;border-radius:10px;background:var(--dsw-alias-bg-layer-1);padding:16px 18px 12px;display:flex;flex-direction:column;gap:12px;box-shadow:0 1px 2px rgba(15,23,42,.04)}
.mxo_ch_card:hover{border-color:var(--dsw-alias-border-l2)}
.mxo_ch_top{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.mxo_ch_ident{display:flex;align-items:center;gap:10px;min-width:0}
.mxo_ch_logo{width:40px;height:40px;border-radius:8px;display:flex;align-items:center;justify-content:center;color:#fff;font-size:14px;font-weight:750;letter-spacing:.5px;flex:0 0 40px;box-shadow:0 6px 16px rgba(15,23,42,.14)}
.mxo_ch_name{font-size:15px;font-weight:700;line-height:1.2;color:var(--dsw-alias-label-primary)}
.mxo_ch_vendor{font-size:12px;color:var(--dsw-alias-label-secondary);margin-top:3px}
.mxo_ch_right{display:flex;align-items:center;gap:10px;flex-wrap:wrap;justify-content:flex-end;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_ch_conn{display:inline-flex;align-items:center;gap:6px;white-space:nowrap}
.mxo_ch_conn.on{color:var(--dsw-alias-label-primary)}
.mxo_ch_conn .mxo_dot{width:8px;height:8px}
.mxo_ch_toggle_label{white-space:nowrap;color:var(--dsw-alias-label-secondary)}
.mxo_ch_link{appearance:none;border:0;background:transparent;color:var(--dsw-alias-label-secondary);font-size:12px;cursor:pointer;padding:0;font-family:inherit}
.mxo_ch_link:hover{color:var(--dsw-alias-label-primary)}
.mxo_ch_body{margin-left:50px;display:flex;flex-direction:column;gap:10px;min-width:0}
.mxo_ch_tagline{font-size:12px;color:var(--dsw-alias-label-secondary);line-height:1.5}
.mxo_ch_stats{display:flex;align-items:center;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_ch_stats strong{font-weight:600;color:var(--dsw-alias-label-primary)}
.mxo_ch_balance_btn{appearance:none;border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary);border-radius:6px;padding:4px 10px;font-size:12px;line-height:1.4;cursor:pointer;font-family:inherit}
.mxo_ch_balance_btn:hover{border-color:#93c5fd}
.mxo_ch_foot{display:flex;justify-content:space-between;align-items:center;gap:10px;font-size:11px}
.mxo_ch_id{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--dsw-alias-label-secondary);opacity:.8}
.mxo_ch_toolbar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding-top:2px}
.mxo_ch_tbtn{appearance:none;border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary);border-radius:6px;padding:5px 12px;font-size:12px;line-height:1.4;cursor:pointer;font-family:inherit}
.mxo_ch_tbtn:hover:not(:disabled){border-color:#93c5fd}
.mxo_ch_tbtn:disabled{opacity:.45;cursor:default}
.mxo_ch_dd{font-size:12px;color:var(--dsw-alias-label-secondary);padding:5px 4px;white-space:nowrap}
.mxo_ch_accounts{display:flex;flex-direction:column;gap:8px}
.mxo_ch_account{border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:10px 12px;display:flex;flex-direction:column;gap:8px;background:var(--dsw-alias-bg-layer-1)}
.mxo_ch_acc_row{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.mxo_ch_acc_main{display:flex;align-items:center;gap:10px;flex-wrap:wrap;min-width:0}
.mxo_ch_acc_name{font-size:13px;font-weight:600;color:var(--dsw-alias-label-primary)}
.mxo_ch_acc_status{font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_ch_rem{display:inline-flex;align-items:center;border-radius:999px;padding:2px 9px;background:rgba(34,197,94,.12);color:#16a34a;font-size:11px;white-space:nowrap}
.mxo_ch_acc_actions{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
.mxo_ch_abtn{appearance:none;border:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary);border-radius:6px;padding:4px 10px;font-size:12px;line-height:1.4;cursor:pointer;white-space:nowrap;font-family:inherit}
.mxo_ch_abtn:hover:not(:disabled){border-color:#93c5fd}
.mxo_ch_abtn:disabled{opacity:.4;cursor:default}
.mxo_ch_abtn.danger{color:#ef4444}
.mxo_ch_addbox{padding:12px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;background:var(--dsw-alias-bg-layer-2);display:flex;flex-direction:column;gap:10px}
.mxo_ch_msg{font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_ch_muted{font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_ch_ddbtn{appearance:none;border:0;background:transparent;cursor:pointer;font-family:inherit}
.mxo_ch_ddbtn:hover{color:var(--dsw-alias-label-primary)}
.mxo_ch_models{display:flex;flex-direction:column;gap:4px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;background:var(--dsw-alias-bg-layer-2);padding:6px;max-height:220px;overflow:auto}
.mxo_ch_model{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:6px 8px;border-radius:6px;font-size:12px}
.mxo_ch_model:hover{background:var(--dsw-alias-bg-layer-1)}
.mxo_ch_model_name{color:var(--dsw-alias-label-primary);font-weight:500;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mxo_ch_model_id{color:var(--dsw-alias-label-secondary);font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mxo_quota_card{cursor:pointer}
.mxo_quota_head{gap:12px;align-items:flex-start}
.mxo_quota_chev{font-size:12px;color:var(--dsw-alias-label-secondary);margin-left:6px;flex:0 0 auto}
.mxo_quota_details{margin-top:10px;display:flex;flex-direction:column;gap:8px;cursor:default}
.mxo_quota_section{font-size:12px;color:var(--dsw-alias-label-secondary);margin-top:2px}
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
      useEffect(() => { void load(); }, [load]);
      return { data, error, load };
    }

    async function apiJson(path, options) {
      const response = await fetch(API + path, options);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.error || `HTTP ${response.status}`);
      return payload;
    }

    function ChannelManage({ channel, balance, onChanged, onRefreshBalances }) {
      const [accounts, setAccounts] = useState(null);
      const [token, setToken] = useState("");
      const [name, setName] = useState("");
      const [busy, setBusy] = useState("");
      const [msg, setMsg] = useState("");
      const [login, setLogin] = useState(null);
      const [showAdd, setShowAdd] = useState(false);
      const [showModels, setShowModels] = useState(false);
      const [models, setModels] = useState(null);

      const loadAccounts = useCallback(async () => {
        try {
          const payload = await apiJson(`/accounts?provider=${encodeURIComponent(channel.id)}`, { headers: { accept: "application/json" } });
          setAccounts(payload.accounts || []);
        } catch (err) {
          setMsg(`读取账号失败：${err.message}`);
        }
      }, [channel.id]);

      useEffect(() => { void loadAccounts(); }, [loadAccounts]);

      useEffect(() => {
        if (!login) return undefined;
        let cancelled = false;
        const timer = setInterval(async () => {
          try {
            const payload = await apiJson(`/login/status?provider=${encodeURIComponent(channel.id)}`, { headers: { accept: "application/json" } });
            if (cancelled) return;
            if (payload.state === "done") {
              setLogin(null);
              setMsg(channel.id === "dumate" ? "登录成功，已保存 DuMate 浏览器会话" : "登录成功，账号已加入");
              await loadAccounts();
              await onChanged();
              window.dispatchEvent(new Event("muxone-quota"));
            } else if (payload.state === "error") {
              setLogin(null);
              setMsg(payload.error || "登录失败");
            }
          } catch (err) {
            if (!cancelled) setMsg(`检查登录状态失败：${err.message}`);
          }
        }, 2500);
        return () => {
          cancelled = true;
          clearInterval(timer);
        };
      }, [login, channel.id, loadAccounts, onChanged]);

      const addAccount = async () => {
        if (!token.trim()) { setMsg("请先粘贴 Key / token"); return; }
        setBusy("add");
        setMsg("");
        try {
          await apiJson("/accounts", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ provider: channel.id, action: "add", token: token.trim(), name: name.trim() }),
          });
          setToken("");
          setName("");
          await loadAccounts();
          await onChanged();
          setShowAdd(false);
          setMsg("已添加账号");
        } catch (err) {
          setMsg(`添加失败：${err.message}`);
        } finally {
          setBusy("");
        }
      };

      const removeAccount = async (id) => {
        if (!window.confirm("确定删除这个账号吗？")) return;
        setBusy("remove:" + id);
        try {
          await apiJson("/accounts", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ provider: channel.id, action: "remove", id }),
          });
          await loadAccounts();
          await onChanged();
        } catch (err) {
          setMsg(`删除失败：${err.message}`);
        } finally {
          setBusy("");
        }
      };

      const toggleAccount = async (id) => {
        setBusy("toggle:" + id);
        try {
          await apiJson("/accounts", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ provider: channel.id, action: "toggle", id }),
          });
          await loadAccounts();
          await onChanged();
        } catch (err) {
          setMsg(`切换失败：${err.message}`);
        } finally {
          setBusy("");
        }
      };

      const moveAccount = async (id, direction) => {
        setBusy("move:" + id);
        try {
          await apiJson("/accounts", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ provider: channel.id, action: "move", id, direction }),
          });
          await loadAccounts();
          await onChanged();
        } catch (err) {
          setMsg(`移动失败：${err.message}`);
        } finally {
          setBusy("");
        }
      };

      const testAccount = async () => {
        setBusy("test");
        setMsg("");
        try {
          const payload = await apiJson("/balances", { headers: { accept: "application/json" } });
          const provider = (payload.providers || []).find((item) => item.id === channel.id);
          setMsg(provider && provider.ok !== false ? "账号测试完成：余额接口正常" : "账号测试失败：余额接口异常");
          if (onRefreshBalances) await onRefreshBalances();
        } catch (err) {
          setMsg(`账号测试失败：${err.message}`);
        } finally {
          setBusy("");
        }
      };

      const startLogin = async () => {
        setBusy("login");
        setMsg("");
        try {
          const payload = await apiJson("/login/start", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ provider: channel.id }),
          });
          setLogin(payload);
          const target = payload.verificationUri || payload.loginUrl;
          if (target) window.open(target, "_blank", "noopener,noreferrer");
        } catch (err) {
          setMsg(`发起登录失败：${err.message}`);
        } finally {
          setBusy("");
        }
      };

      const claimAll = async () => {
        setBusy("claim");
        setMsg("");
        try {
          const payload = await apiJson("/channels/claim", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ provider: channel.id }),
          });
          const parts = [];
          if (payload.claimed) parts.push(`领取 ${payload.claimed} 个`);
          if (payload.already) parts.push(`已领 ${payload.already} 个`);
          if (payload.failed) parts.push(`失败 ${payload.failed} 个`);
          const first = (payload.results || []).find((row) => row.message);
          setMsg(`一键领取完成${parts.length ? "：" + parts.join("，") : ""}${first ? "。" + first.message : ""}`);
          if (onRefreshBalances) await onRefreshBalances();
        } catch (err) {
          setMsg(`领取失败：${err.message}`);
        } finally {
          setBusy("");
        }
      };

      const refreshLogin = async () => {
        try {
          const payload = await apiJson(`/login/status?provider=${encodeURIComponent(channel.id)}`, { headers: { accept: "application/json" } });
          if (payload.state === "done") {
            setLogin(null);
            await loadAccounts();
            await onChanged();
            setMsg(channel.id === "dumate" ? "登录成功，已保存 DuMate 浏览器会话" : "登录成功，账号已加入");
          } else if (payload.state === "error") {
            setMsg(payload.error || "登录失败");
          } else {
            setMsg(payload.state === "pending" ? "尚未授权，请先完成授权" : "");
          }
        } catch (err) {
          setMsg(`检查登录状态失败：${err.message}`);
        }
      };

      const loadModels = async () => {
        setShowModels((value) => !value);
        if (models) return;
        try {
          const payload = await apiJson(`/channels/models?provider=${encodeURIComponent(channel.id)}`, { headers: { accept: "application/json" } });
          setModels(payload.models || []);
        } catch (err) {
          setMsg(`读取模型失败：${err.message}`);
        }
      };

      const refreshLocalStatus = async () => {
        setBusy("refresh");
        setMsg("");
        try {
          if (onChanged) await onChanged();
          if (onRefreshBalances) await onRefreshBalances();
          setMsg("已刷新 DuMate 本机状态");
        } catch (err) {
          setMsg("刷新状态失败：" + err.message);
        } finally {
          setBusy("");
        }
      };

      if (channel.local) {
        return h("div", { className: "mxo_ch_manage", style: { marginLeft: "50px" } },
          h("div", { className: "mxo_ch_toolbar" },
            h("span", { className: "mxo_ch_dd" }, "本地 sidecar · 自动读取本机登录态"),
            h("button", { type: "button", className: "mxo_ch_tbtn", disabled: !!busy, onClick: () => { void loadModels(); } }, showModels ? "▾ 模型" : "▸ 模型"),
          ),
          h("p", { className: "mxo_hint" }, "由本机 sidecar 提供，无需填写 token；请先确认对应 sidecar 已启动。"),
          showModels ? h("div", { className: "mxo_ch_models" },
            models === null
              ? h("p", { className: "mxo_ch_muted" }, "读取模型列表中…")
              : models.length === 0
                ? h("p", { className: "mxo_ch_muted" }, "没有可用模型。" )
                : models.map((model) => h("div", { className: "mxo_ch_model", key: model.id },
                    h("span", { className: "mxo_ch_model_name" }, model.name || model.id),
                    h("span", { className: "mxo_ch_model_id" }, model.id),
                  )),
          ) : null,
        );
      }

      if (channel.id === "dumate") {
        const dumateLogging = login && login.state === "waiting";
        return h("div", { className: "mxo_ch_manage", style: { marginLeft: "50px" } },
          h("div", { className: "mxo_ch_toolbar" },
            h("span", { className: "mxo_ch_dd" }, "百度千帆 DuMate · 本机 / 浏览器登录"),
            h("button", { type: "button", className: "mxo_ch_tbtn", disabled: busy === "login" || dumateLogging, onClick: () => { void startLogin(); } }, busy === "login" || dumateLogging ? "浏览器登录中…" : "浏览器登录"),
            h("button", { type: "button", className: "mxo_ch_tbtn", disabled: !!busy, onClick: () => { void claimAll(); } }, busy === "claim" ? "领取中…" : "每日领取"),
            h("button", { type: "button", className: "mxo_ch_tbtn", disabled: !!busy, onClick: () => { void loadModels(); } }, showModels ? "▾ 模型" : "▸ 模型"),
            h("button", { type: "button", className: "mxo_ch_tbtn", disabled: busy === "refresh", onClick: () => { void refreshLocalStatus(); } }, busy === "refresh" ? "刷新中…" : "刷新状态"),
          ),
          showModels ? h("div", { className: "mxo_ch_models" },
            models === null
              ? h("p", { className: "mxo_ch_muted" }, "读取模型列表中…")
              : models.length === 0
                ? h("p", { className: "mxo_ch_muted" }, "没有可用模型。")
                : models.map((model) => h("div", { className: "mxo_ch_model", key: model.id },
                    h("span", { className: "mxo_ch_model_name" }, model.name || model.id),
                    h("span", { className: "mxo_ch_model_id" }, model.id),
                  )),
          ) : null,
          login ? h("div", { className: "mxo_login" },
            h("div", null, "已在独立浏览器中打开百度登录页。"),
            h("div", { className: "mxo_hint" }, login.error || "完成百度账号登录后会自动校验并保存会话。"),
          ) : null,
          h("p", { className: "mxo_hint" }, channel.connected ? "已连接 DuMate：本机桌面端或浏览器会话可用，可直接使用 DuMate (MuxOne) 分组中的模型。" : "未检测到登录：可点击「浏览器登录」在独立浏览器中登录百度账号，无需安装 DuMate 桌面端。"),
          msg ? h("p", { className: "mxo_ch_msg" }, msg) : null,
        );
      }

      const balanceByAccount = new Map((balance?.accounts || []).map((item) => [item.id, item]));
      const short = (value) => {
        const number = Number(value || 0);
        if (number >= 1e9) return `${(number / 1e9).toFixed(2)}B`;
        if (number >= 1e6) return `${(number / 1e6).toFixed(2)}M`;
        if (number >= 1e3) return `${(number / 1e3).toFixed(1)}K`;
        return number.toLocaleString("zh-CN", { maximumFractionDigits: 2 });
      };
      const full = (value) => Number(value || 0).toLocaleString("zh-CN", { maximumFractionDigits: 2 });
      const unitLabel = (unit) => (unit === "Token" ? "Token" : "积分");
      const accountList = accounts === null
        ? h("p", { className: "mxo_ch_muted" }, "读取账号中…")
        : accounts.length === 0
          ? h("p", { className: "mxo_ch_muted" }, "还没有账号。")
          : h("div", { className: "mxo_ch_accounts" },
              accounts.map((account, index) => {
                const paused = account.enabled === false;
                const usedAt = Number(account.lastUsedAt || 0);
                const days = usedAt > 0 ? Math.max(0, Math.floor((Date.now() - usedAt) / 86400000)) : null;
                const last = days === null ? "从未使用" : days === 0 ? "刚刚" : `${days} 天前`;
                const perAccount = balanceByAccount.get(account.id);
                const hasRemain = perAccount ? perAccount.ok !== false : balance && balance.ok !== false;
                const remain = perAccount && perAccount.ok !== false ? Number(perAccount.remain || 0) : Number(balance?.remain || 0);
                const unit = perAccount?.unit || balance?.unit || "";
                return h("div", { className: "mxo_ch_account", key: account.id },
                  h("div", { className: "mxo_ch_acc_row" },
                    h("div", { className: "mxo_ch_acc_main" },
                      h("span", { className: "mxo_ch_acc_name" }, account.name || account.id),
                      h("span", { className: "mxo_ch_acc_status" }, `${paused ? "已停用" : "已启用"} · ${last}`),
                      hasRemain ? h("span", { className: "mxo_ch_rem" }, `剩余${unitLabel(unit)} ${short(remain)}`) : null,
                    ),
                    h("div", { className: "mxo_ch_acc_actions" },
                      h("button", { type: "button", className: "mxo_ch_abtn", disabled: !!busy || index === 0, onClick: () => moveAccount(account.id, "up") }, "上移"),
                      h("button", { type: "button", className: "mxo_ch_abtn", disabled: !!busy || index === accounts.length - 1, onClick: () => moveAccount(account.id, "down") }, "下移"),
                      h("button", { type: "button", className: "mxo_ch_abtn", disabled: !!busy, onClick: testAccount }, "测试"),
                      h("button", { type: "button", className: "mxo_ch_abtn", disabled: true, title: "当前渠道暂不支持续期" }, "续期"),
                      h("button", { type: "button", className: "mxo_ch_abtn", disabled: !!busy, onClick: () => toggleAccount(account.id) }, paused ? "启用" : "停用"),
                      h("button", { type: "button", className: "mxo_ch_abtn danger", disabled: !!busy, onClick: () => removeAccount(account.id) }, "移除"),
                    ),
                  ),
                );
              }),
            );

      const addBox = showAdd ? h("div", { className: "mxo_ch_addbox" },
        channel.id === "minimax" ? h("div", { className: "mxo_ch_toolbar" },
          h("button", { type: "button", className: "mxo_ch_tbtn", disabled: busy === "login", onClick: startLogin }, busy === "login" ? "生成中…" : "打开浏览器登录"),
          login ? h("button", { type: "button", className: "mxo_ch_tbtn", onClick: refreshLogin }, "检查登录状态") : null,
        ) : null,
        channel.id === "scnet" ? h("div", { className: "mxo_ch_toolbar" },
          h("button", { type: "button", className: "mxo_ch_tbtn", disabled: busy === "login", onClick: startLogin }, busy === "login" ? "打开中…" : "打开浏览器登录"),
        ) : null,
        login ? h("div", { className: "mxo_login" },
          h("div", null, "验证码：", h("strong", null, login.userCode)),
          h("div", null, "打开链接登录：", h("a", { href: login.verificationUri, target: "_blank", rel: "noreferrer" }, login.verificationUri)),
          h("div", { className: "mxo_hint" }, "授权完成后点击「检查登录状态」。"),
        ) : null,
      ) : null;

      return h("div", { className: "mxo_ch_manage", style: { marginLeft: "50px" } },
        h("div", { className: "mxo_ch_toolbar" },
          h("button", { type: "button", className: "mxo_ch_tbtn", disabled: busy === "login" || (login && login.state === "waiting"), onClick: () => { void startLogin(); } }, busy === "login" || (login && login.state === "waiting") ? "浏览器登录中…" : "添加账号"),
          h("button", { type: "button", className: "mxo_ch_tbtn", disabled: true, title: "当前渠道暂不支持续期" }, "续期"),
          h("button", { type: "button", className: "mxo_ch_tbtn", disabled: busy === "refresh", onClick: async () => {
            setBusy("refresh");
            setMsg("");
            try { if (onRefreshBalances) await onRefreshBalances(); setMsg("余额已刷新"); }
            catch (err) { setMsg(`刷新余额失败：${err.message}`); }
            finally { setBusy(""); }
          } }, busy === "refresh" ? "刷新中…" : "刷新余额"),
          h("button", { type: "button", className: "mxo_ch_tbtn", disabled: !!busy || !["minimax", "trae", "scnet", "loomy"].includes(channel.id), title: ["minimax", "trae", "scnet", "loomy"].includes(channel.id) ? "一键领取当前渠道所有账号的每日奖励" : "当前渠道暂不支持一键领取", onClick: () => { void claimAll(); } }, busy === "claim" ? "领取中…" : "一键领取"),
          h("span", { className: "mxo_ch_dd" }, `▾ 账号 (${accounts ? accounts.length : 0})`),
          h("button", { type: "button", className: "mxo_ch_dd mxo_ch_ddbtn", onClick: () => { void loadModels(); } }, showModels ? "▾ 模型" : "▸ 模型"),
        ),
        showModels ? h("div", { className: "mxo_ch_models" },
          models === null
            ? h("p", { className: "mxo_ch_muted" }, "读取模型列表中…")
            : models.length === 0
              ? h("p", { className: "mxo_ch_muted" }, "没有可用模型。")
              : models.map((model) => h("div", { className: "mxo_ch_model", key: model.id },
                  h("span", { className: "mxo_ch_model_name" }, model.name || model.id),
                  h("span", { className: "mxo_ch_model_id" }, model.id),
                )),
        ) : null,
        login ? h("div", { className: "mxo_login" },
          login.userCode ? h("div", null, "验证码：", h("strong", null, login.userCode)) : null,
          (login.verificationUri || login.loginUrl) ? h("div", null, "打开链接登录：", h("a", { href: login.verificationUri || login.loginUrl, target: "_blank", rel: "noreferrer" }, login.verificationUri || login.loginUrl)) : null,
          h("div", { className: "mxo_hint" }, login.message || "浏览器已打开，完成登录后会自动保存账号。"),
        ) : null,
        msg ? h("p", { className: "mxo_ch_msg" }, msg) : null,
        accountList,
      );
    }

    function ScnetQuota() {
      const [quota, setQuota] = useState(null);
      const load = useCallback(async () => {
        try {
          setQuota(await apiJson("/quota?provider=scnet", { headers: { accept: "application/json" } }));
        } catch (err) {
          setQuota({ ok: false, error: err.message });
        }
      }, []);
      useEffect(() => {
        void load();
        const onRefresh = () => void load();
        window.addEventListener("muxone-quota", onRefresh);
        return () => window.removeEventListener("muxone-quota", onRefresh);
      }, [load]);
      const fmt = (n) => {
        const v = Number(n) || 0;
        if (v >= 1e9) return `${(v / 1e9).toFixed(2)}B`;
        if (v >= 1e6) return `${(v / 1e6).toFixed(2)}M`;
        if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K`;
        return String(v);
      };
      if (!quota) return h("span", { className: "mxo_hint" }, "免费额度读取中…");
      if (!quota.ok) return h("span", { className: "mxo_hint" }, `免费额度：${quota.error}`);
      return h("span", { className: "mxo_hint" }, `免费额度：${fmt(quota.remain)} / ${fmt(quota.total)}`);
    }

    function ChannelCard({ channel, balance, onToggle, onChanged, onRefreshBalances, onHide }) {
      const [expanded, setExpanded] = useState(false);
      const [fullBalance, setFullBalance] = useState(false);
      const enabled = channel.enabled !== false;
      const models = channel.models ?? 0;
      const total = channel.modelsTotal ?? models;
      const accounts = channel.accounts ?? 0;
      const connectedAccounts = channel.connectedAccounts ?? 0;
      const remain = Number(balance?.remain || 0);
      const unit = balance?.unit || "";
      const unitLabel = unit === "Token" ? "额度" : "积分";
      const hasBalance = balance && balance.ok !== false;
      const short = (value) => {
        const number = Number(value || 0);
        if (number >= 1e9) return `${(number / 1e9).toFixed(2)}B`;
        if (number >= 1e6) return `${(number / 1e6).toFixed(2)}M`;
        if (number >= 1e3) return `${(number / 1e3).toFixed(1)}K`;
        return number.toLocaleString("zh-CN", { maximumFractionDigits: 2 });
      };
      return h(
        "div",
        { className: "mxo_ch_card", style: { borderLeftColor: channel.color || "#64748b" } },
        h("div", { className: "mxo_ch_top" },
          h("div", { className: "mxo_ch_ident" },
            h("div", { className: "mxo_ch_logo", style: { background: channel.color || "#64748b" } }, channel.icon || "MX"),
            h("div", null,
              h("div", { className: "mxo_ch_name" }, channel.name || channel.id),
              h("div", { className: "mxo_ch_vendor" }, channel.vendor || channel.id),
            ),
          ),
          h("div", { className: "mxo_ch_right" },
            h("span", { className: `mxo_ch_conn${channel.connected ? " on" : ""}` },
              h("span", { className: `mxo_dot${channel.connected ? " on" : ""}` }),
              channel.connected ? "已连接" : "未连接",
            ),
            h("button", {
              type: "button",
              className: `mxo_track${enabled ? " on" : ""}`,
              disabled: channel.busy,
              title: enabled ? "点击停用该渠道" : "点击启用该渠道",
              onClick: () => onToggle(channel),
            }, h("span", { className: "mxo_knob" })),
            h("span", { className: "mxo_ch_toggle_label" }, "启用该渠道"),
            h("button", { type: "button", className: "mxo_ch_link", onClick: () => onHide && onHide(channel.id) }, "隐藏"),
          ),
        ),
        h("div", { className: "mxo_ch_body" },
          channel.tagline ? h("div", { className: "mxo_ch_tagline" }, channel.tagline) : null,
          h("div", { className: "mxo_ch_stats" },
            h("span", null, "账号 ", h("strong", null, `${connectedAccounts}/${accounts}`)),
            h("span", null, "模型 ", h("strong", null, `${models}/${total}`)),
            hasBalance ? h("span", null, `剩余${unitLabel} `, h("strong", null, fullBalance ? remain.toLocaleString("zh-CN", { maximumFractionDigits: 2 }) : short(remain))) : null,
            hasBalance && Number(balance.total) > 0 ? h("span", null, `总计${unitLabel} `, h("strong", null, fullBalance ? Number(balance.total).toLocaleString("zh-CN", { maximumFractionDigits: 2 }) : short(balance.total))) : null,
            hasBalance && Number(balance.used) > 0 ? h("span", null, `已用${unitLabel} `, h("strong", null, fullBalance ? Number(balance.used).toLocaleString("zh-CN", { maximumFractionDigits: 2 }) : short(balance.used))) : null,
            h("button", { type: "button", className: "mxo_ch_balance_btn", onClick: () => setFullBalance((value) => !value) }, fullBalance ? "收起余额" : "显示完整余额"),
          ),
          h("div", { className: "mxo_ch_foot" },
            h("span", { className: "mxo_ch_id" }, channel.id),
            h("button", { type: "button", className: "mxo_ch_link", onClick: () => setExpanded((value) => !value) }, expanded ? "收起" : "管理"),
          ),
        ),
        expanded ? h(ChannelManage, { channel, balance, onChanged, onRefreshBalances }) : null,
      );
    }

    function useUsage(active) {
      const [usage, setUsage] = useState(null);
      const [error, setError] = useState("");
      const [loading, setLoading] = useState(false);
      const reload = useCallback(async () => {
        setLoading(true);
        try {
          const payload = await apiJson("/usage", { headers: { accept: "application/json" } });
          setUsage(payload);
          setError("");
        } catch (err) {
          setError(err.message);
        } finally {
          setLoading(false);
        }
      }, []);
      useEffect(() => {
        if (!active) return undefined;
        void reload();
        const timer = setInterval(() => { void reload(); }, 5000);
        return () => clearInterval(timer);
      }, [active, reload]);
      return { usage, error, loading, reload };
    }

    function useQuota(active) {
      const [quota, setQuota] = useState(null);
      const [error, setError] = useState("");
      const [loading, setLoading] = useState(false);
      const reload = useCallback(async () => {
        setLoading(true);
        try {
          const payload = await apiJson("/balances", { headers: { accept: "application/json" } });
          setQuota(payload);
          setError("");
        } catch (err) {
          setError(err.message);
        } finally {
          setLoading(false);
        }
      }, []);
      useEffect(() => {
        if (!active) return undefined;
        void reload();
        const timer = setInterval(() => { void reload(); }, 30000);
        return () => clearInterval(timer);
      }, [active, reload]);
      return { quota, error, loading, reload };
    }

    function QuotaCard({ provider }) {
      const [expanded, setExpanded] = useState(false);
      const accounts = provider.accounts || [];
      const records = provider.records || [];
      const ok = provider.ok !== false;
      const remain = Number(provider.remain) || 0;
      const total = Number(provider.total) || 0;
      const used = Number(provider.used) || Math.max(0, total - remain);
      const pct = total > 0 ? Math.max(0, Math.min(100, (remain / total) * 100)) : 0;
      const suffix = provider.unit === "Token" ? " Token" : " 积分";
      const short = (value) => {
        const number = Number(value || 0);
        const abs = Math.abs(number);
        if (abs >= 1000000000) return `${(number / 1000000000).toFixed(2)}B`;
        if (abs >= 1000000) return `${(number / 1000000).toFixed(2)}M`;
        if (abs >= 1000) return `${(number / 1000).toFixed(1)}K`;
        return number.toLocaleString("zh-CN", { maximumFractionDigits: 2 });
      };
      const meta = ok
        ? (accounts.length ? `${accounts.length} 个账号` : (records.length ? `${records.length} 条额度` : (provider.id === "scnet" ? "SCNet 免费额度" : "暂无账号")))
        : (provider.error || "读取失败");
      const toggle = () => setExpanded((value) => !value);
      return h("div", { className: "mxo_quota_card" },
        h("div", {
          className: "mxo_quota_head",
          role: "button",
          tabIndex: 0,
          onClick: toggle,
          onKeyDown: (event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              toggle();
            }
          },
        },
          h("div", { style: { display: "flex", alignItems: "center", gap: "8px", minWidth: 0 } },
            h("div", null,
              h("b", { className: "mxo_name" }, provider.name),
              h("small", { className: "mxo_hint", style: { display: "block" } }, meta),
            ),
            h("span", { className: "mxo_quota_chev" }, expanded ? "▾" : "▸"),
          ),
          ok ? h("div", { style: { textAlign: "right", flex: "0 0 auto" } },
            h("div", { className: "mxo_quota_remain" }, `${short(remain)}${suffix}`),
            total > 0 ? h("small", { className: "mxo_hint" }, `总计 ${short(total)}${suffix}`) : null,
          ) : null,
        ),
        ok && total > 0 ? h("div", { className: "mxo_progress" }, h("div", { style: { width: `${pct}%` } })) : null,
        ok && total > 0 ? h("div", { className: "mxo_quota_small" }, h("span", null, `已用 ${short(used)}${suffix}`), h("span", null, `可用 ${short(remain)}${suffix}`)) : null,
        expanded ? h("div", { className: "mxo_quota_details" },
          accounts.length ? h(React.Fragment, null,
            h("div", { className: "mxo_quota_section" }, "账号"),
            accounts.map((account) => h("div", { key: account.id, className: "mxo_quota_record" },
              h("div", null,
                h("b", null, account.name),
                account.ok
                  ? h("small", null, `剩余 ${short(account.remain)}${account.unit === "积分" ? " 积分" : " Token"}`)
                  : h("small", { className: "mxo_err" }, account.error || "读取失败"),
              ),
              account.ok && Number(account.total) > 0
                ? h("div", { className: "mxo_numbers" }, h("span", null, `${short(account.remain)} / ${short(account.total)}`))
                : null,
            )),
          ) : null,
          records.length ? h(React.Fragment, null,
            h("div", { className: "mxo_quota_section" }, "额度明细"),
            records.map((record, index) => h("div", { key: `${record.model}-${index}`, className: "mxo_quota_record" },
              h("div", null,
                h("b", null, record.model),
                record.expireTime ? h("small", null, `到期 ${record.expireTime}`) : null,
              ),
              h("div", { className: "mxo_numbers" }, h("span", null, `剩余 ${short(record.remain)} / ${short(record.total)}`)),
            )),
          ) : null,
          !accounts.length && !records.length ? h("p", { className: "mxo_hint" }, "暂无明细") : null,
        ) : null,
      );
    }

    function QuotaView({ quota, error, loading, onRefresh }) {
      if (error) return h("div", { className: "mxo_quota" }, h("p", { className: "mxo_err" }, `读取额度失败：${error}`), h("button", { type: "button", className: "mxo_btn", onClick: onRefresh }, "重试"));
      if (!quota) return h("div", { className: "mxo_quota" }, h("p", { className: "mxo_loading" }, "加载额度中心…"));
      const providers = quota.providers || [];
      return h("div", { className: "mxo_quota" },
        h("div", { className: "mxo_usage_top" },
          h("div", null,
            h("h3", null, "额度中心"),
            h("p", null, "TRAE、Loomy、MiniMax Code 与 SCNet 的账号余额/免费额度。点击卡片展开明细。"),
          ),
          h("button", { type: "button", className: "mxo_btn", disabled: loading, onClick: onRefresh }, loading ? "刷新中…" : "刷新"),
        ),
        providers.map((provider) => h(QuotaCard, { key: provider.id, provider })),
        h("p", { className: "mxo_hint" }, "余额来自各平台账号，可能有延迟；Token 单位为 SCNet 免费额度。"),
      );
    }

    function UsageView({ usage, error, loading, onRefresh }) {
      const num = (value) => Number(value || 0).toLocaleString("zh-CN");
      const tokenNum = (value) => {
        const n = Number(value || 0);
        if (Math.abs(n) >= 1000000000) return `${(n / 1000000000).toFixed(2)}B`;
        if (Math.abs(n) >= 1000000) return `${(n / 1000000).toFixed(2)}M`;
        if (Math.abs(n) >= 1000) return `${(n / 1000).toFixed(1)}K`;
        return n.toLocaleString("zh-CN");
      };
      const totals = usage?.totals || {};
      const today = usage?.today || {};
      const models = usage?.models || [];
      const daily = usage?.daily || [];
      const recent = usage?.recent || [];
      const sparkline = (values, color) => {
        const vals = (values && values.length ? values : [0, 0]).map((value) => Number(value) || 0);
        const max = Math.max(1, ...vals);
        const width = 76;
        const height = 28;
        const points = vals.map((value, index) => `${(index / Math.max(1, vals.length - 1)) * width},${height - 2 - (value / max) * (height - 4)}`).join(" ");
        return h("svg", { width, height, viewBox: `0 0 ${width} ${height}`, "aria-hidden": "true" },
          h("polyline", { points, fill: "none", stroke: color, strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" }),
        );
      };
      const card = (label, value, spark, meta) => h("div", { className: "mxo_dash_card" },
        h("span", { className: "label" }, label),
        h("span", { className: "value" }, value),
        h("div", { style: { display: "flex", alignItems: "flex-end", justifyContent: "space-between", gap: "8px", marginTop: "auto" } },
          spark,
          h("span", { className: "meta" }, meta),
        ),
      );
      const tokenChart = (days) => {
        if (!days.length) return h("p", { className: "mxo_hint" }, "暂无每日数据");
        const width = 640;
        const height = 200;
        const left = 42;
        const right = 12;
        const top = 14;
        const bottom = 28;
        const max = Math.max(1, ...days.map((day) => Number(day.totalTokens) || 0));
        const x = (index) => left + (index / Math.max(1, days.length - 1)) * (width - left - right);
        const y = (value) => height - bottom - (value / max) * (height - top - bottom);
        const points = days.map((day, index) => [x(index), y(Number(day.totalTokens) || 0)]);
        const grid = [0, 0.25, 0.5, 0.75, 1].map((frac) => {
          const yy = height - bottom - frac * (height - top - bottom);
          return h("g", { key: frac },
            h("line", { x1: left, x2: width - right, y1: yy, y2: yy, stroke: "rgba(148,163,184,.3)", strokeDasharray: "3 4", strokeWidth: 1 }),
            h("text", { x: left - 6, y: yy + 3, fill: "#94a3b8", fontSize: 10, textAnchor: "end" }, Math.round(max * frac).toLocaleString("zh-CN")),
          );
        });
        return h("svg", { viewBox: `0 0 ${width} ${height}`, style: { width: "100%", height: "auto", display: "block" } },
          h("defs", null, h("linearGradient", { id: "mxoAreaGradient", x1: "0", y1: "0", x2: "0", y2: "1" },
            h("stop", { offset: "0%", stopColor: "#8b5cf6", stopOpacity: "0.55" }),
            h("stop", { offset: "100%", stopColor: "#22d3ee", stopOpacity: "0" }),
          )),
          grid,
          h("polygon", {
            points: `${left},${height - bottom} ${points.map((point) => point.join(",")).join(" ")} ${width - right},${height - bottom}`,
            fill: "url(#mxoAreaGradient)",
          }),
          h("polyline", {
            points: points.map((point) => point.join(",")).join(" "),
            fill: "none",
            stroke: "#9f7aea",
            strokeWidth: 2.5,
            strokeLinecap: "round",
            strokeLinejoin: "round",
          }),
          points.map(([px, py], index) => h("g", { key: days[index].date },
            h("circle", { cx: px, cy: py, r: 3, fill: "#0b1220", stroke: "#22d3ee", strokeWidth: 2 }),
            h("text", { x: px, y: height - 8, fill: "#94a3b8", fontSize: 10, textAnchor: "middle" }, String(days[index].date).slice(5)),
          )),
        );
      };
      const trend = daily.slice(-7);
      const ranking = models.slice(0, 6);
      const maxTokens = Math.max(1, ...ranking.map((item) => Number(item.totalTokens) || 0));
      const rankingView = ranking.length
        ? h("div", { className: "mxo_rank" }, ranking.map((item) => h("div", { key: item.model, className: "mxo_rank_row" },
            h("span", { className: "mxo_rank_label", title: item.model }, item.model),
            h("div", { className: "mxo_rank_bar" }, h("div", { className: "mxo_rank_fill", style: { width: `${Math.max(4, Math.round(((Number(item.totalTokens) || 0) / maxTokens) * 100))}%` } })),
            h("span", { className: "mxo_rank_value" }, tokenNum(item.totalTokens)),
          )))
        : h("p", { className: "mxo_hint" }, "暂无模型用量");
      const logs = recent.length
        ? h("div", { style: { overflowX: "auto" } },
            h("table", { className: "mxo_logs" },
              h("thead", null, h("tr", null, ["时间", "模型", "输入 token", "输出 token", "延迟", "状态"].map((label) => h("th", { key: label }, label)))),
              h("tbody", null, recent.slice(0, 8).map((item, index) => h("tr", { key: `${item.time}-${index}` },
                h("td", null, new Date(item.time).toLocaleTimeString("zh-CN", { hour12: false })),
                h("td", null, item.model),
                h("td", null, tokenNum(item.promptTokens)),
                h("td", null, tokenNum(item.completionTokens)),
                h("td", null, item.latencyMs ? `${item.latencyMs}ms` : "-"),
                h("td", { className: item.success ? "ok" : "fail" }, item.success ? "成功" : `失败 ${item.status}`),
              ))),
            ),
          )
        : h("p", { className: "mxo_hint" }, "暂无请求记录");
      if (error) return h("div", { className: "mxo_dash" }, h("p", { className: "mxo_err" }, `读取用量失败：${error}`), h("button", { type: "button", className: "mxo_btn", onClick: onRefresh }, "重试"));
      if (!usage) return h("div", { className: "mxo_dash" }, h("p", { className: "mxo_loading" }, "加载数据看板…"));
      const successRate = totals.requests ? `${((totals.success / totals.requests) * 100).toFixed(1)}%` : "0.0%";
      return h("div", { className: "mxo_dash" },
        h("div", { className: "mxo_dash_head" },
          h("div", null,
            h("div", { className: "mxo_dash_title" }, "数据看板"),
            h("div", { className: "mxo_dash_sub" }, "请求与 Token 统计 · 每次 /v1/chat/completions 自动记录"),
          ),
          h("button", { type: "button", className: "mxo_btn", disabled: loading, onClick: onRefresh }, loading ? "刷新中…" : "刷新"),
        ),
        h("div", { className: "mxo_dash_stats" },
          card("Token 用量 · 24h", tokenNum(today.totalTokens), sparkline(trend.map((day) => day.totalTokens), "#8b5cf6"), `总 Tokens ${tokenNum(totals.totalTokens)}`),
          card("请求总数", num(totals.requests), sparkline(trend.map((day) => day.requests), "#22d3ee"), `今日 ${num(today.requests)}`),
          card("活跃模型数", num(models.length), sparkline(trend.map((day) => day.requests), "#a78bfa"), "按模型统计"),
          card("成功率", successRate, sparkline(trend.map((day) => (day.requests ? day.success / day.requests : 0)), "#34d399"), `失败 ${num(totals.errors)}`),
        ),
        h("div", { className: "mxo_dash_grid" },
          h("div", { className: "mxo_dash_chart" }, h("h4", null, "每日 Token 消耗趋势"), tokenChart(trend)),
          h("div", { className: "mxo_dash_chart" }, h("h4", null, "模型 Token 使用排行"), rankingView),
        ),
        h("div", { className: "mxo_dash_chart" }, h("h4", null, "最近请求日志"), logs),
      );
    }

    function MuxOnePanel() {
      const { data, error, load } = useChannels();
      const [saving, setSaving] = useState("");
      const [update, setUpdate] = useState(null);
      const [updateBusy, setUpdateBusy] = useState(false);
      const [updateMsg, setUpdateMsg] = useState("");
      const [applying, setApplying] = useState(false);
      const [tab, setTab] = useState("channels");
      const [hidden, setHidden] = useState(() => {
        try {
          const raw = window.localStorage.getItem("muxone-hidden-channels");
          return raw ? JSON.parse(raw) : [];
        } catch {
          return [];
        }
      });
      const usageState = useUsage(tab === "dashboard");
      const quotaState = useQuota(tab === "quota" || tab === "channels");

      const checkUpdate = useCallback(async () => {
        setUpdateBusy(true);
        try {
          const payload = await apiJson("/update/check", { headers: { accept: "application/json" } });
          setUpdate(payload);
        } catch (err) {
          setUpdate({ ok: false, error: err.message });
        } finally {
          setUpdateBusy(false);
        }
      }, []);

      useEffect(() => { void checkUpdate(); }, [checkUpdate]);

      const applyUpdate = async () => {
        if (!update || !update.latest) return;
        setApplying(true);
        setUpdateMsg("");
        try {
          const resp = await fetch(`${API}/update/apply`, {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({}),
          });
          const payload = await resp.json().catch(() => ({}));
          if (!resp.ok || payload.ok === false) throw new Error(payload.error || `HTTP ${resp.status}`);
          setUpdateMsg(`已更新到 ${payload.updated || update.latest}，MuxOne 正在重启…`);
        } catch (err) {
          setUpdateMsg(`更新请求已发送，MuxOne 正在重启（${err.message}）`);
        } finally {
          setApplying(false);
        }
      };

      const toggle = async (channel) => {
        const next = !(channel.enabled !== false);
        setSaving(channel.id);
        try {
          await apiJson("/settings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ provider: channel.id, enabled: next }) });
          await load();
        } catch (err) {
          window.alert(`切换渠道失败：${err.message}`);
        } finally {
          setSaving("");
        }
      };

      const channels = (data || FALLBACK).map((item) => ({ ...item, busy: saving === item.id }));
      const balances = quotaState.quota?.providers || [];
      const balanceFor = (id) => balances.find((item) => item.id === id);
      const visibleChannels = channels.filter((channel) => !hidden.includes(channel.id));
      const toggleHidden = (id) => {
        setHidden((prev) => {
          const next = prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id];
          try {
            window.localStorage.setItem("muxone-hidden-channels", JSON.stringify(next));
          } catch {}
          return next;
        });
      };

      return h("div", { className: "mxo_panel", "aria-label": "MuxOne Model Hub" },
        h("div", { className: "mxo_head" },
          h("div", null,
            h("h2", { className: "mxo_title" }, "MuxOne Model Hub"),
            h("p", { className: "mxo_desc" }, "五个渠道各自独立分组：TRAE (MuxOne)、Loomy (MuxOne)、MiniMax Code (MuxOne)、曙光 (MuxOne)、DuMate (MuxOne)。每个渠道独立启停、独立账号池；DuMate 自动读取本机桌面端登录。"),
          ),
          h("div", { className: "mxo_actions" },
            h("button", { type: "button", className: "mxo_btn", disabled: updateBusy, onClick: () => { void checkUpdate(); } }, updateBusy ? "检查中…" : "检查更新"),
            h("button", { type: "button", className: "mxo_btn", onClick: () => { void load(); void quotaState.reload(); window.dispatchEvent(new Event("muxone-quota")); } }, "刷新"),
          ),
        ),
        updateMsg
          ? h("div", { className: "mxo_update" }, updateMsg)
          : update && update.ok && update.updateAvailable
            ? h("div", { className: "mxo_update available" },
                h("span", null, `发现新版本 ${update.latest}（当前 ${update.current || "1.0.0"}）`),
                h("div", { className: "mxo_actions" },
                  h("button", { type: "button", className: "mxo_btn primary", disabled: applying, onClick: applyUpdate }, applying ? "正在更新…" : "立即更新"),
                ),
              )
            : update && update.ok
              ? h("div", { className: "mxo_update" },
                  h("span", null, `已是最新版本 ${update.current || "1.0.0"} · 每 6 小时自动检查更新`),
                )
              : update && update.error
                ? h("div", { className: "mxo_update" }, `更新检查失败：${update.error}`)
                : null,
        h("div", { className: "mxo_tabs" },
          h("button", { type: "button", className: `mxo_tab${tab === "channels" ? " active" : ""}`, onClick: () => setTab("channels") }, "渠道"),
          h("button", { type: "button", className: `mxo_tab${tab === "dashboard" ? " active" : ""}`, onClick: () => setTab("dashboard") }, "数据看板"),
          h("button", { type: "button", className: `mxo_tab${tab === "quota" ? " active" : ""}`, onClick: () => setTab("quota") }, "额度中心"),
        ),
        tab === "channels"
          ? h("div", { className: "mxo_tab_body" },
              error ? h("p", { className: "mxo_err" }, `读取 MuxOne 状态失败：${error}`) : null,
              !data && !error ? h("p", { className: "mxo_loading" }, "加载中…") : null,
              h("div", { className: "mxo_ch_count" },
                h("span", null, `${visibleChannels.length} / ${channels.length} 个渠道`),
                hidden.length ? h("button", { type: "button", className: "mxo_ch_link", onClick: () => { setHidden([]); try { window.localStorage.removeItem("muxone-hidden-channels"); } catch {} } }, `显示已隐藏渠道 (${hidden.length})`) : null,
              ),
              h("div", { className: "mxo_ch_list" },
                visibleChannels.map((channel) => h(ChannelCard, {
                  key: channel.id,
                  channel,
                  balance: balanceFor(channel.id),
                  onToggle: toggle,
                  onChanged: load,
                  onRefreshBalances: quotaState.reload,
                  onHide: toggleHidden,
                })),
              ),
            )
          : tab === "dashboard"
            ? h(UsageView, { ...usageState, onRefresh: usageState.reload })
            : h(QuotaView, { ...quotaState, onRefresh: quotaState.reload }),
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
