"use client";

import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, FileText } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { apiRaw } from "@/lib/api";
import { useThemes } from "@/lib/queries";
import { cn } from "@/lib/utils";

const THEME_KEY = "makeyourcv.theme";
const THEME_NAMES: Record<string, string> = {
  classic: "Classic",
  engineeringresumes: "Engineering",
  sb2nov: "Compact",
  moderncv: "Modern",
  engineeringclassic: "Engineering classic",
};

function useDebounced<T>(value: T, ms: number) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

async function fetchPdf(theme: string) {
  const res = await apiRaw("/api/resume/pdf", { method: "POST", json: { theme } });
  return URL.createObjectURL(await res.blob());
}

// one PDF render shared by the preview, the template picker and every download button
export function usePdf(version: number, empty: boolean, fileName: string) {
  const themes = useThemes(true);
  // only mounts after the profile loads in the browser, so localStorage is there
  const [theme, setTheme] = useState(() => localStorage.getItem(THEME_KEY));
  const list = themes.data?.themes;
  const current = (theme && list?.includes(theme) ? theme : list?.[0]) ?? "classic";
  const debounced = useDebounced(version, 700);

  const pdf = useQuery({
    queryKey: ["pdf", current, debounced],
    queryFn: () => fetchPdf(current),
    // wait for the theme list and the debounce, else one edit renders twice on a slow server
    enabled: !empty && !themes.isPending && version === debounced,
    gcTime: 0,
    placeholderData: (prev) => prev,
  });

  const url = pdf.data ?? null;
  // the shown pdf is the previous one while a save or template switch renders
  const stale = version !== debounced || pdf.isPlaceholderData;
  // free the old blob once a newer preview replaces it
  useEffect(() => {
    if (!url) return;
    return () => URL.revokeObjectURL(url);
  }, [url]);

  function pick(t: string) {
    setTheme(t);
    localStorage.setItem(THEME_KEY, t);
  }

  function download() {
    if (!url || stale) return toast.error("The preview is not ready yet.");
    const a = document.createElement("a");
    a.href = url;
    a.download = fileName;
    a.click();
    toast.success(`Downloaded ${fileName}`);
  }

  return {
    themes: list ?? [current],
    current,
    pick,
    url,
    empty,
    fetching: pdf.isFetching,
    failed: pdf.isError && !url,
    stale,
    download,
  };
}

export type Pdf = ReturnType<typeof usePdf>;

export function DownloadButton({ pdf, className }: { pdf: Pdf; className?: string }) {
  return (
    <Button onClick={pdf.download} disabled={pdf.empty || !pdf.url || pdf.stale} className={className}>
      <Download aria-hidden />
      Download PDF
    </Button>
  );
}

export function PreviewPane({ pdf }: { pdf: Pdf }) {
  return (
    <div className="mx-auto flex w-full max-w-[640px] flex-col">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div
          role="radiogroup"
          aria-label="Template"
          className="flex overflow-x-auto rounded-[10px] bg-background p-[3px] shadow-[inset_0_0_0_1px_var(--tint-strong)]"
        >
          {pdf.themes.map((t) => (
            <button
              key={t}
              type="button"
              role="radio"
              aria-checked={t === pdf.current}
              onClick={() => pdf.pick(t)}
              className={cn(
                "h-8 shrink-0 rounded-[7px] px-3 text-[13px] font-semibold whitespace-nowrap text-muted-foreground",
                t === pdf.current ? "bg-foreground text-background" : "hover:text-foreground",
              )}
            >
              {THEME_NAMES[t] ?? t}
            </button>
          ))}
        </div>
        <span className="shrink-0 text-[13px] font-semibold text-muted-foreground" aria-live="polite">
          {pdf.fetching && !pdf.empty ? "Updating..." : ""}
        </span>
      </div>

      <div className="aspect-[210/297] w-full overflow-hidden bg-paper shadow-[0_1px_2px_rgba(16,24,40,.08),0_12px_32px_rgba(16,24,40,.14)]">
        {pdf.empty ? (
          <div className="flex h-full flex-col items-center justify-center gap-3 p-10 text-center">
            <FileText aria-hidden className="size-8 text-muted-foreground" />
            <p className="max-w-[30ch] text-muted-foreground">Your resume shows here as you fill it in.</p>
          </div>
        ) : pdf.failed ? (
          <div className="flex h-full items-center justify-center p-10 text-center text-muted-foreground">
            The preview could not be built. Your changes are saved, try again in a moment.
          </div>
        ) : pdf.url ? (
          <iframe title="Resume preview" src={`${pdf.url}#toolbar=0&navpanes=0&view=FitH`} className="h-full w-full" />
        ) : (
          <div className="flex h-full items-center justify-center text-muted-foreground">Building preview...</div>
        )}
      </div>
    </div>
  );
}
