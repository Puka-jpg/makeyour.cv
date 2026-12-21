"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { type Field, toDefault, toPayload } from "./sections";

type Props = {
  idPrefix: string;
  fields: Field[];
  initial?: Record<string, unknown> | null;
  submitLabel: string;
  onSubmit: (payload: Record<string, unknown>) => Promise<void>;
  onCancel?: () => void;
  onDelete?: () => void;
  deleteLabel?: string;
};

export function ItemForm({
  idPrefix,
  fields,
  initial,
  submitLabel,
  onSubmit,
  onCancel,
  onDelete,
  deleteLabel = "Delete",
}: Props) {
  const [pending, setPending] = useState(false);

  async function handle(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setPending(true);
    try {
      await onSubmit(toPayload(fields, new FormData(e.currentTarget)));
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={handle} className="grid gap-x-3.5 gap-y-3.5 sm:grid-cols-2">
      {fields.map((f) => {
        const id = `${idPrefix}-${f.name}`;
        const value = toDefault(f, initial?.[f.name]);
        if (f.kind === "checkbox") {
          return (
            <div key={f.name} className={cn("flex items-center gap-2 -my-0.5", f.wide && "sm:col-span-2")}>
              <input
                id={id}
                type="checkbox"
                name={f.name}
                defaultChecked={Boolean(initial?.[f.name])}
                className="size-4 rounded accent-primary"
              />
              <Label htmlFor={id} className="text-[13.5px] font-medium">
                {f.label}
              </Label>
            </div>
          );
        }
        const multiline = f.kind === "textarea" || f.kind === "lines";
        return (
          <div key={f.name} className={cn("space-y-1.5", (f.wide || multiline) && "sm:col-span-2")}>
            <Label htmlFor={id}>
              {f.label}
              {f.required && <span className="sr-only"> (required)</span>}
            </Label>
            {multiline ? (
              <Textarea
                id={id}
                name={f.name}
                defaultValue={value}
                required={f.required}
                rows={f.kind === "lines" ? 6 : 4}
              />
            ) : (
              <Input
                id={id}
                name={f.name}
                // type=url refuses "github.com/me", the pdf adds https itself
                type={f.kind === "tags" || f.kind === "url" ? "text" : f.kind}
                inputMode={f.kind === "url" ? "url" : undefined}
                defaultValue={value}
                required={f.required}
              />
            )}
            {f.hint && <p className="text-xs text-muted-foreground">{f.hint}</p>}
          </div>
        );
      })}
      <div className="mt-2 flex items-center gap-2 border-t border-border pt-4 sm:col-span-2">
        <Button type="submit" disabled={pending}>
          {pending ? "Saving..." : submitLabel}
        </Button>
        {onCancel && (
          <Button type="button" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
        )}
        {onDelete && (
          <Button type="button" variant="ghost" onClick={onDelete} className="ml-auto text-destructive hover:text-destructive">
            {deleteLabel}
          </Button>
        )}
      </div>
    </form>
  );
}
