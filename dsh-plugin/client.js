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
    ];

    const CSS = `
.mxo_panel{margin-top:20px;border:1px solid var(--dsw-alias-border-l1);border-radius:12px;background:var(--dsw-alias-bg-layer-1);padding:16px 18px 18px;display:flex;flex-direction:column;gap:14px;color:var(--dsw-alias-label-primary);box-sizing:border-box}
.mxo_head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.mxo_title{margin:0;font-size:16px;font-weight:600}
.mxo_desc{margin:6px 0 0;font-size:12px;line-height:1.6;color:var(--dsw-alias-label-secondary)}
.mxo_btn{appearance:none;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;background:var(--dsw-alias-bg-layer-2);color:inherit;padding:7px 12px;font-size:12px;cursor:pointer;white-space:nowrap}
.mxo_btn:hover{border-color:var(--dsw-alias-border-l2)}
.mxo_btn:disabled{opacity:.5;cursor:default}
.mxo_btn.primary{background:#111827;color:#fff;border-color:#111827}
.mxo_btn.danger{color:#dc2626}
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
.mxo_manage{border-top:1px dashed var(--dsw-alias-border-l1);padding-top:10px;display:flex;flex-direction:column;gap:10px}
.mxo_accounts{display:flex;flex-direction:column;gap:8px}
.mxo_account{display:flex;align-items:center;justify-content:space-between;gap:10px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:8px 10px}
.mxo_account small{display:block;color:var(--dsw-alias-label-secondary);font-size:11px}
.mxo_form{display:flex;gap:8px;flex-wrap:wrap}
.mxo_input{flex:1;min-width:160px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:7px 9px;font:inherit;font-size:12px;background:var(--dsw-alias-bg-layer-2);color:inherit}
.mxo_login{border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:10px 12px;display:flex;flex-direction:column;gap:6px;background:var(--dsw-alias-bg-layer-2);font-size:12px;line-height:1.6}
.mxo_login a{color:#2563eb;word-break:break-all}
.mxo_msg{font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_update{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;padding:9px 12px;font-size:12px;color:var(--dsw-alias-label-secondary)}
.mxo_update.available{border-color:#f59e0b;background:rgba(245,158,11,.08);color:var(--dsw-alias-label-primary)}
.mxo_update .mxo_actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.mxo_actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.mxo_tabs{display:flex;gap:8px;border-bottom:1px solid var(--dsw-alias-border-l1);padding-bottom:8px}
.mxo_tab{appearance:none;border:0;background:transparent;color:var(--dsw-alias-label-secondary);padding:6px 12px;border-radius:8px;font-size:12px;cursor:pointer}
.mxo_tab.active{background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary);font-weight:600}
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

    function AccountsPanel({ channel, onChanged }) {
      const [accounts, setAccounts] = useState(null);
      const [token, setToken] = useState("");
      const [name, setName] = useState("");
      const [busy, setBusy] = useState("");
      const [msg, setMsg] = useState("");
      const [login, setLogin] = useState(null);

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
              setMsg("登录成功，账号已加入");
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
          if (payload.verificationUri) window.open(payload.verificationUri, "_blank", "noopener,noreferrer");
        } catch (err) {
          setMsg(`发起登录失败：${err.message}`);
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
            setMsg("登录成功，账号已加入");
          } else if (payload.state === "error") {
            setMsg(payload.error || "登录失败");
          } else {
            setMsg(payload.state === "pending" ? "尚未授权，请先完成授权" : "");
          }
        } catch (err) {
          setMsg(`检查登录状态失败：${err.message}`);
        }
      };

      const list = accounts === null ? h("p", { className: "mxo_loading" }, "读取账号中…") : accounts.length === 0 ? h("p", { className: "mxo_hint" }, "还没有账号。") : h("div", { className: "mxo_accounts" },
        accounts.map((a) => h("div", { className: "mxo_account", key: a.id },
          h("div", null,
            h("strong", null, a.name || a.id),
            h("small", null, a.apiKey || a.tokenPreview || a.id),
          ),
          h("div", { style: { display: "flex", gap: "6px" } },
            h("button", { type: "button", className: "mxo_btn", disabled: !!busy, onClick: () => toggleAccount(a.id) }, a.enabled === false ? "启用" : "停用"),
            h("button", { type: "button", className: "mxo_btn danger", disabled: !!busy, onClick: () => removeAccount(a.id) }, "删除"),
          ),
        )),
      );

      return h("div", { className: "mxo_manage" },
        list,
        channel.id === "minimax" ? h(React.Fragment, null,
          h("div", { className: "mxo_form" },
            h("button", { type: "button", className: "mxo_btn primary", disabled: busy === "login", onClick: startLogin }, busy === "login" ? "生成中…" : "打开浏览器登录"),
            login ? h("button", { type: "button", className: "mxo_btn", onClick: refreshLogin }, "检查登录状态") : null,
          ),
          login ? h("div", { className: "mxo_login" },
            h("div", null, "验证码：", h("strong", null, login.userCode)),
            h("div", null, "打开链接登录：", h("a", { href: login.verificationUri, target: "_blank", rel: "noreferrer" }, login.verificationUri)),
            h("div", { className: "mxo_hint" }, "授权完成后点击「检查登录状态」。"),
          ) : null,
        ) : null,
        channel.id === "scnet" ? h(React.Fragment, null,
          h("div", { className: "mxo_form" },
            h("button", { type: "button", className: "mxo_btn primary", disabled: busy === "login", onClick: startLogin }, busy === "login" ? "打开中…" : "打开浏览器登录"),
          ),
          login ? h("div", { className: "mxo_login" }, "浏览器已打开，请在窗口里完成 SCNet 登录；登录成功后会自动添加账号。") : null,
          h("p", { className: "mxo_hint" }, "如果浏览器登录不可用，也可以直接粘贴 SCNet API Key。"),
        ) : null,
        h("div", { className: "mxo_form" },
          h("input", { className: "mxo_input", placeholder: channel.id === "scnet" ? "粘贴 SCNet API Key" : "粘贴 access token", value: token, onChange: (e) => setToken(e.target.value), autoComplete: "off" }),
          h("input", { className: "mxo_input", placeholder: "账号名称（可选）", value: name, onChange: (e) => setName(e.target.value) }),
          h("button", { type: "button", className: "mxo_btn primary", disabled: busy === "add", onClick: addAccount }, busy === "add" ? "保存中…" : "保存账号"),
        ),
        msg ? h("p", { className: "mxo_msg" }, msg) : null,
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

    function ChannelCard({ channel, onToggle, onChanged }) {
      const [expanded, setExpanded] = useState(false);
      const enabled = channel.enabled !== false;
      const isScnet = channel.id === "scnet";
      const models = channel.models ?? 0;
      const total = channel.modelsTotal ?? models;
      const accounts = channel.accounts ?? 0;
      const connectedAccounts = channel.connectedAccounts ?? 0;
      return h(
        "div",
        { className: "mxo_card", style: { borderLeft: `3px solid ${channel.color || "#64748b"}` } },
        h("div", { className: "mxo_row" },
          h("div", { className: "mxo_id" },
            h("div", { className: "mxo_icon", style: { background: channel.color || "#64748b" } }, channel.icon || "MX"),
            h("div", null,
              h("div", { className: "mxo_name" }, channel.name || channel.id),
              h("div", { className: "mxo_vendor" }, channel.vendor || channel.id),
            ),
          ),
          h("div", { className: "mxo_state" },
            h("span", { className: `mxo_dot${channel.connected ? " on" : ""}` }),
            channel.connected ? "已连接" : "未连接",
            !isScnet ? h("button", {
              type: "button",
              className: `mxo_track${enabled ? " on" : ""}`,
              disabled: channel.busy,
              title: enabled ? "点击停用该渠道" : "点击启用该渠道",
              onClick: () => onToggle(channel),
            }, h("span", { className: "mxo_knob" })) : null,
          ),
        ),
        h("div", { className: "mxo_meta" },
          h("span", null, `账号 ${connectedAccounts}/${accounts}`),
          h("span", null, `模型 ${models}/${total}`),
          channel.id === "scnet" && channel.connected ? h(ScnetQuota) : null,
          h("span", { className: `mxo_pill${channel.connected ? " on" : ""}` }, channel.rotation || "priority"),
          h("span", null, channel.tagline || ""),
        ),
        h("div", { className: "mxo_footer" },
          h("p", { className: "mxo_hint" }, channel.loginHint || ""),
          h("button", { type: "button", className: "mxo_btn", onClick: () => setExpanded((v) => !v) }, expanded ? "收起" : "管理"),
        ),
        expanded ? h(AccountsPanel, { channel, onChanged }) : null,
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

    function UsageView({ usage, error, loading, onRefresh }) {
      const num = (value) => Number(value || 0).toLocaleString("zh-CN");
      const totals = usage?.totals || {};
      const today = usage?.today || {};
      const providers = usage?.providers || [];
      const models = usage?.models || [];
      const providerNames = { trae: "TRAE", loomy: "Loomy", minimax: "MiniMax Code", scnet: "SCNet" };
      const stat = (label, value) => h("div", { className: "mxo_stat" }, h("small", null, label), h("strong", null, num(value)));
      const rows = (items, keyName, labeler) => items.length
        ? h("div", { className: "mxo_usage_rows" },
            items.slice(0, 12).map((item) => h("div", { key: item[keyName], className: "mxo_usage_row" },
              h("div", null,
                h("b", null, labeler(item)),
                h("small", null, `成功 ${num(item.success)} · 失败 ${num(item.errors)}`),
              ),
              h("div", { className: "mxo_numbers" },
                h("span", null, `请求 ${num(item.requests)}`),
                h("span", null, `Tokens ${num(item.totalTokens)}`),
              ),
            )),
          )
        : h("p", { className: "mxo_hint" }, "暂无调用记录");
      if (error) return h("div", { className: "mxo_usage" }, h("p", { className: "mxo_err" }, `读取用量失败：${error}`), h("button", { type: "button", className: "mxo_btn", onClick: onRefresh }, "重试"));
      if (!usage) return h("div", { className: "mxo_usage" }, h("p", { className: "mxo_loading" }, "加载用量统计…"));
      return h("div", { className: "mxo_usage" },
        h("div", { className: "mxo_usage_top" },
          h("div", null,
            h("h3", null, "用量统计"),
            h("p", null, "统计 /v1/chat/completions 调用；Token 取自上游 usage，无 usage 时记 0。"),
          ),
          h("button", { type: "button", className: "mxo_btn", disabled: loading, onClick: onRefresh }, loading ? "刷新中…" : "刷新"),
        ),
        h("div", { className: "mxo_stats" }, stat("总请求", totals.requests), stat("成功", totals.success), stat("失败", totals.errors), stat("总 Tokens", totals.totalTokens)),
        h("div", { className: "mxo_stats" }, stat("今日请求", today.requests), stat("今日成功", today.success), stat("今日失败", today.errors), stat("今日 Tokens", today.totalTokens)),
        h("h4", { className: "mxo_hint" }, "按渠道"),
        rows(providers, "provider", (item) => providerNames[item.provider] || item.provider),
        h("h4", { className: "mxo_hint" }, "按模型"),
        rows(models, "model", (item) => item.model),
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
      const usageState = useUsage(tab === "usage");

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
        if (channel.id === "scnet") return;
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

      return h("div", { className: "mxo_panel", "aria-label": "MuxOne Model Hub" },
        h("div", { className: "mxo_head" },
          h("div", null,
            h("h2", { className: "mxo_title" }, "MuxOne Model Hub"),
            h("p", { className: "mxo_desc" }, "四个渠道各自独立分组：TRAE (MuxOne)、Loomy (MuxOne)、MiniMax Code (MuxOne)、曙光 (MuxOne)。每个渠道独立启停、独立账号池。"),
          ),
          h("div", { className: "mxo_actions" },
            h("button", { type: "button", className: "mxo_btn", disabled: updateBusy, onClick: () => { void checkUpdate(); } }, updateBusy ? "检查中…" : "检查更新"),
            h("button", { type: "button", className: "mxo_btn", onClick: () => { void load(); window.dispatchEvent(new Event("muxone-quota")); } }, "刷新"),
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
          h("button", { type: "button", className: `mxo_tab${tab === "usage" ? " active" : ""}`, onClick: () => setTab("usage") }, "用量统计"),
        ),
        tab === "channels"
          ? h("div", { className: "mxo_tab_body" },
              error ? h("p", { className: "mxo_err" }, `读取 MuxOne 状态失败：${error}`) : null,
              !data && !error ? h("p", { className: "mxo_loading" }, "加载中…") : null,
              h("div", { className: "mxo_cards" },
                channels.map((channel) => h(ChannelCard, { key: channel.id, channel, onToggle: toggle, onChanged: load })),
              ),
            )
          : h(UsageView, { ...usageState, onRefresh: usageState.reload }),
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
