import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Upload,
  Download,
  Database,
  Sparkles,
  Search,
  FileText,
  CheckCircle2,
  ChevronRight,
} from "lucide-react";
import "./style.css";

async function api(command, body = {}) {
  const response = await fetch("/api", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command, ...body }),
  });
  const result = await response.json();
  if (!response.ok) throw Error(result.error);
  return result;
}
function Chart({ events, choose }) {
  const start = Date.parse(events[0].timestamp),
    end = Date.parse(events.at(-1).timestamp);
  const bins = Array.from({ length: 60 }, () => ({ total: 0, errors: 0 }));
  events.forEach((e) => {
    const bin =
      bins[
        Math.floor(
          (59 * (Date.parse(e.timestamp) - start)) / Math.max(end - start, 1),
        )
      ];
    bin.total++;
    bin.first ??= e.id;
    if (["ERROR", "FATAL"].includes(e.severity)) {
      bin.errors++;
      bin.error ??= e.id;
    }
  });
  const max = Math.max(...bins.map((b) => b.total));
  return (
    <section className="chart">
      <div className="row">
        <h2>Event timeline</h2>
        <small>
          <i /> All events &nbsp; <i className="orange" /> Errors
        </small>
      </div>
      <p>Log volume by time interval (UTC) &middot; Peak {max} events</p>
      <div className="bars">
        {bins.map((b, i) => (
          <button
            key={i}
            disabled={!b.total}
            title={b.total + " events, " + b.errors + " errors"}
            onClick={() => choose(b.error || b.first)}
            style={{ height: (b.total / max) * 100 + "%" }}
          >
            <span style={{ height: (b.errors / (b.total || 1)) * 100 + "%" }} />
          </button>
        ))}
      </div>
      <div className="row ticks">
        {(end === start ? [0] : end-start < 6000 ? [0,6] : [0, 1, 2, 3, 4, 5, 6]).map((i) => (
          <small key={i}>
            {new Date(start + (i * (end - start)) / 6)
              .toISOString()
              .slice(11, 19)}
          </small>
        ))}
      </div>
    </section>
  );
}
function App() {
  const [cases, setCases] = useState([]),
    [state, setState] = useState(),
    [filter, setFilter] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [modal, setModal] = useState(false);
  const [line, setLine] = useState(),
    [page, setPage] = useState(0),
    [note, setNote] = useState(""),
    [hyp, setHyp] = useState("");
  const events = state?.events || [],
    revision = state?.revisions.at(-1),
    ai = revision?.assistant;
  const flagged = new Set(state?.timeline),
    selected = events.find((e) => e.id === line),
    service = cases.find((c) => c.id === state?.id)?.service;
  function choose(id, list = events) {
    setLine(id);
    setPage(Math.max(0, Math.floor(list.findIndex((e) => e.id === id) / 8)));
  }
  async function run(fn) {
    setError("");
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function refresh(id) {
    const list = await api("list");
    setCases(list);
    id ??= list[0]?.id;
    if (id) {
      const s = await api("show", { case: id });
      setState(s);
      setNote("");
      setHyp("");
      choose(
        s.revisions.at(-1)?.anchor ?? s.timeline[0] ?? s.events[0].id,
        s.events,
      );
    }
  }
  useEffect(() => {
    run(() => refresh());
  }, []);
  function act(command, action) {
    run(async () => {
      await api(command, {
        case: state.id,
        line,
        note,
        action,
        evidence: [line],
        hypothesis: action === "false-alert" ? null : hyp || null,
      });
      await refresh(state.id);
    });
  }
  function upload(e) {
    e.preventDefault();
    const form = new FormData(e.target);
    run(async () => {
      const file = form.get("file");
      if (file.size > 10485760) throw Error("Maximum upload is 10 MiB");
      const data = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(",")[1]);
        reader.onerror = () => reject(Error("Read failed"));
        reader.readAsDataURL(file);
      });
      const x = await api("import", {
        file: data,
        offset: form.get("offset") || null,
        start: form.get("start") || null,
        end: form.get("end") || null,
        dependencies: JSON.parse(form.get("deps") || "null"),
      });
      setModal(false);
      await refresh(x.id);
    });
  }
  function sample() {
    run(async () => {
      const x = await api("import", { sample: true });
      setModal(false);
      await refresh(x.id);
    });
  }
  function download() {
    run(async () => {
      const data = await api("export", { case: state.id });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
      );
      a.download = state.id + ".json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });
  }
  return (
    <div aria-busy={busy}>
      <header inert={modal || busy}>
        <Activity size={32} />
        <strong>IncidentRoom</strong>
        <span className="mode">Local mode (offline)</span>
        <button className="primary" onClick={() => setModal(true)}>
          <Upload />
          Import logs
        </button>
      </header>
      {busy && <div className="busy">Processing locally...</div>}
      {error && !modal && <div role="alert">{error}</div>}
      <div className="layout" aria-hidden={modal} inert={modal || busy}>
        <aside>
          <div className="row">
            <h2>Cases</h2>
            <small>{cases.length}</small>
          </div>
          <label className="search">
            <Search />
            <input
              placeholder="Search cases or services"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            />
          </label>
          <div className="cases">
            {cases
              .filter((c) =>
                (c.service + c.id + c.status)
                  .toLowerCase()
                  .includes(filter.toLowerCase()),
              )
              .map((c) => (
                <button
                  key={c.id}
                  className={state?.id === c.id ? "active" : ""}
                  onClick={() => run(() => refresh(c.id))}
                >
                  <div>
                    <small>
                      {c.date} &middot; {c.id.slice(0, 5)}
                    </small>
                    <b>{c.service} incident</b>
                  </div>
                  <em>{c.status}</em>
                  <ChevronRight />
                </button>
              ))}
          </div>
          <p>
            {cases.filter((c) => c.status === "false-alert").length} false
            alerts
          </p>
        </aside>
        <main>
          {!state ? (
            <section>
              <h1>Start an investigation</h1>
              <p>
                Import timestamped logs or explore a simulated storage incident.
              </p>
              <button className="primary" onClick={sample}>
                Open sample case
              </button>
            </section>
          ) : (
            <>
              <div className="title">
                <Database size={34} />
                <div>
                  <h1>
                    {service} incident <em>{state.status}</em>
                  </h1>
                  <p>
                    {events[0].timestamp.slice(0, 10)} &middot;{" "}
                    {state.timeline.length} flagged &middot;{" "}
                    {state.invalid_lines.length} skipped
                  </p>
                </div>
                <button onClick={download}>
                  <Download />
                  Export
                </button>
              </div>
              <Chart events={events} choose={choose} />
              <div className="columns">
                <section>
                  <div className="row">
                    <h2>Source events</h2>
                    <small>{events.length} events</small>
                  </div>
                  <p>
                    Select a flagged event to investigate or any line to cite.
                  </p>
                  <div className="log head">
                    <b>Line</b>
                    <b>Time</b>
                    <b>Level</b>
                    <b>Message</b>
                  </div>
                  {events.slice(page * 8, page * 8 + 8).map((e) => (
                    <button
                      key={e.id}
                      className={"log " + (line === e.id ? "active" : "")}
                      onClick={() => choose(e.id)}
                    >
                      <span>
                        {flagged.has(e.id) ? "*" : ""}
                        {e.id}
                      </span>
                      <span>{e.timestamp.slice(11, 19)}</span>
                      <mark className={e.severity}>{e.severity}</mark>
                      <span>
                        {e.service}: {e.message}
                      </span>
                    </button>
                  ))}
                  <div className="row pager">
                    <button disabled={!page} onClick={() => setPage(page - 1)}>
                      Back
                    </button>
                    <button
                      disabled={!state.timeline.length}
                      onClick={() =>
                        choose(
                          events
                            .slice(events.indexOf(selected) + 1)
                            .find((e) => flagged.has(e.id))?.id ??
                            state.timeline[0],
                        )
                      }
                    >
                      Next flagged
                    </button>
                    <button
                      disabled={(page + 1) * 8 >= events.length}
                      onClick={() => setPage(page + 1)}
                    >
                      Next
                    </button>
                  </div>
                  <small>Source #{line}</small>
                  <pre>{selected?.line}</pre>
                  {state.hdfs_offset && (
                    <details open>
                      <summary>HDFS model results</summary>
                      <p>
                        First 16 blocks. Contrastive alerts flag the first
                        source line.
                      </p>
                      {!state.blocks ? (
                        <p>Checkpoint unavailable</p>
                      ) : (
                        Object.entries(state.blocks).map(([id, block]) => (
                          <details
                            key={id}
                            open={block.source_ids?.includes(line)}
                          >
                            <summary>{id}</summary>
                            {block.abstained || (
                              <>
                                {Object.entries(block.scores).map(
                                  ([name, value]) => (
                                    <p className="row" key={name}>
                                      {name}{" "}
                                      <span>
                                        {value.score.toFixed(3)} /{" "}
                                        {value.cutoff.toFixed(3)}{" "}
                                        {value.alert ? "(alert)" : ""}
                                      </span>
                                    </p>
                                  ),
                                )}
                                <small>
                                  Score / threshold &middot; {block.unknown}{" "}
                                  unknown &middot; {block.omitted} omitted
                                </small>
                                <p>Transformer score drop by hidden line</p>
                                <div className="links">
                                  {block.attribution.map((a) => (
                                    <button
                                      key={a.line}
                                      onClick={() => choose(a.line)}
                                    >
                                      #{a.line} {a.score_drop.toPrecision(3)}
                                    </button>
                                  ))}
                                </div>
                                <p>
                                  Similar development blocks:{" "}
                                  {block.neighbors.join(", ")}
                                </p>
                              </>
                            )}
                          </details>
                        ))
                      )}
                    </details>
                  )}
                  {state.graph && (
                    <details open>
                      <summary>Simulated graph exposure</summary>
                      <pre>{JSON.stringify(state.graph, null, 2)}</pre>
                    </details>
                  )}
                </section>
                <section>
                  <div className="row">
                    <h2>Investigation</h2>
                    <button
                      className="primary"
                      disabled={
                        !flagged.has(line) ||
                        state.search_budget <= state.revisions.length
                      }
                      onClick={() => act("investigate")}
                    >
                      <Sparkles />
                      Investigate
                    </button>
                  </div>
                  <p>
                    {state.ai ? "Local AI" : "Rules only"} &middot;{" "}
                    {state.search_budget - state.revisions.length} searches left
                  </p>
                  {revision ? (
                    <>
                      <article>
                        <b>
                          <Sparkles /> {ai?.generator || "Evidence"} &middot;
                          line {revision.anchor}
                        </b>
                        <p>{revision.observation}</p>
                        {ai?.quotes.map((q) => (
                          <p key={q.line}>
                            {q.line === ai.generated_line
                              ? "Model selection "
                              : "Source "}
                            #{q.line} &ldquo;{q.text}&rdquo;
                          </p>
                        ))}
                        {ai?.context && <p>{ai.context}</p>}
                        <small>{ai?.limit}</small>
                        <div className="links">
                          {(
                            ai?.retrieved ?? revision.evidence_ids.slice(0, 5)
                          ).map((id) => (
                            <button key={id} onClick={() => choose(id)}>
                              #{id}
                            </button>
                          ))}
                        </div>
                        {revision.evidence_ids.length >
                          (ai?.retrieved.length ?? 5) && (
                          <details>
                            <summary>
                              All {revision.evidence_ids.length} source lines
                            </summary>
                            <div className="links">
                              {revision.evidence_ids.map((id) => (
                                <button key={id} onClick={() => choose(id)}>
                                  #{id}
                                </button>
                              ))}
                            </div>
                          </details>
                        )}
                      </article>
                      {ai && (
                        <div className={ai.generated_line ? "pass" : "warn"}>
                          <CheckCircle2 /> Critic &middot; {ai.critic}
                        </div>
                      )}
                      <details>
                        <summary>Hypotheses and simulated checks</summary>
                        {revision.hypotheses.map((h) => (
                          <p key={h.id}>
                            {h.explanation} ({h.confidence}) &mdash; {h.limits}
                          </p>
                        ))}
                        {revision.simulated_next_checks.map((c) => (
                          <p key={c}>{c}</p>
                        ))}
                      </details>
                    </>
                  ) : (
                    <article>
                      Select a flagged line marked * and choose Investigate to
                      retrieve evidence.
                    </article>
                  )}
                  <b>
                    <FileText /> Investigation notes
                  </b>
                  <textarea
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    placeholder="Record your findings or explain a review decision"
                    maxLength={2000}
                  />
                  <div className="links">
                    <button disabled={!note.trim()} onClick={() => act("note")}>
                      Save note
                    </button>
                    {revision && !revision.decision && (
                      <>
                        <select
                          aria-label="Review target"
                          value={hyp}
                          onChange={(e) => setHyp(e.target.value)}
                        >
                          <option value="">Entire revision</option>
                          {revision.hypotheses.map((h) => (
                            <option key={h.id}>{h.id}</option>
                          ))}
                        </select>
                        <small>Citing #{line}</small>
                        {["accept", "reject", "revise", "false-alert"].map(
                          (a) => (
                            <button
                              key={a}
                              disabled={!note.trim()}
                              onClick={() => act("review", a)}
                            >
                              {a[0].toUpperCase() + a.slice(1)}
                            </button>
                          ),
                        )}
                      </>
                    )}
                  </div>
                  <details>
                    <summary>History and previous revisions</summary>
                    <pre>
                      {JSON.stringify(
                        [state.history, state.revisions],
                        null,
                        2,
                      )}
                    </pre>
                  </details>
                </section>
              </div>
            </>
          )}
        </main>
      </div>
      {modal && (
        <div className="veil" inert={busy}>
          <form
            role="dialog"
            aria-modal="true"
            aria-label="Import logs"
            onKeyDown={(e) => {
              if (e.key === "Escape") setModal(false);
            }}
            onSubmit={upload}
          >
            <div className="row">
              <h2>Import logs</h2>
              <button
                type="button"
                onClick={() => {
                  setModal(false);
                  setError("");
                }}
              >
                Cancel
              </button>
            </div>
            <p>UTF-8 logs up to 10 MiB and 50,000 lines</p>
            <input autoFocus type="file" name="file" required />
            <input
              name="start"
              placeholder="Start (ISO timestamp with offset)"
            />
            <input name="end" placeholder="End (ISO timestamp with offset)" />
            <input name="offset" placeholder="HDFS only: +00:00" />
            <input
              name="deps"
              placeholder='Optional dependencies {"billing":["storage"]}'
            />
            {error && <div role="alert">{error}</div>}
            <div className="row">
              <button type="button" onClick={sample}>
                Open sample case
              </button>
              <button className="primary">Import</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
