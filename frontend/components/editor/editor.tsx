"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { FileUp } from "lucide-react";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import {
  isProfileEmpty,
  useAiUsage,
  useProfile,
  useRefreshProfile,
  useRefreshUsage,
} from "@/lib/queries";
import type { Profile } from "@/lib/types";
import { cn } from "@/lib/utils";
import { AccountMenu } from "./account-menu";
import { DownloadButton, PreviewPane, usePdf } from "./preview";
import { SectionPanel, sectionItems } from "./section-panel";
import { SECTIONS, type SectionConfig } from "./sections";
import { TailorView } from "./tailor-view";
import { UploadDialog } from "./upload-dialog";

type Tab = { key: string; label: string; sections: string[] };

const TABS: Tab[] = [
  { key: "contact", label: "Contact", sections: ["personal"] },
  { key: "summary", label: "Summary", sections: ["summary"] },
  { key: "experience", label: "Experience", sections: ["experience"] },
  { key: "education", label: "Education", sections: ["education"] },
  { key: "projects", label: "Projects", sections: ["projects"] },
  { key: "skills", label: "Skills", sections: ["skills"] },
  { key: "more", label: "More", sections: ["certifications", "publications", "custom"] },
];
const TAILOR = "tailor";

const byKey = Object.fromEntries(SECTIONS.map((s) => [s.key, s])) as Record<string, SectionConfig>;

function tabCount(tab: Tab, profile: Profile) {
  const lists = tab.sections.map((k) => byKey[k]).filter((c) => !c.single);
  if (!lists.length) return null;
  return lists.reduce((n, c) => n + sectionItems(c, profile).length, 0);
}

function AiMeter({ left, limit }: { left: number; limit: number }) {
  return (
    <span
      className="flex items-center gap-2.5 text-[13px] font-medium whitespace-nowrap text-[#2b2f37]"
      title="AI uses left today, they reset every day"
    >
      <span aria-hidden className="flex gap-[3px]">
        {Array.from({ length: limit }, (_, i) => (
          <i key={i} className={cn("h-1.5 w-3.5 rounded-[2px]", i < left ? "bg-primary" : "bg-tint-strong")} />
        ))}
      </span>
      <span>
        {left} <span className="max-md:hidden">AI</span> left
      </span>
    </span>
  );
}

export function Editor() {
  const { status, user } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const authed = status === "authed";

  const profile = useProfile(authed);
  const usage = useAiUsage(authed);
  const refreshProfile = useRefreshProfile();
  const refreshUsage = useRefreshUsage();

  const [uploadOpen, setUploadOpen] = useState(params.get("upload") === "1");
  const [tab, setTab] = useState("contact");
  const [pane, setPane] = useState<"edit" | "preview">("edit");

  useEffect(() => {
    if (status === "anon") router.replace(`/login?next=${encodeURIComponent("/editor")}`);
  }, [status, router]);

  if (!authed || profile.isPending || profile.isError) {
    return (
      <div className="flex flex-1 items-center justify-center text-muted-foreground">
        {profile.isError ? "Could not load your resume. Refresh to try again." : "Loading your resume..."}
      </div>
    );
  }

  return (
    <Workspace
      profile={profile.data}
      version={profile.dataUpdatedAt}
      left={usage.data ? Math.max(usage.data.limit - usage.data.used, 0) : null}
      limit={usage.data?.limit ?? 0}
      userName={`${user?.first_name ?? ""} ${user?.last_name ?? ""}`.trim()}
      tab={tab}
      setTab={setTab}
      pane={pane}
      setPane={setPane}
      uploadOpen={uploadOpen}
      setUpload={(open) => {
        setUploadOpen(open);
        // drop ?upload=1 so a reload does not reopen the dialog
        if (!open && params.get("upload")) router.replace("/editor", { scroll: false });
      }}
      onChanged={() => {
        refreshProfile();
        refreshUsage();
      }}
    />
  );
}

