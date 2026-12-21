"use client";

import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

export function HeroActions() {
  const { status } = useAuth();
  const authed = status === "authed";
  const to = (target: string) =>
    authed ? target : `/signup?next=${encodeURIComponent(target)}`;

  return (
    <div className="flex flex-wrap gap-2.5">
      <Link href={to("/editor?upload=1")} className={cn(buttonVariants({ size: "lg" }), "max-sm:flex-1")}>
        Upload your CV
      </Link>
      <Link
        href={to("/editor")}
        className={cn(
          buttonVariants({ variant: "outline", size: "lg" }),
          "border-[1.5px] border-foreground max-sm:flex-1",
        )}
      >
        Start from scratch
      </Link>
    </div>
  );
}

export function HeaderAuthLinks() {
  const { status } = useAuth();
  if (status === "authed") {
    return (
      <Link href="/editor" className={buttonVariants({ size: "sm" })}>
        Open editor
      </Link>
    );
  }
  return (
    <nav className="flex items-center gap-5 text-[15px] font-medium">
      <Link href="/login" className="text-[#2b2f37] hover:text-foreground">
        Log in
      </Link>
      <Link href="/signup" className={buttonVariants({ size: "sm" })}>
        Get started
      </Link>
    </nav>
  );
}
