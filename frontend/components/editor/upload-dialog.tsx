"use client";

import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { apiRaw } from "@/lib/api";
import { aiErrorMessage } from "./ai-errors";

const MAX_BYTES = 5 * 1024 * 1024;

export function UploadDialog({
  open,
  onOpenChange,
  hasProfile,
  onDone,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  hasProfile: boolean;
  onDone: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  // parsing takes ~10-20s with no server progress, so ease toward 90%
  useEffect(() => {
    if (!busy) return;
    const t = setInterval(() => setProgress((p) => (p < 90 ? p + (90 - p) * 0.08 : p)), 500);
    return () => clearInterval(t);
  }, [busy]);

  function pick(f: File | undefined) {
    setError(null);
    // a rejected pick must not leave the previous file ready to send
    setFile(null);
    if (!f) return;
    if (f.type !== "application/pdf") return setError("Choose a PDF file.");
    if (f.size > MAX_BYTES) return setError("This file is over 5 MB. Export a smaller PDF.");
    setFile(f);
  }

  async function upload() {
    if (!file) return;
    setProgress(5);
    setBusy(true);
    setError(null);
    try {
      const body = new FormData();
      body.append("file", file);
      await apiRaw("/api/cv_parser/upload_cv/", { method: "POST", body });
      setProgress(100);
      toast.success("CV imported. Check each section.");
      onDone();
      onOpenChange(false);
      setFile(null);
    } catch (err) {
      setError(aiErrorMessage(err));
      // the import may have landed even though the response did not, show what is saved
      onDone();
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={(o) => !busy && onOpenChange(o)}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Import your CV</DialogTitle>
          <DialogDescription>About 20 seconds. Uses one AI use.</DialogDescription>
        </DialogHeader>

        {hasProfile && (
          <p className="rounded-[9px] bg-warn-soft px-3 py-2 text-[13.5px] font-medium text-warn">
            This replaces what is in your editor now.
          </p>
        )}

        {busy ? (
          <div className="space-y-2 py-2" aria-live="polite">
            <p className="text-sm">Reading {file?.name}...</p>
            <Progress value={Math.round(progress)} aria-label="Import progress" />
          </div>
        ) : (
          <div className="space-y-2">
            <input
              ref={inputRef}
              type="file"
              accept="application/pdf"
              className="sr-only"
              id="cv-file"
              onChange={(e) => pick(e.target.files?.[0])}
            />
            <label
              htmlFor="cv-file"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                pick(e.dataTransfer.files[0]);
              }}
              className="flex cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border-[1.5px] border-dashed border-tint-strong bg-tint px-4 py-9 text-center hover:border-primary"
            >
              <span className="font-semibold">{file ? file.name : "Choose a PDF or drop it here"}</span>
              <span className="text-xs text-muted-foreground">PDF only, up to 5 MB and 5 pages</span>
            </label>
          </div>
        )}

        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}

        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={busy}>
            Cancel
          </Button>
          <Button onClick={upload} disabled={!file || busy}>
            {busy ? "Importing..." : "Import CV"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