// split out so the PDF hook only mounts once the profile is loaded
function Workspace({
  profile,
  version,
  left,
  limit,
  userName,
  tab,
  setTab,
  pane,
  setPane,
  uploadOpen,
  setUpload,
  onChanged,
}: {
  profile: Profile;
  version: number;
  left: number | null;
  limit: number;
  userName: string;
  tab: string;
  setTab: (t: string) => void;
  pane: "edit" | "preview";
  setPane: (p: "edit" | "preview") => void;
  uploadOpen: boolean;
  setUpload: (open: boolean) => void;
  onChanged: () => void;
}) {
  const empty = isProfileEmpty(profile);
  const outOfAi = left === 0;
  const name = profile.personal_info?.full_name || userName;
  const fileName = `${(name || "resume").replace(/\s+/g, "_")}_CV.pdf`;
  const pdf = usePdf(version, empty, fileName);
  const tailoring = tab === TAILOR;
  const current = TABS.find((t) => t.key === tab);

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center justify-between gap-4 border-b border-border px-4 md:h-16 md:px-6">
        <div className="flex min-w-0 items-center gap-5">
          <Logo compact />
          <span aria-hidden className="h-6 w-px bg-border max-md:hidden" />
          <span className="truncate text-[15px] font-semibold max-md:hidden">{name || "Your resume"}</span>
        </div>
        <div className="flex items-center gap-3">
          {left !== null && <AiMeter left={left} limit={limit} />}
          <Button variant="outline" size="sm" onClick={() => setUpload(true)} disabled={outOfAi} aria-label="Import CV">
            <FileUp aria-hidden />
            <span className="max-md:hidden">Import CV</span>
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setTab(TAILOR)}
            disabled={empty}
            title={empty ? "Add your experience first" : undefined}
            className="max-md:hidden"
          >
            Tailor to a job
          </Button>
          <AccountMenu />
        </div>
      </header>

      <nav
        aria-label="Sections"
        className="flex items-stretch gap-1 overflow-x-auto border-b border-border px-2 [scrollbar-width:none] md:px-6"
      >
        {[...TABS, { key: TAILOR, label: "Job match", sections: [] }].map((t) => {
          const count = t.key === TAILOR ? null : tabCount(t, profile);
          const on = t.key === tab;
          return (
            <button
              key={t.key}
              type="button"
              aria-current={on ? "page" : undefined}
              onClick={() => setTab(t.key)}
              disabled={t.key === TAILOR && empty}
              className={cn(
                "relative flex h-[52px] shrink-0 items-center gap-2 px-3.5 text-[14.5px] font-semibold whitespace-nowrap text-muted-foreground hover:text-foreground disabled:opacity-50",
                on && "text-foreground after:absolute after:inset-x-2.5 after:-bottom-px after:h-[3px] after:rounded-t-[3px] after:bg-primary",
              )}
            >
              {t.label}
              {!!count && (
                <span className="rounded-full bg-tint px-[7px] py-px text-xs font-bold text-ok">{count}</span>
              )}
            </button>
          );
        })}
        <span className="flex-1" />
        <span className="flex items-center pl-3 max-md:hidden">
          <DownloadButton pdf={pdf} className="h-8 px-3 text-[13px]" />
        </span>
      </nav>

      <div className={cn(!tailoring && "hidden")}>
        <TailorView profile={profile} onApplied={onChanged} outOfAi={outOfAi} />
      </div>

      {!tailoring && current && (
        <div className="grid flex-1 md:h-[calc(100dvh-117px)] md:grid-cols-[minmax(440px,560px)_1fr]">
          <div
            className={cn(
              "px-4 pt-5 pb-32 md:overflow-y-auto md:border-r md:border-border md:px-8 md:pt-7 md:pb-24",
              pane === "preview" && "max-md:hidden",
            )}
          >
            {empty && (
              <div className="mb-8 rounded-xl bg-tint p-5">
                <p className="text-lg font-bold">Start with the CV you have</p>
                <p className="mt-1 text-[14px] text-muted-foreground">We fill in the sections from your PDF.</p>
                <Button className="mt-4" onClick={() => setUpload(true)} disabled={outOfAi}>
                  <FileUp aria-hidden />
                  Import CV
                </Button>
              </div>
            )}
            {current.sections.map((k) => (
              <SectionPanel
                key={k}
                config={byKey[k]}
                profile={profile}
                onChanged={onChanged}
                compact={current.sections.length > 1}
              />
            ))}
          </div>
          <div
            className={cn(
              "bg-tint px-4 pt-5 pb-32 md:overflow-y-auto md:px-10 md:pt-6 md:pb-24",
              pane === "edit" && "max-md:hidden",
            )}
          >
            <PreviewPane pdf={pdf} />
          </div>
        </div>
      )}

      {!tailoring && (
        <div className="fixed inset-x-4 bottom-4 z-30 flex gap-2 md:hidden">
          <Button
            variant="outline"
            size="lg"
            className="h-[50px] flex-1 border-[1.5px] border-foreground shadow-[0_8px_20px_rgba(16,24,40,.18)]"
            onClick={() => setPane(pane === "edit" ? "preview" : "edit")}
          >
            {pane === "edit" ? "Preview" : "Edit"}
          </Button>
          <DownloadButton pdf={pdf} className="h-[50px] flex-1 shadow-[0_8px_20px_rgba(16,24,40,.18)]" />
        </div>
      )}

      <UploadDialog open={uploadOpen} onOpenChange={setUpload} hasProfile={!empty} onDone={onChanged} />
    </div>
  );
}
