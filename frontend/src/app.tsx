import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import {
  ArrowDownToLine,
  ArrowRight,
  Camera,
  CameraOff,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Fingerprint,
  LayoutGrid,
  LockKeyhole,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { api, cameraBusy as busyJob, historyQuery, monthCells, setToken, shiftMonth } from "./api";
import type { History, Job, Profile, State } from "./types";

const today = new Date().toISOString().slice(0, 10);
const initialFilters = {
  start: today.slice(0, 7) + "-01",
  end: today,
  source: "",
  search: "",
};
const sourceLabel = (source: string) =>
  ({
    synthetic_demo: "Synthetic demo",
    webcam: "Local webcam",
    consented_photo: "Consented photo",
  })[source] || source;
function Modal({
  title,
  children,
  onClose,
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
}) {
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement;
    box.current?.showModal();
    return () => {
      box.current?.close();
      previous?.focus();
    };
  }, []);
  return (
    <dialog
      ref={box}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      aria-labelledby="modal-title"
    >
      <div className="modal-head">
        <h2 id="modal-title">{title}</h2>
        <button
          className="icon-button"
          onClick={onClose}
          aria-label="Close dialog"
        >
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export default function App() {
  const [state, setState] = useState<State | null>(null),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false);
  const [modal, setModal] = useState<
    "workspace" | "register" | "privacy" | "settings" | null
  >(null);
  const [consent, setConsent] = useState(false),
    [workspaceConsent, setWorkspaceConsent] = useState(false),
    [threshold, setThreshold] = useState(55),
    [camera, setCamera] = useState(0);
  const [photo, setPhoto] = useState<File | null>(null),
    [preview, setPreview] = useState(""),
    [job, setJob] = useState<Job | null>(null),
    [recognition, setRecognition] = useState<Job | null>(null);
  const [selectedDemo, setSelectedDemo] = useState(""),
    [month, setMonth] = useState(today.slice(0, 7)),
    [filters, setFilters] = useState(initialFilters),
    [page, setPage] = useState(1);
  const [history, setHistory] = useState<History | null>(null),
    [historyLoading, setHistoryLoading] = useState(false),
    [profileSearch, setProfileSearch] = useState("");
  const [forget, setForget] = useState<Profile | null>(null),
    [confirmation, setConfirmation] = useState("");
  const [code, setCode] = useState(""),
    [name, setName] = useState(""),
    [enrollConsent, setEnrollConsent] = useState(false),
    [files, setFiles] = useState<File[]>([]);
  const [refresh, setRefresh] = useState(0),
    [historyError, setHistoryError] = useState("");
  const [calendarRows,setCalendarRows]=useState<{utc_day:string;count:number}[]|null>(null),[calendarError,setCalendarError]=useState('');
  const load = useCallback(async () => {
    const next = await api<State>("/state");
    setToken(next.csrf_token);
    setState(next);
    setJob(next.job);
    setSelectedDemo((current) =>
      next.profiles.some((p) => p.code === current)
        ? current
        : next.profiles[0]?.code || "",
    );
    return next;
  }, []);
  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, [load]);
  useEffect(() => {
    if (!state) return;
    let active = true;
    setHistoryLoading(true);
    setHistoryError("");
    api<History>("/history?" + historyQuery(filters, page))
      .then((result) => {
        if (active) setHistory(result);
      })
      .catch((e) => {
        if (active) {
          setHistory(null);
          setHistoryError(e.message);
        }
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });
    return () => {
      active = false;
    };
  }, [filters, page, refresh, state?.mode]);
  useEffect(()=>{
    if(!state)return;
    let active=true;setCalendarRows(null);setCalendarError('');
    api<{month:string;items:{utc_day:string;count:number}[];timezone:string}>('/calendar?month='+encodeURIComponent(month))
      .then(result=>{if(active)setCalendarRows(result.items)})
      .catch(e=>{if(active)setCalendarError(e.message)});
    return ()=>{active=false};
  },[month,state?.mode,refresh]);
  useEffect(() => {
    if (!busyJob(job)) return;
    let active = true, pendingPoll=false;
    const id = window.setInterval(async () => {
      if(pendingPoll)return;pendingPoll=true;
      try {
        const next = await api<Job>("/job");
        if (!active) return;
        setJob(next);
        if (!busyJob(next)) {
          setPreview("");
          await load();
          setRefresh((v) => v + 1);
          clearInterval(id);
          if(next.status==='failed')setError(next.detail||next.error||'Camera scan failed; inspect the local device permissions.');
          else setNotice(next.camera_released===true?'Camera session finished. Backend confirmed local camera release.':'Camera session ended; release has not been confirmed.');
        } else if((next.frames||0)>0)setPreview('/api/preview?t='+Date.now());
      } catch (e) {
        if (active) setError((e as Error).message);
      } finally {pendingPoll=false;}
    }, 700);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [job?.status, job?.running, load]);
  const act = async (
    action: () => Promise<unknown>,
    message: string,
    close = false,
  ) => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await action();
      await load();
      setRefresh((v) => v + 1);
      setNotice(typeof result === "string" ? result : message);
      if (close) setModal(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const filter = (key: keyof typeof filters, value: string) => {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  };
  const changeWorkspace = () =>
    act(
      async () => {
        await api("/workspace", {
          method: "POST",
          body: JSON.stringify({
            mode: state?.mode === "demo" ? "private" : "demo",
            consent: workspaceConsent,
          }),
        });
        setConsent(false);
        setWorkspaceConsent(false);
        setPreview("");
        setRecognition(null);
        setPhoto(null);
      },
      "Workspace changed. Review consent before using a camera.",
      true,
    );
  const demo = state?.mode === "demo",
    running = busyJob(job),
    profiles = state?.profiles || [];
  const visibleProfiles = profiles.filter((p) =>
    (p.name + " " + p.code).toLowerCase().includes(profileSearch.toLowerCase()),
  );
  const enroll = (event: FormEvent) => {
    event.preventDefault();
    const data = new FormData();
    files.forEach((file) => data.append("files", file));
    void act(
      () =>
        api(
          "/enroll?" +
            new URLSearchParams({ code, name, consent: String(enrollConsent) }),
          { method: "POST", body: data },
        ),
      "Consented profile registered locally.",
      true,
    );
  };
  const exportCsv = async () => {
    setBusy(true);
    setError("");
    try {
      const response = await fetch(
        "/api/export.csv?" + historyQuery(filters, 1),
        { credentials: "same-origin", cache: "no-store" },
      );
      if (!response.ok) {
        const body = await response.json();
        throw new Error(
          typeof body.detail === "string"
            ? body.detail
            : "Export failed. Narrow the selected dates.",
        );
      }
      const url = URL.createObjectURL(await response.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = "presence-attendance.csv";
      a.click();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
      setNotice("CSV generated for the selected filters. Your browser controls saving.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to workspace
      </a>
      <div className="app-shell">
        <aside className="identity-rail">
          <a className="brand" href="#main">
            <span className="brand-mark">
              <img src="/brand.svg" alt="" aria-hidden="true" width="40" height="40"/>
            </span>
            <span>
              presence<span className="brand-dot">.</span>
            </span>
          </a>
          <div className="rail-word">PEOPLE. PRIVACY. PRESENCE.</div>
          <nav aria-label="Workspace sections">
            <a href="#desk" aria-label="Attendance desk">
              <LayoutGrid size={21} />
              Attendance desk
            </a>
            <a href="#people" aria-label="People directory">
              <Users size={21} />
              People directory
            </a>
            <a href="#history" aria-label="Attendance records">
              <ArrowDownToLine size={21} />
              Attendance records
            </a>
            <button
              aria-label="Privacy & consent"
              onClick={() => {
                setForget(null);
                setConfirmation("");
                setModal("privacy");
              }}
            >
              <ShieldCheck size={21} />
              Privacy & consent
            </button>
          </nav>
          <div className="rail-bottom">
            <div className="local-seal">
              <LockKeyhole size={22} />
              <div>
                <strong>Local by design</strong>
                <p>
                  CPU processing.
                  <br />
                  No cloud biometric API.
                </p>
              </div>
            </div>
            <button
              className="text-button"
              onClick={() => setModal("settings")}
            >
              <Settings2 size={18} />
              Recognition settings
            </button>
            <p className="small">
              Educational face matching.
              <br />
              Human review always matters.
            </p>
          </div>
        </aside>
        <main id="main" tabIndex={-1}>
          <header className="topbar">
            <span className="eyebrow">YOUR WORKPLACE, CONSIDERED</span>
            <div className="workspace-pill">
              <span className={demo ? "mode-dot demo" : "mode-dot"} />
              {state
                ? demo
                  ? "Synthetic demo"
                  : "Private local workspace"
                : "Connecting…"}
              <button
                onClick={() => {
                  setWorkspaceConsent(false);
                  setModal("workspace");
                }}
                disabled={!state || busy || running}
              >
                Switch <ArrowRight size={14} />
              </button>
            </div>
          </header>
          <section className="welcome">
            <div>
              <div className="eyebrow purple">PRESENCE / ATTENDANCE STUDIO</div>
              <h1>
                A little recognition.
                <br />
                <span>A more connected workplace.</span>
              </h1>
              <p>
                Consent comes first. Attendance stays local.
                <br className="desktop-break" /> A clearer daily rhythm for your
                people.
              </p>
            </div>
            <div className="welcome-note">
              <ShieldCheck size={27} />
              <span>
                Thoughtfully private.
                <br />
                <strong>Purposefully human.</strong>
              </span>
            </div>
          </section>
          <div className="status-region" aria-live="polite">
            {notice && (
              <div className="notice">
                <Check size={18} />
                {notice}
              </div>
            )}
            {error && (
              <div className="error" role="alert">
                {error}
                <button onClick={() => setError("")} aria-label="Dismiss error">
                  <X size={18} />
                </button>
              </div>
            )}
          </div>
          {!state ? (
            <div className="panel loading">
              <Fingerprint size={35} />
              <h2>
                {error ? "Workspace unavailable" : "Opening your workspace…"}
              </h2>
              <p>Only the local attendance service is contacted.</p>
              <button
                onClick={() => {
                  setError("");
                  load().catch((e) => setError(e.message));
                }}
              >
                Retry connection
              </button>
            </div>
          ) : (
            <>
              <div className="metrics">
                <div>
                  <span>01 / PEOPLE</span>
                  <strong>
                    {state.summary.profiles}
                    <small>
                      {demo ? "synthetic profiles" : "consented profiles"}
                    </small>
                  </strong>
                </div>
                <div>
                  <span>02 / TODAY · UTC</span>
                  <strong>
                    {state.summary.today}
                    <small>recorded entries</small>
                  </strong>
                </div>
                <div>
                  <span>03 / RECORDS</span>
                  <strong>
                    {state.summary.total}
                    <small>
                      {demo ? "synthetic events" : "local attendance entries"}
                    </small>
                  </strong>
                </div>
                <div className="metric-rule">
                  <ShieldCheck size={24} />
                  <p>
                    <strong>Once a day.</strong>
                    <br />
                    Duplicate entries prevented
                    <br />
                    per profile, per UTC day.
                  </p>
                </div>
              </div>
              <div className="desk-grid">
                <section id="desk" className="panel camera-panel">
                  <div className="section-head">
                    <div>
                      <span className="eyebrow">THE ATTENDANCE DESK</span>
                      <h2>
                        {demo
                          ? "Explore a mindful check-in"
                          : "Recognition, with permission"}
                      </h2>
                    </div>
                    <span className="tag">
                      {demo ? "DEMO WORKSPACE" : "PRIVATE WORKSPACE"}
                    </span>
                  </div>
                  <div
                    className={"camera-stage " + (job?.status==='running' ? "is-scanning" : "")}
                  >
                    <div className="corner tl" />
                    <div className="corner tr" />
                    <div className="corner bl" />
                    <div className="corner br" />
                    {preview && running ? (
                      <img
                        src={preview}
                        alt="Actual temporary local camera observation"
                        onError={() => setPreview("")}
                      />
                    ) : (
                      <div className="camera-placeholder">
                        <div className="camera-orbit">
                          <CameraOff size={34} />
                        </div>
                        <h3>
                          {demo
                            ? "A demonstration. No camera."
                            : running
                              ? "Waiting for actual camera frames"
                              : "Your camera is off"}
                        </h3>
                        <p>
                          {demo
                            ? "Generated texture profiles · synthetic UI events only."
                            : "Camera access starts only after your explicit consent."}
                        </p>
                        <span className="stage-label">
                          <LockKeyhole size={13} />
                          {demo
                            ? "NOT REAL RECOGNITION"
                            : "LOCAL SERVER CAMERA · SESSION MEMORY ONLY"}
                        </span>
                      </div>
                    )}
                    {running && (
                      <span className="capture-badge">
                        Actual camera session
                      </span>
                    )}
                  </div>
                  {demo ? (
                    <div className="desk-controls">
                      <p className="small">
                        Try a synthetic check-in to explore history and
                        duplicate prevention. These profiles contain generated
                        textures, not faces.
                      </p>
                      <div className="inline-control">
                        <label className="grow">
                          Synthetic profile
                          <select
                            value={selectedDemo}
                            onChange={(e) => setSelectedDemo(e.target.value)}
                          >
                            {profiles.map((p) => (
                              <option key={p.code} value={p.code}>
                                {p.name} · {p.code}
                              </option>
                            ))}
                          </select>
                        </label>
                        <button
                          className="primary"
                          disabled={busy || !selectedDemo}
                          onClick={() =>
                            act(async () => {
                              const result = await api<{
                                created?: boolean;
                                detail?: string;
                              }>("/demo/check-in", {
                                method: "POST",
                                body: JSON.stringify({ code: selectedDemo }),
                              });
                              return result.created===true?'Synthetic check-in recorded. No face recognition performed.':result.created===false?'Already recorded today. Duplicate prevented.':result.detail||'Synthetic event processed; inspect the history for its status.';
                            }, "Synthetic event processed. One record per UTC day; check history below.")
                          }
                        >
                          <Sparkles size={18} />
                          {busy ? "Processing…" : "Record demo check-in"}
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="desk-controls">
                      <label className="check-label">
                        <input
                          type="checkbox"
                          checked={consent}
                          onChange={(e) => setConsent(e.target.checked)}
                        />
                        Everyone being scanned consents, and I will review
                        mistaken matches.
                      </label>
                      <div className="scan-controls">
                        <label>
                          Local camera
                          <select
                            value={camera}
                            onChange={(e) => setCamera(Number(e.target.value))}
                            disabled={running}
                          >
                            {[0, 1, 2].map((i) => (
                              <option key={i} value={i}>
                                Camera {i}
                              </option>
                            ))}
                          </select>
                        </label>
                        <button
                          className="primary"
                          disabled={
                            busy || running || !consent || !profiles.length
                          }
                          onClick={() =>
                            act(
                              () =>
                                api("/camera", {
                                  method: "POST",
                                  body: JSON.stringify({
                                    consent,
                                    index: camera,
                                    seconds: 10,
                                    threshold,
                                  }),
                                }),
                              "Camera session requested. Only actual frames are displayed.",
                            )
                          }
                        >
                          <Camera size={18} />
                          {running
                            ? (job?.status==='cancelled'?'Waiting for release':'Camera session active')
                            : "Start 10-second scan"}
                        </button>
                        {running && (
                          <button
                            onClick={() =>
                              act(
                                () => api("/camera/stop", { method: "POST" }),
                                "Camera stop requested.",
                              )
                            }
                          >
                            Stop camera
                          </button>
                        )}
                      </div>
                      <details>
                        <summary>Recognize a consented photograph</summary>
                        <label className="upload-label">
                          Photo · JPG or PNG
                          <input
                            type="file"
                            accept="image/jpeg,image/png"
                            onChange={(e) =>
                              setPhoto(e.target.files?.[0] || null)
                            }
                          />
                        </label>
                        <button
                          disabled={
                            !photo ||
                            !consent ||
                            !profiles.length ||
                            busy ||
                            running
                          }
                          onClick={() =>
                            act(async () => {
                              const body = new FormData();
                              body.append("file", photo!);
                              setRecognition(
                                await api<Job>(
                                  "/recognize?consent=true&threshold=" +
                                    threshold,
                                  { method: "POST", body },
                                ),
                              );
                            }, "Photograph processed. Review source-labelled attendance below.")
                          }
                        >
                          Process consented photo
                        </button>
                      </details>
                      <p className="small">
                        Unknown faces remain unmarked. No unknown images are
                        retained. Default distance 55 is an unvalidated
                        heuristic, not confidence.
                      </p>
                    </div>
                  )}
                  {!demo && (recognition || job?.observations?.length) && (
                    <div className="recognition-result" aria-live="polite">
                      <h3>Actual observation results</h3>
                      <p className="small">
                        Source:{" "}
                        {recognition ? "Consented photo" : "Local webcam"} · Raw
                        LBPH distance; lower is better, not confidence.
                      </p>
                      {(recognition || job)?.observations?.length ? (
                        <ul>
                          {(recognition || job)?.observations?.map(
                            (observation, i) => (
                              <li key={i}>
                                <strong>
                                  {observation.code ||
                                    "Unknown — attendance not marked"}
                                </strong>
                                <span>
                                  Distance:{" "}
                                  {observation.distance == null
                                    ? "Unavailable"
                                    : observation.distance.toFixed(2)}
                                </span>
                              </li>
                            ),
                          )}
                        </ul>
                      ) : (
                        <p>No faces detected. No attendance was marked.</p>
                      )}
                    </div>
                  )}
                  {job && job.status!=='idle' && !running && (
                    <div className="job-result" aria-live="polite">
                      Last camera session:{" "}
                      {job.error || job.status || "finished"}
                      {typeof job.frames === "number" &&
                        ` · ${job.frames} actual frames`}
                      {typeof job.elapsed_seconds === "number" &&
                        ` · ${job.elapsed_seconds.toFixed(2)} seconds`}
                    </div>
                  )}
                </section>
                <aside className="calendar-column">
                  <section className="panel calendar-panel">
                    <div className="section-head">
                      <div>
                        <span className="eyebrow">A DAY AT A TIME</span>
                        <h2>Attendance calendar</h2>
                      </div>
                    </div>
                    <div className="month-head">
                      <button
                        className="icon-button"
                        aria-label="Previous month"
                        onClick={() => setMonth(shiftMonth(month, -1))}
                      >
                        <ChevronLeft size={18} />
                      </button>
                      <strong>
                        {new Date(month + "-01T00:00:00Z").toLocaleDateString(
                          "en",
                          { month: "long", year: "numeric", timeZone: "UTC" },
                        )}
                      </strong>
                      <button
                        className="icon-button"
                        aria-label="Next month"
                        onClick={() => setMonth(shiftMonth(month, 1))}
                      >
                        <ChevronRight size={18} />
                      </button>
                    </div>
                    <div
                      className="calendar"
                      aria-label="Choose a UTC date to filter attendance"
                    >
                      {["M", "T", "W", "T", "F", "S", "S"].map((day, i) => (
                        <span className="weekday" key={"w" + i}>
                          {day}
                        </span>
                      ))}
                      {monthCells(month).map((day, i) => {
                        const count =
                          calendarRows===null?null:(calendarRows.find((c)=>c.utc_day===day)?.count||0);
                        return day ? (
                          <button
                            key={day}
                            aria-label={
                              day + ", " + (count===null?(calendarError?"unavailable":"loading"):count+" recorded entries")
                            }
                            aria-pressed={
                              filters.start === day && filters.end === day
                            }
                            className={
                              (day === today ? "today " : "") +
                              (count ? "has-records " : "")
                            }
                            onClick={() => {
                              setFilters((current) => ({
                                ...current,
                                start: day,
                                end: day,
                              }));
                              setPage(1);
                              document
                                .getElementById("history")
                                ?.scrollIntoView({ block: "start" });
                            }}
                          >
                            {Number(day.slice(-2))}
                            {count!==null && count>0 && <i />}
                          </button>
                        ) : (
                          <span key={"blank" + i} />
                        );
                      })}
                    </div>
                    <div className="calendar-key">
                      <span>
                        <i />
                        Recorded attendance
                      </span>
                      <span>UTC days</span>
                    </div>
                    <button
                      className="text-button"
                      onClick={() => {
                        setFilters((current) => ({
                          ...current,
                          start: month + "-01",
                          end: new Date(
                            Date.UTC(
                              Number(month.slice(0, 4)),
                              Number(month.slice(5)),
                              0,
                            ),
                          )
                            .toISOString()
                            .slice(0, 10),
                        }));
                        setPage(1);
                      }}
                    >
                      View selected month <ArrowRight size={16} />
                    </button>
                  </section>
                  <section className="privacy-note">
                    <ShieldCheck size={30} />
                    <h3>Recognition needs trust.</h3>
                    <p>
                      Consent, clear records and the right to be forgotten.
                      Built into every step.
                    </p>
                    <button onClick={() => setModal("privacy")}>
                      Understand your data <ArrowRight size={16} />
                    </button>
                  </section>
                </aside>
              </div>
              <section id="people" className="people-section">
                <div className="section-head">
                  <div>
                    <span className="eyebrow">
                      FAMILIAR NAMES, CONSIDERED CAREFULLY
                    </span>
                    <h2>
                      {demo
                        ? "Meet the demo profiles"
                        : "Your people directory"}
                    </h2>
                  </div>
                  <button
                    className="primary"
                    onClick={() => {
                      setEnrollConsent(false);
                      setFiles([]);
                      setModal("register");
                    }}
                  >
                    <UserPlus size={18} />
                    Register with consent
                  </button>
                </div>
                <label className="search-control">
                  <Search size={18} />
                  <input
                    placeholder="Find a profile by name or code"
                    aria-label="Search profiles"
                    value={profileSearch}
                    onChange={(e) => setProfileSearch(e.target.value)}
                  />
                </label>
                <div className="profile-grid">
                  {visibleProfiles.length ? (
                    visibleProfiles.map((p, i) => (
                      <article className="profile-card" key={p.code}>
                        <span className={"avatar avatar-" + (i % 3)}>
                          {p.name
                            .split(" ")
                            .map((n) => n[0])
                            .slice(0, 2)
                            .join("")}
                        </span>
                        <div>
                          <h3>{p.name}</h3>
                          <span className="small">{p.code}</span>
                        </div>
                        <div className="profile-meta">
                          <span className="tag">
                            {demo ? "SYNTHETIC" : "CONSENTED"}
                          </span>
                          <span>
                            {p.sample_count}{" "}
                            {demo ? "texture fixtures" : "local samples"}
                          </span>
                        </div>
                        <button
                          className="text-button"
                          onClick={() => {
                            setForget(p);
                            setConfirmation("");
                            setModal("privacy");
                          }}
                        >
                          Profile & privacy <ArrowRight size={15} />
                        </button>
                      </article>
                    ))
                  ) : (
                    <div className="empty">
                      <Users size={26} />
                      <p>
                        {profileSearch
                          ? "No profiles match your search."
                          : "No profiles registered. Begin with informed consent."}
                      </p>
                    </div>
                  )}
                </div>
              </section>
              <section id="history" className="panel history-panel">
                <div className="section-head">
                  <div>
                    <span className="eyebrow">EVERY ENTRY HAS A SOURCE</span>
                    <h2>Attendance records</h2>
                  </div>
                  <button
                    disabled={
                      busy ||
                      historyLoading ||
                      !history?.total ||
                      history.total > 1000 ||
                      !!historyError
                    }
                    onClick={exportCsv}
                  >
                    <ArrowDownToLine size={18} />
                    Export CSV
                  </button>
                </div>
                <div className="history-filters">
                  <label className="search-control">
                    <Search size={18} />
                    <input
                      aria-label="Search attendance"
                      placeholder="Search name or code"
                      value={filters.search}
                      onChange={(e) => filter("search", e.target.value)}
                    />
                  </label>
                  <label>
                    From · UTC
                    <input
                      type="date"
                      value={filters.start}
                      onChange={(e) => filter("start", e.target.value)}
                    />
                  </label>
                  <label>
                    To · UTC
                    <input
                      type="date"
                      value={filters.end}
                      onChange={(e) => filter("end", e.target.value)}
                    />
                  </label>
                  <label>
                    Source
                    <select
                      value={filters.source}
                      onChange={(e) => filter("source", e.target.value)}
                    >
                      <option value="">All sources</option>
                      <option value="synthetic_demo">Synthetic demo</option>
                      <option value="webcam">Local webcam</option>
                      <option value="consented_photo">Consented photo</option>
                    </select>
                  </label>
                  <button
                    className="text-button"
                    onClick={() => {
                      setFilters(initialFilters);
                      setPage(1);
                    }}
                  >
                    Reset
                  </button>
                </div>
                {historyError && (
                  <div role="alert" className="error">
                    {historyError}
                  </div>
                )}
                {history && history.total > 1000 && (
                  <p className="error">
                    Export is limited to 1,000 entries. Narrow your filters;
                    records will not be silently truncated.
                  </p>
                )}
                <div className="table-scroll" aria-busy={historyLoading}>
                  <table>
                    <thead>
                      <tr>
                        <th>Person</th>
                        <th>UTC date / time</th>
                        <th>Source</th>
                        <th>
                          LBPH distance{" "}
                          <span title="Native dissimilarity score. Lower is better; this is not confidence.">
                            ⓘ
                          </span>
                        </th>
                        <th>Entry</th>
                      </tr>
                    </thead>
                    <tbody>
                      {!historyLoading &&
                        history?.items.map((row) => (
                          <tr key={row.student_code + row.utc_day}>
                            <td>
                              <strong>{row.name}</strong>
                              <span className="small">{row.student_code}</span>
                            </td>
                            <td>
                              {row.utc_day}
                              <span className="small">
                                {row.recorded_at_utc.slice(11, 19)} UTC
                              </span>
                            </td>
                            <td>
                              <span
                                className={
                                  "source " +
                                  (row.source === "synthetic_demo"
                                    ? "synthetic"
                                    : "")
                                }
                              >
                                {sourceLabel(row.source)}
                              </span>
                            </td>
                            <td>
                              {row.distance === null
                                ? "Not applicable"
                                : row.distance.toFixed(2)}
                            </td>
                            <td>
                              <span className="recorded">
                                <Check size={14} />
                                Recorded
                              </span>
                            </td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                  {historyLoading ? (
                    <div className="empty">Loading attendance records…</div>
                  ) : !history?.items.length && !historyError ? (
                    <div className="empty">
                      <LayoutGrid size={26} />
                      <h3>A clear start.</h3>
                      <p>
                        No attendance matches these filters.
                        {demo
                          ? " Record a labelled synthetic check-in above to try the workflow."
                          : ""}
                      </p>
                    </div>
                  ) : null}
                </div>
                <div className="pagination">
                  <span>
                    {history?.total || 0} matching {(history?.total||0)===1?'entry':'entries'} · Page {page} · UTC
                    timestamps
                  </span>
                  <div>
                    <button
                      aria-label="Previous page"
                      disabled={page <= 1 || historyLoading}
                      onClick={() => setPage((v) => v - 1)}
                    >
                      <ChevronLeft size={16} />
                    </button>
                    <button
                      aria-label="Next page"
                      disabled={
                        historyLoading ||
                        !history ||
                        page * history.page_size >= history.total
                      }
                      onClick={() => setPage((v) => v + 1)}
                    >
                      <ChevronRight size={16} />
                    </button>
                  </div>
                </div>
              </section>
            </>
          )}
          <footer>
            <span>
              presence. <span>LOCAL RECORDS. HUMAN REVIEW.</span>
            </span>
            <button
              className="text-button"
              onClick={() => setModal("settings")}
            >
              <CircleHelp size={16} />
              Methods & limitations
            </button>
          </footer>
        </main>
      </div>
      {modal && (
        <Modal
          title={
            modal === "workspace"
              ? "Choose your workspace"
              : modal === "register"
                ? "Registration begins with consent"
                : modal === "settings"
                  ? "Recognition settings & methods"
                  : "Your data. Your decision."
          }
          onClose={() => {
            if (!busy) setModal(null);
          }}
        >
          {error && (
            <div className="error" role="alert">
              {error}
            </div>
          )}
          {modal === "workspace" && (
            <>
              <p>
                {demo
                  ? "Private mode opens the existing protected local registry. No camera starts automatically."
                  : "Demo mode uses an isolated in-memory synthetic registry. No biometric processing is performed."}
              </p>
              {demo && (
                <label className="check-label">
                  <input
                    type="checkbox"
                    checked={workspaceConsent}
                    onChange={(e) => setWorkspaceConsent(e.target.checked)}
                  />
                  I am authorized to open the private workspace and understand
                  that local biometric records are sensitive personal data.
                </label>
              )}
              <button
                className="primary"
                disabled={busy || running || (demo && !workspaceConsent)}
                onClick={changeWorkspace}
              >
                {busy
                  ? "Opening…"
                  : demo
                    ? "Open private workspace"
                    : "Open synthetic demonstration"}
              </button>
            </>
          )}
          {modal === "register" &&
            (demo ? (
              <>
                <div className="info">
                  Real face registration is available only in the private
                  workspace. Demo fixtures are generated textures and cannot
                  establish recognition accuracy.
                </div>
                <button
                  className="primary"
                  onClick={() => {
                    setWorkspaceConsent(false);
                    setModal("workspace");
                  }}
                >
                  Review private workspace consent <ArrowRight size={16} />
                </button>
              </>
            ) : (
              <form onSubmit={enroll}>
                <p>
                  Provide 5–20 distinct, clear photographs of the same
                  consenting person. Each photo must contain exactly one
                  detected face. Only normalized grayscale face crops are
                  retained in protected local SQLite.
                </p>
                <label>
                  Person code
                  <input
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    required
                    maxLength={32}
                    pattern="[A-Za-z0-9_-]+"
                    autoComplete="off"
                  />
                </label>
                <label>
                  Display name
                  <input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                    maxLength={80}
                    autoComplete="off"
                  />
                </label>
                <label>
                  5–20 photographs · ≤8 MB each / ≤50 MB total
                  <input
                    type="file"
                    multiple
                    accept="image/jpeg,image/png"
                    onChange={(e) => setFiles(Array.from(e.target.files || []))}
                  />
                </label>
                <span className="small">
                  {files.length} selected · no raw full photographs saved
                </span>
                <label className="check-label">
                  <input
                    type="checkbox"
                    checked={enrollConsent}
                    onChange={(e) => setEnrollConsent(e.target.checked)}
                  />
                  I have this person's explicit informed consent to store local
                  face templates and attendance records.
                </label>
                <button
                  className="primary"
                  disabled={
                    busy ||
                    !enrollConsent ||
                    files.length < 5 ||
                    files.length > 20 ||
                    !code.trim() ||
                    !name.trim()
                  }
                >
                  {busy
                    ? "Validating photographs…"
                    : "Validate & register locally"}
                </button>
              </form>
            ))}
          {modal === "settings" && (
            <>
              <div className="info">
                OpenCV Haar localization + CPU-only LBPH matching. No liveness
                or anti-spoofing protection. Never use this as sole access
                control or punitive evidence.
              </div>
              <label>
                Maximum LBPH distance: <strong>{threshold}</strong>
                <input
                  type="range"
                  min="0"
                  max="150"
                  value={threshold}
                  onChange={(e) => setThreshold(Number(e.target.value))}
                  disabled={running}
                />
              </label>
              <p className="small">
                Lower is stricter. Default 55 is an unvalidated educational
                heuristic, not a probability or validated false-match rate. This
                setting applies to your next camera or photo request.
              </p>
              <p>
                Lighting, pose, occlusion, demographic variation and photographs
                of people may cause errors. Unknown faces remain unmarked.
                Review records and provide a non-biometric attendance
                alternative.
              </p>
              <button onClick={() => setThreshold(55)} disabled={running}>
                Restore default distance 55
              </button>
              <p className="small">
                Camera 0–2, bounded 10-second scans. Camera availability is
                checked only on request. Physical hardware verification is not
                implied by this interface.
              </p>
            </>
          )}
          {modal === "privacy" && (
            <>
              <p>
                Templates and attendance stay in the protected private store.
                Full photographs are processed in memory. Unknown-face images
                are not saved. Filesystem permissions are not encryption against
                an administrator or malware.
              </p>
              <label>
                Profile
                <select
                  value={forget?.code || ""}
                  onChange={(e) => {
                    setForget(
                      profiles.find((p) => p.code === e.target.value) || null,
                    );
                    setConfirmation("");
                  }}
                >
                  <option value="">Select a profile</option>
                  {profiles.map((p) => (
                    <option key={p.code} value={p.code}>
                      {p.name} · {p.code}
                    </option>
                  ))}
                </select>
              </label>
              {forget && (
                <>
                  <div className="profile-details">
                    <strong>{forget.name}</strong>
                    <p>
                      {forget.code} · {forget.sample_count}{" "}
                      {demo
                        ? "generated texture samples"
                        : "local face samples"}
                    </p>
                    <p>Consent timestamp: {forget.consented_at}</p>
                  </div>
                  <p className="warning">
                    Forget permanently removes this profile's stored crops and
                    associated attendance history. This cannot be undone.
                  </p>
                  <label>
                    Type <strong>{forget.code}</strong> exactly to confirm
                    <input
                      value={confirmation}
                      onChange={(e) => setConfirmation(e.target.value)}
                      autoComplete="off"
                    />
                  </label>
                  <button
                    className="danger"
                    disabled={busy || running || confirmation !== forget.code}
                    onClick={() =>
                      act(
                        () =>
                          api("/profiles/" + encodeURIComponent(forget.code), {
                            method: "DELETE",
                            body: JSON.stringify({ confirmation }),
                          }).then(()=>{setRecognition(null);setPreview('')}),
                        "Profile and associated attendance removed.",
                        true,
                      )
                    }
                  >
                    Forget {forget.code}
                  </button>
                </>
              )}
              <hr />
              <button
                disabled={busy || running}
                onClick={() =>
                  act(
                    () => api("/session", { method: "DELETE" }),
                    "Session closed. Temporary camera data cleared.",
                    true,
                  )
                }
              >
                Close local session & clear temporary data
              </button>
              <p className="small">
                Closing a session releases its resources. It does not delete the
                private registry.
              </p>
            </>
          )}
        </Modal>
      )}
    </>
  );
}
