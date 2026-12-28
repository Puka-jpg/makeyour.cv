"use client";

import { useState } from "react";
import { Check } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import type { Profile, Requirement, Suggestion } from "@/lib/types";
import { cn } from "@/lib/utils";
import { aiErrorMessage } from "./ai-errors";

type ListItem = { id: string; achievements?: string[] | null; highlights?: string[] | null };
type Decision = "accepted" | "skipped";

const ENDPOINT: Record<Suggestion["section"], string> = {
  summary: "/api/summary/",
  experience: "/api/experiences/",
  project: "/api/projects/",
};

function where(s: Suggestion, profile: Profile) {
  const bullet = s.index != null ? `, bullet ${s.index + 1}` : "";
  if (s.section === "summary") return { name: "Summary", rest: "" };
  if (s.section === "experience") {
    const e = profile.experiences.find((x) => x.id === s.item_id);
    return { name: e?.company_name ?? "Experience", rest: bullet };
  }
  const p = profile.projects.find((x) => x.id === s.item_id);
  return { name: p?.project_name ?? "Project", rest: bullet };
}

function escapeRe(s: string) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

// marks the words the backend flagged as new to this part of the resume
function Flagged({ text, terms }: { text: string; terms: string[] }) {
  if (!terms.length) return <>{text}</>;
  const re = new RegExp(`(${terms.map(escapeRe).join("|")})`, "gi");
  return (
    <>
      {text.split(re).map((part, i) =>
        i % 2 ? (
          <mark key={i} className="rounded-[3px] bg-tint-strong px-0.5 font-semibold text-ok">
            {part}
          </mark>
        ) : (
          part
        ),
      )}
    </>
  );
}

