import Link from "next/link";
import { cn } from "@/lib/utils";

// "m." monogram: m for makeyour, the dot from .cv
function Mark() {
  return (
    <svg aria-hidden viewBox="0 0 64 64" className="size-[24px] shrink-0">
      <rect width="64" height="64" rx="15" className="fill-primary" />
      <path
        d="M16 45V27c0-4 3-7 7-7s7 3 7 7v18M30 27c0-4 3-7 7-7s7 3 7 7v18"
        fill="none"
        stroke="#fff"
        strokeWidth="5.5"
        strokeLinecap="round"
      />
      <circle cx="51" cy="45" r="3.6" fill="#BFE3CC" />
    </svg>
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
