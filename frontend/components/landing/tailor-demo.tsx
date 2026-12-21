"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

// Marketing demo only: one bullet is rewritten to cover a job requirement.
// The numbers are an example, the app itself shows only what the AI returns.

const PRE = "Developed ";
const KEY = "FastAPI";
const POST = " middleware for a multi-tenant chatbot with streaming responses.";
const FULL = PRE + KEY + POST;
const TOTAL = 9;

type Phase = "idle" | "focus" | "strike" | "typing" | "actions" | "pressed" | "accepted";

const HOLD: Record<Exclude<Phase, "typing">, number> = {
  idle: 1200,
  focus: 600,
  strike: 700,
  actions: 900,
  pressed: 250,
  accepted: 2600,
};
const NEXT: Record<Phase, Phase> = {
  idle: "focus",
  focus: "strike",
  strike: "typing",
  typing: "actions",
  actions: "pressed",
  pressed: "accepted",
  accepted: "idle",
};

const REDUCED = "(prefers-reduced-motion: reduce)";

function useReducedMotion() {
  return useSyncExternalStore(
    (cb) => {
      const m = window.matchMedia(REDUCED);
      m.addEventListener("change", cb);
      return () => m.removeEventListener("change", cb);
    },
    () => window.matchMedia(REDUCED).matches,
    () => false,
  );
}

function useDemo() {
  const reduced = useReducedMotion();
  const [phase, setPhase] = useState<Phase>("idle");
  const [typed, setTyped] = useState(0);
  const pausedRef = useRef(false);
  const hover = (on: boolean) => {
    pausedRef.current = on;
  };

  useEffect(() => {
    if (reduced) return;
    let timer: ReturnType<typeof setTimeout>;
    let p: Phase = "idle";
    let n = 0;
    const tick = () => {
      if (pausedRef.current) {
        timer = setTimeout(tick, 100);
        return;
      }
      if (p === "typing") {
        n = Math.min(n + 2, FULL.length);
        setTyped(n);
        if (n < FULL.length) {
          timer = setTimeout(tick, 50);
          return;
        }
      }
      p = NEXT[p];
      if (p === "idle") {
        n = 0;
        setTyped(0);
      }
      setPhase(p);
      timer = setTimeout(tick, p === "typing" ? 50 : HOLD[p]);
    };
    timer = setTimeout(tick, HOLD.idle);
    return () => clearTimeout(timer);
  }, [reduced]);

  // reduced motion: show the finished rewrite, no loop
  if (reduced) return { phase: "accepted" as Phase, typed: FULL.length, hover };
  return { phase, typed, hover };
}

function Typed({ n }: { n: number }) {
  const s = FULL.slice(0, n);
  const a = PRE.length;
  const b = a + KEY.length;
  return (
    <>
      {s.slice(0, a)}
      {s.length > a && <strong className="font-semibold">{s.slice(a, b)}</strong>}
      {s.length > b && s.slice(b)}
    </>
  );
}

function Req({ state, children }: { state: "ok" | "no" | "focus"; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        "rounded-[5px] whitespace-nowrap transition-[background,color,box-shadow] duration-400",
        state === "ok" && "bg-ok-soft px-[5px] text-ok",
        state === "no" && "px-px shadow-[inset_0_-1.5px_0_#c4cad1]",
        state === "focus" && "bg-white px-[5px] text-foreground shadow-[inset_0_0_0_1.5px_var(--primary)]",
      )}
    >
      {children}
      {state === "ok" && <Check aria-hidden className="ml-1 inline size-3 -translate-y-px" strokeWidth={3} />}
    </span>
  );
}

