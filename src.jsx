import { Assistant, Compliance, warning } from "./features";
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter";
import "./style.css";
import {
  Headset,
  LayoutDashboard,
  Ticket,
  BookOpen,
  ChartNoAxesCombined,
  Users,
  Search,
  Bell,
  Plus,
  ChevronRight,
  ChevronDown,
  Menu,
  X,
  ArrowRight,
  Clock3,
  CircleCheck,
  Inbox,
  LoaderCircle,
  CalendarDays,
  FlaskConical,
  LogOut,
  LogIn,
  Download,
  Trash2,
  Eye,
  Timer,
} from "lucide-react";
import {
  AreaChart,
  Area,
  ResponsiveContainer,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
  Cell,
} from "recharts";

const api = async (path, method = "GET", body) => {
  const token = sessionStorage.token;
  const res = await fetch("/api/" + path, {
    method,
    headers: {
      ...(token ? { Authorization: "Bearer " + token } : {}),
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
  if (res.status === 204) return;
  if (res.ok && path === "export") return res.blob();
  const result = await res.json();
  if (!res.ok) {
    if (res.status === 401 && token) {
      sessionStorage.removeItem("token");
      location.reload();
    }
    throw Error(result.error || "Request failed");
  }
  return result;
};
const colors = ["#f05063", "#ff983e", "#5661ee", "#25b89c"];
const nav = [
  ["Dashboard", LayoutDashboard],
  ["Tickets", Ticket],
  ["Knowledge Base", BookOpen],
  ["Reports", ChartNoAxesCombined],
  ["Users", Users],
];
const stamp = (d) =>
  new Date(d).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
const initials = (name) =>
  name
    .split(" ")
    .map((s) => s[0])
    .slice(0, 2)
    .join("");
function Select({ items, ...props }) {
  return (
    <select {...props}>
      {items.map((v) => (
        <option key={v}>{v}</option>
      ))}
    </select>
  );
}
function average(list, key) {
  const rows = list.filter((t) => t[key]);
  if (!rows.length) return "—";
  const m = Math.round(
    rows.reduce((s, t) => s + (Date.parse(t[key]) - Date.parse(t.created)), 0) /
      60000 /
      rows.length,
  );
  return (m >= 60 ? Math.floor(m / 60) + "h " : "") + (m % 60) + "m";
}
function Analytics({ list, s, days, setDays, reports }) {
  const series = Array.from({ length: days }, (_, i) => {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() - days + i + 1);
    const count = (k) =>
      list.filter(
        (t) => t[k] && new Date(t[k]).toDateString() === d.toDateString(),
      ).length;
    return {
      day: d.toLocaleDateString("en-US", { month: "short", day: "numeric" }),
      Created: count("created"),
      Resolved: count("resolved"),
    };
  });
  const groups = s.priorities.map((name, i) => ({
    name,
    value: list.filter((t) => t.priority === name).length,
    fill: colors[i],
  }));
  return (
    <>
      {!reports && (
        <section className="stats">
          {["Total Tickets", ...s.statuses].map((name, i) => {
            const Icon = [Ticket, Inbox, LoaderCircle, CircleCheck][i],
              color = ["#5255e8", "#297cf5", "#e89a18", "#10a881"][i];
            const rows = i ? list.filter((t) => t.status === name) : list;
            const points = series.slice(-14).map(({ day }, idx) => ({
              n: rows.filter(
                (t) =>
                  new Date(t.created).toLocaleDateString("en-US", {
                    month: "short",
                    day: "numeric",
                  }) === day,
              ).length,
              idx,
            }));
            return (
              <div
                className="panel stat"
                key={name}
                style={{ "--color": color }}
              >
                <div className="row">
                  <span className="tile">
                    <Icon size={19} />
                  </span>
                  {name}
                </div>
                <strong>{rows.length}</strong>
                <div className="spark">
                  <ResponsiveContainer>
                    <AreaChart data={points}>
                      <defs>
                        <linearGradient
                          id={"shade" + i}
                          x1="0"
                          y1="0"
                          x2="0"
                          y2="1"
                        >
                          <stop
                            offset="0"
                            stopColor={color}
                            stopOpacity=".25"
                          />
                          <stop offset="1" stopColor={color} stopOpacity="0" />
                        </linearGradient>
                      </defs>
                      <Area
                        dataKey="n"
                        type="monotone"
                        strokeWidth={2}
                        stroke={color}
                        fill={"url(#shade" + i + ")"}
                        isAnimationActive={false}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>
            );
          })}
        </section>
      )}
      <section className="analytics">
        <div className="panel trend">
          <div className="between">
            <h2>Ticket activity</h2>
            <label className="range">
              <CalendarDays size={15} />
              <select
                aria-label="Chart period"
                value={days}
                onChange={(e) => setDays(+e.target.value)}
              >
                {[7, 14, 30].map((n) => (
                  <option key={n} value={n}>
                    Last {n} days
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="row legend">
            <i />
            Created
            <i />
            Resolved
          </div>
          <div className="chart">
            <ResponsiveContainer>
              <AreaChart
                data={series}
                margin={{ left: -25, right: 18, top: 10, bottom: 0 }}
              >
                <defs>
                  <linearGradient id="blue" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0" stopColor="#5855ee" stopOpacity=".2" />
                    <stop offset="1" stopColor="#5855ee" stopOpacity=".01" />
                  </linearGradient>
                </defs>
                <CartesianGrid
                  vertical={false}
                  stroke="#e4e9f2"
                  strokeDasharray="4 4"
                />
                <XAxis
                  dataKey="day"
                  tickMargin={9}
                  axisLine={false}
                  tickLine={false}
                  minTickGap={16}
                />
                <YAxis
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={{ borderRadius: 10 }} />
                {["Created", "Resolved"].map((k, i) => (
                  <Area
                    key={k}
                    type="monotone"
                    dataKey={k}
                    stroke={i ? "#18b596" : "#5855ee"}
                    strokeWidth={2.6}
                    fill={i ? "transparent" : "url(#blue)"}
                    isAnimationActive={false}
                  />
                ))}
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="panel breakdown">
          <h2>Priority breakdown</h2>
          <div className="donutrow">
            <div className="donut">
              <ResponsiveContainer>
                <PieChart>
                  <Pie
                    data={groups}
                    dataKey="value"
                    innerRadius="72%"
                    outerRadius="98%"
                    startAngle={90}
                    endAngle={-270}
                    paddingAngle={1}
                    isAnimationActive={false}
                  >
                    {groups.map((v) => (
                      <Cell key={v.name} fill={v.fill} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
              <div>
                <strong>{list.length}</strong>Total
              </div>
            </div>
            <div className="key">
              {groups.map((v) => (
                <div key={v.name} className="row">
                  <i style={{ background: v.fill }} />
                  {v.name}
                  <b>{v.value}</b>
                </div>
              ))}
            </div>
          </div>
          <div className="times">
            {["responded", "resolved"].map((k, i) => (
              <div key={k}>
                <small>
                  {i ? <Timer /> : <Clock3 />}Avg.{" "}
                  {i ? "resolution" : "response"}
                </small>
                <b>{average(list, k)}</b>
              </div>
            ))}
          </div>
        </div>
      </section>
      {reports && (
        <section className="stats two">
          {["Technician workload", "Tickets by category"].map((h, i) => (
            <div className="panel" key={h}>
              <h2>{h}</h2>
              {(i
                ? s.categories.map((name) => ({ name }))
                : s.users.filter((u) => u.role === "Technician")
              ).map((u) => {
                const n = list.filter((t) =>
                  i
                    ? t.category === u.name
                    : t.assigned === u.id && t.status !== "Resolved",
                ).length;
                return (
                  <div className="between metric" key={u.name}>
                    {u.name}
                    <progress value={n} max={list.length || 1} />
                    {n}
                    {!i && " active"}
                  </div>
                );
              })}
            </div>
          ))}
        </section>
      )}
    </>
  );
}
function App() {
  const [draft, setDraft] = useState({ title: "", description: "" });
  const [read, mark] = useState({});
  useEffect(() => {
    const timer = setInterval(() => {
      if (!document.hidden) refresh().catch(() => {});
    }, 60000);
    return () => clearInterval(timer);
  }, []);
  const [s, state] = useState(null),
    [list, tickets] = useState([]),
    [page, Page] = useState("Dashboard"),
    [modal, M] = useState(""),
    [detail, D] = useState(null),
    [error, E] = useState(""),
    [busy, B] = useState(false),
    [query, Q] = useState(""),
    [filter, F] = useState({}),
    [menu, MenuOpen] = useState(false),
    [days, Days] = useState(7),
    [limit, L] = useState(20);
  const run = async (fn) => {
    E("");
    B(true);
    try {
      await fn();
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  };
  async function refresh() {
    const [a, b] = await Promise.all([api("state"), api("tickets")]);
    state(a);
    tickets(b);
  }
  useEffect(() => {
    run(refresh);
    const esc = (e) => {
      if (e.key === "Escape") {
        M("");
        MenuOpen(false);
        E("");
      }
    };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, []);
  if (!s)
    return (
      <main>
        {error || "Loading SupportDesk…"}
        {error && <button onClick={() => location.reload()}>Retry</button>}
      </main>
    );
  const { me, users, mode } = s,
    admin = me.role === "Admin",
    employee = me.role === "Employee",
    demo = mode === "demo",
    box = mode === "sandbox";
  const inbox = "read-" + mode + "-" + me.id;
  const unseen = s.activity.filter(
    (r) =>
      r.id > Number(read[inbox] ?? sessionStorage[inbox] ?? 0) &&
      r.author !== me.id,
  ).length;
  const name = (id) =>
    users.find((u) => u.id === id)?.name ||
    (id ? "Support team" : "Unassigned");
  const go = (v, q = "") => {
    Page(v);
    MenuOpen(false);
    Q(q);
    F({});
    L(20);
    M("");
    E("");
    window.scrollTo(0, 0);
  };
  function session(path, obj) {
    run(async () => {
      sessionStorage.token = (await api(path, "POST", obj)).token;
      location.reload();
    });
  }
  function leave() {
    sessionStorage.removeItem("token");
    location.reload();
  }
  const open = (id) =>
    run(async () => {
      D(await api("tickets/" + id));
      M("Ticket #" + id);
    });
  const write = (fn) =>
    demo
      ? M("Start a sandbox")
      : run(async () => {
          await fn();
          await refresh();
          M("");
        });
  const create = () => {
    D(null);
    setDraft({ title: "", description: "" });
    M(demo ? "Start a sandbox" : "New ticket");
  };
  const t = detail?.ticket;
  const matches = (value) =>
    value.toLowerCase().includes(query.trim().toLowerCase());
  const filtered = list
    .filter(
      (t) =>
        matches(
          "#" +
            t.id +
            " " +
            t.title +
            " " +
            t.description +
            " " +
            name(t.owner) +
            " " +
            name(t.assigned),
        ) &&
        ["status", "priority", "category"].every(
          (k) => !filter[k] || t[k] === filter[k],
        ),
    )
    .sort((a, b) =>
      filter.sort === "Priority"
        ? s.priorities.indexOf(a.priority) - s.priorities.indexOf(b.priority)
        : filter.sort === "Oldest"
          ? a.created.localeCompare(b.created)
          : 0,
    );
  const form = (fn) => (e) => {
    e.preventDefault();
    fn(Object.fromEntries(new FormData(e.currentTarget)));
  };
  function table(rows) {
    return (
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Ticket ID",
                "Subject",
                "Status",
                "Priority",
                "Assigned to",
                "Created",
              ].map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} onClick={() => open(r.id)}>
                <td>
                  <button className="link">#{r.id}</button>
                </td>
                <td className="subject">
                  {r.title}
                  {warning(r) && (
                    <small
                      className={warning(r) === "Overdue" ? "late" : "soon"}
                    >
                      {warning(r)}
                    </small>
                  )}
                </td>
                <td>
                  <span className={"badge b" + s.statuses.indexOf(r.status)}>
                    <i />
                    {r.status}
                  </span>
                </td>
                <td>
                  <span className="row">
                    <i
                      style={{
                        background: colors[s.priorities.indexOf(r.priority)],
                      }}
                    />
                    {r.priority}
                  </span>
                </td>
                <td>
                  {r.assigned ? (
                    <span className="row">
                      <span className={"avatar a" + (r.assigned % 3)}>
                        {initials(name(r.assigned))}
                      </span>
                      {name(r.assigned)}
                    </span>
                  ) : (
                    "Unassigned"
                  )}
                </td>
                <td>{stamp(r.created)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {!rows.length && <p>No tickets found.</p>}
      </div>
    );
  }
  const roles = ["Admin", "Technician", "Employee"];
  const search = (
    <label className="search">
      <Search />
      <input
        type="search"
        placeholder="Search tickets..."
        value={page === "Tickets" ? query : ""}
        onChange={(e) =>
          page === "Tickets" ? Q(e.target.value) : go("Tickets", e.target.value)
        }
      />
    </label>
  );
  return (
    <div className={menu ? "show" : ""}>
      {menu && <div className="shade" onClick={() => MenuOpen(false)} />}
      <aside>
        <div className="brand">
          <span>
            <Headset size={23} />
          </span>
          SupportDesk
        </div>
        <small>WORKSPACE</small>
        {nav.map(([v, I]) =>
          (v === "Users" && !admin) || (v === "Reports" && employee) ? null : (
            <button
              key={v}
              className={v === page ? "active" : ""}
              onClick={() => go(v)}
            >
              <I />
              {v}
            </button>
          ),
        )}
        <div className="bottom">
          {box && (
            <label>
              Explore as
              <Select
                items={roles}
                value={me.role}
                disabled={busy}
                onChange={(e) => session("switch", { role: e.target.value })}
              />
            </label>
          )}
          <button
            onClick={() =>
              demo ? M(s.portfolio ? "Start a sandbox" : "Sign in") : leave()
            }
          >
            {demo ? <LogIn /> : <LogOut />}
            {demo
              ? s.portfolio
                ? "Start sandbox"
                : "Sign in"
              : box
                ? "Exit sandbox"
                : "Sign out"}
          </button>
          <div className="profile row">
            <span className="avatar">{initials(me.name)}</span>
            <div>
              {me.name}
              <small>{me.role}</small>
            </div>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <button
            className="mobile"
            aria-label="Menu"
            onClick={() => MenuOpen(true)}
          >
            <Menu />
          </button>
          <span className="crumb row">
            Workspace <ChevronRight size={14} />
            <b>{page}</b>
          </span>
          {search}
          <button
            aria-label="Recent activity"
            onClick={() =>
              run(async () => {
                await refresh();
                M("Recent activity");
              })
            }
          >
            <Bell />
            {unseen > 0 && <span className="unread">{unseen}</span>}
          </button>
          <button className="account" onClick={() => M("Account")}>
            <span className="avatar">{initials(me.name)}</span>
            <ChevronDown size={15} />
          </button>
        </header>
        <article>
          {mode !== "private" && (
            <div className="banner">
              <span className="row">
                {demo ? <Eye /> : <FlaskConical />}
                <b>{demo ? "Read-only demo" : "Sandbox"}</b>
              </span>
              <span>
                {demo
                  ? "Fictional data only."
                  : "Expires " +
                    stamp(s.expires) +
                    " or sooner if storage resets."}{" "}
                Never enter real employee or business information.
              </span>
              {demo ? (
                <button onClick={() => M("Start a sandbox")}>
                  Start sandbox <ArrowRight />
                </button>
              ) : (
                <Select
                  aria-label="Switch role"
                  items={roles}
                  value={me.role}
                  disabled={busy}
                  onChange={(e) => session("switch", { role: e.target.value })}
                />
              )}
            </div>
          )}
          <div className="between heading">
            <h1>{page}</h1>
            {["Dashboard", "Tickets"].includes(page) &&
              me.role !== "Technician" && (
                <button className="primary" onClick={create}>
                  <Plus />
                  New ticket
                </button>
              )}
            {page === "Users" && (
              <button
                className="primary"
                onClick={() => M(demo ? "Start a sandbox" : "Add user")}
              >
                <Plus />
                Add user
              </button>
            )}
            {page === "Reports" && (
              <button
                className="primary"
                onClick={() =>
                  run(async () => {
                    const a = document.createElement("a");
                    a.href = URL.createObjectURL(await api("export"));
                    a.download = "tickets.csv";
                    a.click();
                    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
                  })
                }
              >
                <Download />
                Export CSV
              </button>
            )}
          </div>
          {error && !modal && <p role="alert">{error}</p>}
          {["Dashboard", "Reports"].includes(page) && (
            <Analytics
              s={s}
              list={list}
              days={days}
              setDays={Days}
              reports={page === "Reports"}
            />
          )}
          {["Dashboard", "Reports"].includes(page) && (
            <Compliance list={list} show={M} />
          )}
          {page === "Dashboard" && (
            <div className="panel flush">
              <div className="between pad">
                <h2>Recent tickets</h2>
                <button className="link" onClick={() => go("Tickets")}>
                  View all tickets <ArrowRight />
                </button>
              </div>
              {table(list.slice(0, 6))}
            </div>
          )}
          {page === "Tickets" && (
            <div className="panel flush">
              <div className="row filters pad">
                {["status", "priority", "category", "sort"].map((k, i) => (
                  <select
                    key={k}
                    aria-label={k}
                    value={filter[k] || ""}
                    onChange={(e) => F({ ...filter, [k]: e.target.value })}
                  >
                    <option value="">
                      {
                        [
                          "All statuses",
                          "All priorities",
                          "All categories",
                          "Newest",
                        ][i]
                      }
                    </option>
                    {[
                      s.statuses,
                      s.priorities,
                      s.categories,
                      ["Oldest", "Priority"],
                    ][i].map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                ))}
                {filtered.length} tickets
              </div>
              {table(filtered.slice(0, limit))}
              {limit < filtered.length && (
                <button className="link pad" onClick={() => L(limit + 20)}>
                  Load more
                </button>
              )}
            </div>
          )}
          {page === "Knowledge Base" && (
            <div className="panel">
              <input
                type="search"
                placeholder="Search articles and categories"
                value={query}
                onChange={(e) => Q(e.target.value)}
              />
              {s.articles
                .filter((a) => matches(Object.values(a).join(" ")))
                .map((a) => (
                  <details key={a.title}>
                    <summary>
                      <small>{a.category}</small>
                      {a.title}
                    </summary>
                    <p>{a.body}</p>
                  </details>
                ))}
              {!s.articles.some((a) => matches(Object.values(a).join(" "))) && (
                <p>No matching articles.</p>
              )}
            </div>
          )}
          {page === "Users" && (
            <div className="panel">
              {users.map((u) => (
                <div className="row person" key={u.id}>
                  <span className="avatar">{initials(u.name)}</span>
                  <div>
                    {u.name}
                    <small>{u.email}</small>
                  </div>
                  <Select
                    disabled={busy || u.id === me.id}
                    items={roles}
                    value={u.role}
                    onChange={(e) =>
                      write(() =>
                        api("users/" + u.id, "PATCH", { role: e.target.value }),
                      )
                    }
                  />
                  <button
                    className="link"
                    disabled={busy || u.id === me.id}
                    onClick={() =>
                      write(() =>
                        api("users/" + u.id, "PATCH", { active: !u.active }),
                      )
                    }
                  >
                    {u.active ? "Deactivate" : "Activate"}
                  </button>
                </div>
              ))}
            </div>
          )}
        </article>
      </main>
      {modal && (
        <div
          className="shade dialog"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) M("");
          }}
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-label={modal}
            className="panel"
          >
            <div className="between">
              <h2>{modal}</h2>
              <button
                aria-label="Close"
                onClick={() => {
                  M("");
                  E("");
                }}
              >
                <X />
              </button>
            </div>
            {mode !== "private" && (
              <p>
                Use fictional data only. Never enter real employee or business
                information.
              </p>
            )}
            {modal === "Start a sandbox" && (
              <>
                <p>
                  Create an isolated editable copy and try all three roles. It
                  expires after 24 hours, or sooner if temporary storage resets.
                  Keep this tab open to retain access.
                </p>
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => session("sandbox")}
                >
                  <FlaskConical />
                  Create sandbox
                </button>
              </>
            )}
            {modal === "Account" && (
              <>
                <p>
                  {me.name} · {me.role}
                </p>
                <button
                  className="primary"
                  onClick={() =>
                    demo
                      ? M(s.portfolio ? "Start a sandbox" : "Sign in")
                      : leave()
                  }
                >
                  {demo
                    ? s.portfolio
                      ? "Start sandbox"
                      : "Sign in"
                    : "Return to demo"}
                </button>
              </>
            )}
            {modal === "Recent activity" && (
              <div className="between">
                <b>{unseen} unread</b>
                <button
                  className="link"
                  onClick={() => {
                    const max = Math.max(0, ...s.activity.map((r) => r.id));
                    sessionStorage[inbox] = max;
                    mark({ [inbox]: max });
                  }}
                >
                  Mark as read
                </button>
              </div>
            )}
            {modal === "SLA policy" && (
              <>
                <p>
                  Continuous time from creation. Targets in their last 20% are
                  due soon. Compliance counts met targets out of met, missed and
                  overdue targets.
                </p>
                {s.priorities.map((k) => (
                  <p key={k}>
                    <b>{k}</b> · {s.targets[k][0]} min response ·{" "}
                    {s.targets[k][1]} min resolution
                  </p>
                ))}
              </>
            )}
            {["Overdue", "Due soon"].includes(modal) && (
              <>
                {!list.some((t) => warning(t) === modal) && (
                  <p>No matching tickets.</p>
                )}
                {list
                  .filter((t) => warning(t) === modal)
                  .map((t) => (
                    <button
                      className="update"
                      key={t.id}
                      onClick={() => open(t.id)}
                    >
                      #{t.id} · {t.title}
                    </button>
                  ))}
              </>
            )}
            {modal === "Recent activity" &&
              (s.activity?.length ? (
                s.activity.map((r) => (
                  <button
                    className="update"
                    key={r.id}
                    onClick={() => open(r.ticket)}
                  >
                    #{r.ticket} · {r.body.slice(0, 120)}
                    <small>
                      {name(r.author)} · {r.kind} · {stamp(r.created)}
                    </small>
                  </button>
                ))
              ) : (
                <p>No recent activity.</p>
              ))}
            {["Add user", "Sign in"].includes(modal) && (
              <form
                onSubmit={form((obj) =>
                  modal === "Sign in"
                    ? session("login", obj)
                    : write(() => api("users", "POST", obj)),
                )}
              >
                {modal === "Add user" && (
                  <>
                    <label>
                      Name
                      <input required name="name" maxLength={80} />
                    </label>
                    <label>
                      Role
                      <Select name="role" items={[...roles].reverse()} />
                    </label>
                  </>
                )}
                <label>
                  Email
                  <input required name="email" type="email" />
                </label>
                {!box && (
                  <label>
                    Password
                    <input
                      required
                      name="password"
                      type="password"
                      minLength={12}
                    />
                  </label>
                )}
                <button disabled={busy} className="primary">
                  {modal}
                </button>
              </form>
            )}
            {["New ticket", "Edit ticket"].includes(modal) && (
              <form
                onSubmit={form((obj) =>
                  write(async () => {
                    if ("assigned" in obj) obj.assigned = +obj.assigned || null;
                    await api(
                      t ? "tickets/" + t.id : "tickets",
                      t ? "PATCH" : "POST",
                      obj,
                    );
                    if (!t) go("Tickets");
                  }),
                )}
              >
                {(admin || !t) && (
                  <>
                    <label>
                      Title
                      <input
                        required
                        onChange={(e) =>
                          setDraft({ ...draft, title: e.target.value })
                        }
                        name="title"
                        maxLength={140}
                        defaultValue={t?.title}
                      />
                    </label>
                    <label>
                      Description
                      <textarea
                        onChange={(e) =>
                          setDraft({ ...draft, description: e.target.value })
                        }
                        name="description"
                        maxLength={4000}
                        required
                        defaultValue={t?.description}
                      />
                    </label>
                    <Assistant
                      api={api}
                      s={s}
                      name={name}
                      t={t}
                      draft={draft}
                    />
                    <label>
                      Category
                      <Select
                        name="category"
                        items={t ? s.categories : ["Auto", ...s.categories]}
                        defaultValue={t?.category}
                      />
                    </label>
                    <label>
                      Priority
                      <Select
                        name="priority"
                        items={s.priorities}
                        defaultValue={t?.priority || "Medium"}
                      />
                    </label>
                  </>
                )}
                {admin && (
                  <label>
                    Assigned to
                    <select name="assigned" defaultValue={t?.assigned || ""}>
                      <option value="">Unassigned</option>
                      {users
                        .filter((u) => u.active && u.role === "Technician")
                        .map((u) => (
                          <option key={u.id} value={u.id}>
                            {u.name}
                          </option>
                        ))}
                    </select>
                  </label>
                )}
                {t && (
                  <label>
                    Status
                    <Select
                      name="status"
                      items={s.statuses}
                      defaultValue={t.status}
                    />
                  </label>
                )}
                <button className="primary" disabled={busy}>
                  {t ? "Save changes" : "Create ticket"}
                </button>
              </form>
            )}
            {modal.startsWith("Ticket #") && t && (
              <>
                <h3>{t.title}</h3>
                <p>{t.description}</p>
                {Object.entries(t.sla).map(([k, v]) => (
                  <div className="between target" key={k}>
                    <span>
                      {k} · {stamp(v.due)}
                    </span>
                    <b
                      className={
                        ["Overdue", "Missed"].includes(v.status)
                          ? "late"
                          : v.status === "Due soon"
                            ? "soon"
                            : ""
                      }
                    >
                      {v.status}
                    </b>
                  </div>
                ))}
                <Assistant key={t.id} api={api} s={s} name={name} t={t} />
                <p>
                  {t.category} · {t.priority} priority · {t.status}
                  <br />
                  Requested by {name(t.owner)} · {stamp(t.created)}
                  <br />
                  Assigned to {name(t.assigned)}
                  {t.resolved && (
                    <>
                      <br />
                      Resolved {stamp(t.resolved)}
                    </>
                  )}
                </p>
                {!employee && (
                  <div className="between">
                    <button
                      className="link"
                      onClick={() => {
                        setDraft({
                          title: t.title,
                          description: t.description,
                        });
                        M(demo ? "Start a sandbox" : "Edit ticket");
                      }}
                    >
                      {admin ? "Edit ticket" : "Update status"}
                    </button>
                    {admin && (
                      <button
                        aria-label="Delete ticket"
                        onClick={() =>
                          demo
                            ? M("Start a sandbox")
                            : confirm(
                                "Permanently delete this ticket and history?",
                              ) && write(() => api("tickets/" + t.id, "DELETE"))
                        }
                      >
                        <Trash2 />
                      </button>
                    )}
                  </div>
                )}
                {!demo && (
                  <form
                    key={detail.history.length}
                    onSubmit={form((obj) =>
                      run(async () => {
                        await api("tickets/" + t.id, "POST", obj);
                        D(await api("tickets/" + t.id));
                        await refresh();
                      }),
                    )}
                  >
                    <textarea
                      name="body"
                      placeholder="Write a comment or note"
                      required
                      maxLength={2000}
                    />
                    <div className="between composer">
                      <Select
                        name="kind"
                        items={employee ? ["Comment"] : ["Comment", "Note"]}
                      />
                      <button className="primary" disabled={busy}>
                        Post
                      </button>
                    </div>
                  </form>
                )}
                <h3>Activity history</h3>
                {detail.history.map((e) => (
                  <div className="entry" key={e.id}>
                    <small>
                      {name(e.author)} ·{" "}
                      {e.kind === "Note" ? "Internal note" : e.kind} ·{" "}
                      {stamp(e.created)}
                    </small>
                    {e.body}
                  </div>
                ))}
              </>
            )}
            {error && <p role="alert">{error}</p>}
          </section>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
