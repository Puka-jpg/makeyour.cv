import Link from "next/link";
import { cn } from "@/lib/utils";

// green tile with three lines, the lines read as a page of text
function Mark() {
  return (
    <span aria-hidden className="relative inline-block size-[22px] shrink-0 rounded-[5px] bg-primary">
      <span className="absolute inset-x-[5px] top-[6px] h-[2px] bg-white shadow-[0_4px_0_#fff,0_8px_0_rgba(255,255,255,.55)]" />
    </span>
  );
}

export function Logo({ compact, className }: { compact?: boolean; className?: string }) {
  return (
    <Link
      href="/"
      className={cn("flex items-center gap-2 text-[19px] font-extrabold tracking-[-0.03em]", className)}
      aria-label="makeyour.cv home"
    >
      <Mark />
      <span className={cn(compact && "max-md:sr-only")}>makeyour.cv</span>
    </Link>
  );
}