export function TailorDemo() {
  const { phase, typed, hover } = useDemo();
  const active = phase !== "idle";
  const rewriting = ["typing", "actions", "pressed", "accepted"].includes(phase);
  const covered = phase === "accepted";
  const count = covered ? 6 : 5;

  return (
    <figure
      aria-label="Example: a resume bullet rewritten to match a job requirement"
      onMouseEnter={() => hover(true)}
      onMouseLeave={() => hover(false)}
      className="overflow-hidden rounded-xl border border-border bg-white shadow-[0_1px_2px_rgba(16,24,40,.04),0_24px_56px_-24px_rgba(16,24,40,.18)]"
    >
      <div className="flex h-12 items-center justify-between gap-4 border-b border-border px-5 text-[13.5px]">
        <span className="font-semibold text-[#2b2f37]">
          Tailor to a job <span className="ml-2 font-medium text-muted-foreground">Example</span>
        </span>
        <span className="flex items-center gap-2.5 font-medium text-muted-foreground">
          <span>
            <b className="font-bold text-foreground tabular-nums">{count}</b> of {TOTAL} covered
          </span>
          <span className="hidden h-1.5 w-[88px] overflow-hidden rounded-full bg-tint sm:block">
            <span
              className="block h-full rounded-full bg-primary transition-[width] duration-500"
              style={{ width: `${(count / TOTAL) * 100}%` }}
            />
          </span>
        </span>
      </div>

      <div className="grid md:grid-cols-[5fr_7fr]">
        <div className="border-b border-border bg-[#fafbfa] p-5 md:border-r md:border-b-0 md:p-7">
          <p className="text-base font-bold tracking-[-0.01em]">Senior Backend Engineer</p>
          <p className="mt-0.5 text-[13.5px] text-muted-foreground">Fintech, remote</p>
          <p className="mt-4 text-[14.5px] leading-[1.75] text-[#2b2f37]">
            Build and run <Req state="ok">Python</Req> services with{" "}
            <Req state={covered ? "ok" : active ? "focus" : "no"}>FastAPI</Req> and{" "}
            <Req state="ok">PostgreSQL</Req>. Own <Req state="ok">CI/CD</Req> with{" "}
            <Req state="ok">Docker</Req> and <Req state="no">Kubernetes</Req>. Work with
            event-driven systems (<Req state="no">Kafka</Req>) and observability (
            <Req state="no">OpenTelemetry</Req>). <Req state="ok">Mentor</Req> junior engineers.
          </p>
        </div>

        <div className="p-5 font-paper text-[#1d2433] md:px-8 md:py-7">
          <div className="flex flex-col justify-between gap-x-3 text-sm sm:flex-row">
            <b className="font-bold">AI Application Developer, Smart Contents Nepal</b>
            <span className="text-muted-foreground">Jul 2025 to Present</span>
          </div>
          <p className="text-[13px] text-muted-foreground italic">Kathmandu, Nepal</p>
          <ul className="mt-2.5 ml-[18px] list-disc text-sm leading-[1.6]">
            <li className="py-[3px]">Built a LangGraph business plan generator with live web search.</li>
            <li
              className={cn(
                "rounded py-[3px] transition-[background,box-shadow] duration-300",
                active && "bg-tint shadow-[0_0_0_5px_var(--tint)]",
              )}
            >
              {rewriting ? (
                <span className="text-ok">
                  <Typed n={typed} />
                  {phase === "typing" && (
                    <span
                      aria-hidden
                      className="ml-px inline-block h-[1em] w-[1.5px] translate-y-[2px] bg-primary motion-safe:animate-[caret-blink_1s_steps(1)_infinite]"
                    />
                  )}
                </span>
              ) : (
                <span
                  className={cn(
                    "transition-[opacity,color] duration-450",
                    phase === "strike" && "text-muted-foreground line-through decoration-[#b4361f] opacity-55",
                  )}
                >
                  Built middleware for a multi-tenant chatbot.
                </span>
              )}
            </li>
            <li className="py-[3px]">Conducted code reviews and set coding standards for the AI team.</li>
          </ul>

          <div
            className={cn(
              "mt-2 ml-2.5 flex h-[30px] items-center gap-2 font-sans transition-[opacity,transform] duration-300",
              ["actions", "pressed", "accepted"].includes(phase) ? "opacity-100" : "-translate-y-0.5 opacity-0",
            )}
          >
            {covered ? (
              <span className="flex items-center gap-1.5 text-[13px] font-semibold text-ok">
                <Check aria-hidden className="size-3.5" strokeWidth={2.5} />
                Accepted
              </span>
            ) : (
              <>
                <span
                  className={cn(
                    "inline-flex h-[30px] items-center rounded-lg px-3 text-[13px] font-semibold text-white",
                    phase === "pressed" ? "bg-ok" : "bg-primary",
                  )}
                >
                  Accept
                </span>
                <span className="inline-flex h-[30px] items-center rounded-lg bg-secondary px-3 text-[13px] font-semibold text-secondary-foreground">
                  Skip
                </span>
              </>
            )}
          </div>

          <div className="mt-[18px] rounded-[10px] border border-border px-3.5 py-3 text-[13.5px] leading-[1.55]">
            Containerized the API and workers with Docker{" "}
            <strong className="font-semibold text-ok">and Kubernetes</strong>.
            <div className="mt-2.5 flex flex-col items-start justify-between gap-3 font-sans sm:flex-row sm:items-center">
              <span className="inline-flex h-[26px] items-center rounded-full bg-warn-soft px-2.5 text-[12.5px] font-semibold text-warn">
                Adds: kubernetes, only if true
              </span>
              <span className="flex gap-1.5" aria-hidden>
                <span className="inline-flex h-7 items-center rounded-[7px] bg-primary px-2.5 text-[12.5px] font-semibold text-white">
                  Accept
                </span>
                <span className="inline-flex h-7 items-center rounded-[7px] bg-secondary px-2.5 text-[12.5px] font-semibold text-secondary-foreground">
                  Skip
                </span>
              </span>
            </div>
          </div>
        </div>
      </div>
    </figure>
  );
}
