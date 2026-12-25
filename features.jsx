import React, { useState, useEffect } from "react";
import { Sparkles, ShieldCheck } from "lucide-react";

export function warning(ticket) {
  const pending = Object.values(ticket.sla).map((v) => v.status);
  return ["Overdue", "Due soon"].find((v) => pending.includes(v));
}

export function Compliance({ list, show }) {
  function rate(k) {
    const states = list.map((t) => t.sla[k].status);
    const met = states.filter((v) => v === "Met").length;
    const scored = states.filter((v) =>
      ["Met", "Overdue", "Missed"].includes(v),
    ).length;
    return (
      <span title={met + " of " + scored + " assessed targets met"}>
        {k === "response" ? "Response" : "Resolution"}{" "}
        <strong>{scored ? Math.round((met * 100) / scored) + "%" : "—"}</strong>
      </span>
    );
  }
  return (
    <section className="panel compliance">
      <button className="link" onClick={() => show("SLA policy")}>
        <ShieldCheck /> SLA compliance
      </button>
      {rate("response")}
      {rate("resolution")}
      {["Due soon", "Overdue"].map((status) => (
        <button
          key={status}
          className={"risk " + (status === "Overdue" ? "late" : "")}
          onClick={() => show(status)}
        >
          {list.filter((t) => warning(t) === status).length}{" "}
          {status.toLowerCase()}
        </button>
      ))}
    </section>
  );
}

export function Assistant({ api, s, name, t, draft }) {
  const [result, set] = useState(null),
    [issue, error] = useState(""),
    [refining, refine] = useState(false);
  const title = draft ? draft.title : t.title,
    description = draft ? draft.description : t.description;
  useEffect(() => {
    let active = true;
    set(null);
    error("");
    if (!title.trim() || !description.trim()) return;
    const timer = setTimeout(
      () =>
        api("assist", "POST", {
          title,
          description,
          id: t?.id,
          refine: refining,
        })
          .then((r) => {
            if (active) set(r);
          })
          .catch((e) => {
            if (active) error(e.message);
          }),
      draft && !refining ? 650 : 0,
    );
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [title, description, t?.id, refining]);
  const [approved, approve] = useState(false);
  useEffect(() => {
    approve(false);
    refine(false);
  }, [title, description]);
  return (
    <div className="assist">
      <div className="between">
        <b className="row">
          <Sparkles size={16} /> Troubleshooting assistant
        </b>
        <small>{result?.source || "Local rules"}</small>
      </div>
      {!result ? (
        <p>
          {issue ||
            (!title.trim() || !description.trim()
              ? "Enter a title and description for suggestions."
              : "Analyzing issue…")}
        </p>
      ) : (
        <>
          <p>
            <b>{result.category}</b> · {result.priority} priority{" "}
            {result.uncertain && "· Low confidence, verify manually"}
          </p>
          {result.assigned && (
            <p>
              Suggested technician · {name(result.assigned)} ({result.workload}{" "}
              active)
            </p>
          )}
          {result.duplicates.length > 0 && (
            <div className="matches">
              <b>Possible duplicates</b>
              {result.duplicates.map((d) => (
                <div key={d.id}>
                  #{d.id} · {d.title}
                </div>
              ))}
            </div>
          )}
          {result.topics.map((topic) => {
            const a = s.articles.find((a) => a.category === topic);
            return (
              <details key={topic}>
                <summary>{a.title}</summary>
                <ol>
                  {a.body.split(". ").map((step) => (
                    <li key={step}>{step.replace(/\.$/, "")}.</li>
                  ))}
                </ol>
              </details>
            );
          })}
          {s.llm && !refining && (
            <button type="button" className="link" onClick={() => refine(true)}>
              Ask LLM using labels only
            </button>
          )}
          {draft && (
            <>
              <button
                type="button"
                className="link"
                onClick={(e) => {
                  const fields = e.currentTarget.form.elements;
                  fields.category.value = result.category;
                  fields.priority.value = result.priority;
                  if (fields.assigned && result.assigned)
                    fields.assigned.value = result.assigned;
                  approve(true);
                }}
              >
                Use suggestions in form
              </button>
              {approved && (
                <small>Review the fields below before saving.</small>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