// the job's main asks, marked when the resume already shows them
function JobAsks({ asks }: { asks: Requirement[] }) {
  const shown = asks.filter((a) => a.covered).length;
  return (
    <section aria-labelledby="job-asks" className="mb-9">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 id="job-asks" className="text-[17px] font-bold tracking-[-0.02em]">
          What this job asks for
        </h2>
        <span className="flex items-center gap-2.5 text-[13px] font-medium text-muted-foreground">
          <span>
            <b className="font-bold text-foreground tabular-nums">{shown}</b> of {asks.length} on your resume
          </span>
          <span className="hidden h-1.5 w-[88px] overflow-hidden rounded-full bg-tint sm:block">
            <span className="block h-full rounded-full bg-primary" style={{ width: `${(shown / asks.length) * 100}%` }} />
          </span>
        </span>
      </div>
      <ul className="flex flex-wrap gap-2">
        {asks.map((a) => (
          <li
            key={a.term}
            aria-label={a.covered ? `${a.term}, on your resume` : `${a.term}, not on your resume`}
            className={cn(
              "inline-flex h-8 items-center gap-1 rounded-lg px-3 text-[13.5px] font-semibold",
              a.covered ? "bg-ok-soft text-ok" : "text-muted-foreground shadow-[inset_0_0_0_1.5px_var(--border)]",
            )}
          >
            {a.term}
            {a.covered && <Check aria-hidden className="size-3.5" strokeWidth={3} />}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function TailorView({
  profile,
  onApplied,
  outOfAi,
}: {
  profile: Profile;
  onApplied: () => void;
  outOfAi: boolean;
}) {
  const [jd, setJd] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<Suggestion[] | null>(null);
  const [asks, setAsks] = useState<Requirement[]>([]);
  const [decisions, setDecisions] = useState<Record<number, Decision>>({});
  const [applying, setApplying] = useState<number | null>(null);

  function reset() {
    setSuggestions(null);
    setAsks([]);
    setDecisions({});
    setError(null);
  }

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const data = await api<{ suggestions: Suggestion[]; requirements: Requirement[] }>("/api/ai/tailor", {
        method: "POST",
        json: { job_description: jd },
      });
      setSuggestions(data.suggestions);
      setAsks(data.requirements);
      setDecisions({});
      onApplied(); // usage count changed
    } catch (err) {
      setError(aiErrorMessage(err));
      onApplied(); // a timeout may still have used one
    } finally {
      setBusy(false);
    }
  }

  async function accept(i: number, s: Suggestion) {
    setApplying(i);
    try {
      if (s.section === "summary") {
        await api(ENDPOINT.summary, { method: "PUT", json: { summary_text: s.suggested } });
      } else if (s.field === "description") {
        await api(`${ENDPOINT[s.section]}${s.item_id}`, {
          method: "PUT",
          json: { description: s.suggested },
        });
      } else {
        // re-read so two accepts on one item don't overwrite each other
        const fresh = await api<Profile>("/api/profile");
        const list: ListItem[] = s.section === "experience" ? fresh.experiences : fresh.projects;
        const item = list.find((x) => x.id === s.item_id);
        const field = s.field as "achievements" | "highlights";
        const bullets = [...(item?.[field] ?? [])];
        // bullets may have moved since the suggestion was made, so find it by its text
        const at = bullets[s.index ?? -1] === s.original ? s.index! : bullets.indexOf(s.original);
        if (!item || at < 0) {
          throw new Error("bullet no longer exists");
        }
        bullets[at] = s.suggested;
        await api(`${ENDPOINT[s.section]}${s.item_id}`, { method: "PUT", json: { [field]: bullets } });
      }
      setDecisions((d) => ({ ...d, [i]: "accepted" }));
      onApplied();
    } catch {
      toast.error("Could not apply this change. It may have been edited already.");
    } finally {
      setApplying(null);
    }
  }

  const accepted = Object.values(decisions).filter((d) => d === "accepted").length;
  const skipped = Object.values(decisions).filter((d) => d === "skipped").length;

  return (
    <div className="grid min-h-[calc(100dvh-116px)] md:grid-cols-[420px_1fr]">
      <aside className="bg-field px-5 pt-7 pb-8 text-white md:px-9 md:pt-9 md:pb-24">
        {!suggestions ? (
          <div className="space-y-4">
            <Label htmlFor="jd" className="text-[26px] leading-tight font-extrabold tracking-[-0.035em] text-white">
              Paste the job ad
            </Label>
            <Textarea
              id="jd"
              value={jd}
              onChange={(e) => setJd(e.target.value)}
              rows={12}
              placeholder="The full job post"
              disabled={busy}
              className="bg-background text-foreground focus-visible:border-white"
            />
            {error && (
              <p role="alert" className="rounded-[9px] bg-background px-3 py-2 text-sm font-medium text-destructive">
                {error}
              </p>
            )}
            <Button
              onClick={run}
              disabled={busy || outOfAi || jd.trim().length < 50}
              size="lg"
              className="w-full bg-background text-field hover:bg-tint"
            >
              {busy ? "Reading the job..." : "Get suggestions"}
            </Button>
            <p className="text-[13px] text-white/80">
              {outOfAi ? "No AI uses left today. They reset tomorrow." : "Uses one AI use. Nothing changes until you accept."}
            </p>
          </div>
        ) : (
          <div>
            <p className="text-[26px] leading-tight font-extrabold tracking-[-0.035em]">Job ad</p>
            <p className="mt-4 line-clamp-[12] text-[14px] leading-relaxed whitespace-pre-line text-white/85">{jd}</p>
            <Button onClick={reset} variant="outline" size="sm" className="mt-7 border-white bg-transparent text-white hover:bg-white/10 hover:text-white">
              Paste a different job
            </Button>
          </div>
        )}
      </aside>

      <div className="max-w-[900px] px-4 pt-6 pb-24 md:px-12 md:pt-8">
        {asks.length > 0 && <JobAsks asks={asks} />}
        {!suggestions ? (
          <p className="text-muted-foreground">
            {busy ? "Reading the job and your resume. About 20 seconds." : "Suggested edits show here."}
          </p>
        ) : suggestions.length === 0 ? (
          <p className="text-muted-foreground">No honest edits for this job. It asks for things your resume does not show yet.</p>
        ) : (
          <>
            <div className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-1">
              <h2 className="text-[30px] leading-none font-extrabold tracking-[-0.04em]">
                {suggestions.length} suggested {suggestions.length === 1 ? "edit" : "edits"}
              </h2>
              <span className="text-[13px] font-semibold text-muted-foreground">
                {accepted} accepted, {skipped} skipped
              </span>
            </div>
            <ul className="flex flex-col gap-3.5">
              {suggestions.map((s, i) => {
                const d = decisions[i];
                const w = where(s, profile);
                const warn = s.added_terms.length > 0;
                return (
                  <li
                    key={i}
                    className={cn(
                      "rounded-[14px] bg-background px-5 py-5 shadow-[inset_0_0_0_1px_var(--border)] md:px-[22px]",
                      d === "accepted" && "shadow-[inset_0_0_0_1.5px_var(--ok)]",
                      d === "skipped" && "opacity-50",
                    )}
                  >
                    <p className="mb-3.5 text-[13px] font-medium text-muted-foreground">
                      <b className="font-semibold text-foreground">{w.name}</b>
                      {w.rest}
                    </p>
                    <div className="grid gap-3 md:grid-cols-2">
                      <div className="rounded-[10px] bg-fill px-3.5 py-3 text-[14.5px] leading-normal text-[#2b2f37]">
                        <span className="mb-1 block text-xs font-bold text-muted-foreground">Now</span>
                        {s.original || <i>Empty</i>}
                      </div>
                      <div className="rounded-[10px] bg-tint px-3.5 py-3 text-[14.5px] leading-normal">
                        <span className="mb-1 block text-xs font-bold text-ok">Suggested</span>
                        <Flagged text={s.suggested} terms={s.added_terms} />
                      </div>
                    </div>
                    {s.reason && <p className="mt-3 text-[13.5px] text-[#2b2f37]">{s.reason}</p>}
                    {warn && (
                      <p
                        role="note"
                        className="mt-3 flex items-start gap-2.5 rounded-[9px] bg-warn-soft px-3 py-2.5 text-[13.5px] font-medium text-warn"
                      >
                        <span
                          aria-hidden
                          className="mt-px grid size-[18px] shrink-0 place-items-center rounded-full bg-warn text-xs font-extrabold text-white"
                        >
                          !
                        </span>
                        <span>
                          <b className="font-bold">Adds {s.added_terms.join(", ")}.</b> Not in this part of your
                          resume. True for you?
                        </span>
                      </p>
                    )}
                    <div className="mt-4 flex items-center justify-end gap-2">
                      {d === "accepted" ? (
                        <span className="mr-auto flex items-center gap-1.5 text-sm font-semibold text-ok">
                          <Check aria-hidden className="size-4" strokeWidth={2.5} />
                          Accepted
                        </span>
                      ) : d === "skipped" ? (
                        <span className="mr-auto text-sm text-muted-foreground">Skipped</span>
                      ) : (
                        <>
                          <Button
                            variant="outline"
                            className="border-[1.5px] border-foreground"
                            onClick={() => setDecisions((x) => ({ ...x, [i]: "skipped" }))}
                            disabled={applying !== null}
                          >
                            Skip
                          </Button>
                          <Button onClick={() => accept(i, s)} disabled={applying !== null}>
                            {applying === i ? "Applying..." : warn ? "Accept anyway" : "Accept"}
                          </Button>
                        </>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </div>
    </div>
  );
}
