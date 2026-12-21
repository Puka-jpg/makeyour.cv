"use client";

import { useState } from "react";
import { Plus } from "lucide-react";
import { toast } from "sonner";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";
import type { Profile } from "@/lib/types";
import { ItemForm } from "./item-form";
import type { SectionConfig } from "./sections";

type Item = Record<string, unknown> & { id?: string };

function errorMessage(err: unknown) {
  if (err instanceof ApiError && err.status < 500) return err.detail;
  return "Could not save. Try again.";
}

export function sectionItems(config: SectionConfig, profile: Profile): Item[] {
  const raw = profile[config.profileKey];
  if (config.single) return raw ? [raw as unknown as Item] : [];
  return (raw as unknown as Item[]) ?? [];
}

export function SectionPanel({
  config,
  profile,
  onChanged,
  compact,
}: {
  config: SectionConfig;
  profile: Profile;
  onChanged: () => void;
  // several sections share one tab, so use a smaller heading
  compact?: boolean;
}) {
  const [editing, setEditing] = useState<string | null>(null); // item id, "new", or "single"
  const [deleting, setDeleting] = useState<Item | null>(null);
  const items = sectionItems(config, profile);

  async function save(payload: Record<string, unknown>, item?: Item) {
    try {
      if (config.single) {
        await api(config.endpoint, { method: item ? "PUT" : "POST", json: payload });
      } else if (item?.id) {
        await api(`${config.endpoint}${item.id}`, { method: "PUT", json: payload });
      } else {
        await api(config.endpoint, { method: "POST", json: payload });
      }
      setEditing(null);
      onChanged();
      toast.success(`${config.title} saved`);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  }

  async function remove(item: Item) {
    try {
      await api(config.single ? config.endpoint : `${config.endpoint}${item.id}`, {
        method: "DELETE",
      });
      setEditing(null);
      onChanged();
      toast.success("Deleted");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setDeleting(null);
    }
  }

  const card = "rounded-xl bg-background p-5 shadow-[inset_0_0_0_1.5px_var(--primary)]";

  return (
    <section aria-labelledby={`h-${config.key}`} className={compact ? "mt-10 first:mt-0" : undefined}>
      <div className="mb-5 flex items-end justify-between gap-4">
        <h2
          id={`h-${config.key}`}
          className={compact ? "text-xl leading-none font-bold" : "text-[30px] leading-none font-extrabold tracking-[-0.04em]"}
        >
          {config.title}
        </h2>
        {!config.single && editing !== "new" && (
          <Button variant="secondary" size="sm" onClick={() => setEditing("new")}>
            <Plus aria-hidden />
            {config.addLabel ?? "Add"}
          </Button>
        )}
      </div>

      <div className="flex flex-col gap-2.5">
        {config.single ? (
          editing === "single" || items.length === 0 ? (
            <div className={card}>
              <ItemForm
                idPrefix={config.key}
                fields={config.fields}
                initial={items[0]}
                submitLabel="Save"
                onSubmit={(p) => save(p, items[0])}
                onCancel={items.length ? () => setEditing(null) : undefined}
                onDelete={items.length ? () => setDeleting(items[0]) : undefined}
              />
            </div>
          ) : (
            <ItemRow config={config} item={items[0]} onEdit={() => setEditing("single")} />
          )
        ) : (
          <>
            {items.map((item) =>
              editing === item.id ? (
                <div key={item.id} className={card}>
                  <p className="mb-4 font-bold">{config.itemTitle(item) || "Untitled"}</p>
                  <ItemForm
                    idPrefix={`${config.key}-${item.id}`}
                    fields={config.fields}
                    initial={item}
                    submitLabel="Save"
                    onSubmit={(p) => save(p, item)}
                    onCancel={() => setEditing(null)}
                    onDelete={() => setDeleting(item)}
                  />
                </div>
              ) : (
                <ItemRow
                  key={item.id}
                  config={config}
                  item={item}
                  onEdit={() => setEditing(item.id ?? null)}
                />
              ),
            )}
            {editing === "new" && (
              <div className={card}>
                <ItemForm
                  idPrefix={`${config.key}-new`}
                  fields={config.fields}
                  submitLabel={config.addLabel ?? "Add"}
                  onSubmit={(p) => save(p)}
                  onCancel={() => setEditing(null)}
                />
              </div>
            )}
            {items.length === 0 && editing !== "new" && (
              <p className="rounded-xl bg-fill px-4 py-5 text-[14px] text-muted-foreground">Nothing here yet.</p>
            )}
          </>
        )}
      </div>

      <AlertDialog open={deleting !== null} onOpenChange={(o) => !o && setDeleting(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this entry?</AlertDialogTitle>
            <AlertDialogDescription>
              {deleting ? config.itemTitle(deleting) : ""} will be removed from your resume.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={() => deleting && remove(deleting)}>
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </section>
  );
}

function ItemRow({ config, item, onEdit }: { config: SectionConfig; item: Item; onEdit: () => void }) {
  const title = config.itemTitle(item) || "Untitled";
  const subtitle = config.itemSubtitle?.(item);
  return (
    <button
      type="button"
      onClick={onEdit}
      aria-label={`Edit ${title}`}
      className="flex w-full items-center gap-3 rounded-xl bg-background px-4 py-3.5 text-left shadow-[inset_0_0_0_1px_var(--border)] hover:shadow-[inset_0_0_0_1px_var(--input)]"
    >
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[15px] font-semibold">{title}</span>
        {subtitle && <span className="block truncate text-[13px] text-muted-foreground">{subtitle}</span>}
      </span>
      <span className="shrink-0 text-[13px] font-semibold text-muted-foreground">Edit</span>
    </button>
  );
}
