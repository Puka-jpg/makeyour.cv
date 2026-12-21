"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Logo } from "@/components/logo";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Mode = "login" | "signup";

function safeNext(raw: string | null) {
  // parse like the browser does, a backslash path can leave the site
  const base = "https://same.invalid";
  if (!raw?.startsWith("/")) return "/editor";
  const url = new URL(raw, base);
  return url.origin === base ? url.pathname + url.search + url.hash : "/editor";
}

export function AuthForm({ mode }: { mode: Mode }) {
  const { login, signup, status } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    if (status === "authed") router.replace(next);
  }, [status, next, router]);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const email = String(form.get("email"));
    const password = String(form.get("password"));
    setError(null);
    setPending(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await signup({
          email,
          password,
          first_name: String(form.get("first_name")),
          last_name: String(form.get("last_name")),
        });
      }
      router.replace(next);
    } catch (err) {
      setError(
        err instanceof ApiError && err.status < 500
          ? err.detail
          : "Could not reach the server. Try again in a moment.",
      );
    } finally {
      setPending(false);
    }
  }

  const other = mode === "login" ? "/signup" : "/login";
  const otherHref = params.get("next")
    ? `${other}?next=${encodeURIComponent(next)}`
    : other;

  return (
    <div className="w-full">
      <h1 className="text-[26px] leading-tight font-bold">
        {mode === "login" ? "Log in" : "Create your account"}
      </h1>
      <p className="mt-1.5 text-[15px] text-muted-foreground">
        {mode === "login" ? "Pick up where you left off." : "Free. Your resume is saved."}
      </p>

      <form onSubmit={onSubmit} className="mt-7 space-y-4">
        {mode === "signup" && (
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="first_name">First name</Label>
              <Input id="first_name" name="first_name" required autoComplete="given-name" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="last_name">Last name</Label>
              <Input id="last_name" name="last_name" required autoComplete="family-name" />
            </div>
          </div>
        )}
        <div className="space-y-1.5">
          <Label htmlFor="email">Email</Label>
          <Input id="email" name="email" type="email" required autoComplete="email" />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            name="password"
            type="password"
            required
            minLength={mode === "signup" ? 8 : undefined}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
          />
          {mode === "signup" && (
            <p className="text-xs text-muted-foreground">At least 8 characters.</p>
          )}
        </div>

        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}

        <Button type="submit" disabled={pending} size="lg" className="w-full">
          {pending
            ? mode === "login"
              ? "Logging in..."
              : "Creating account..."
            : mode === "login"
              ? "Log in"
              : "Create account"}
        </Button>
      </form>

      <p className="mt-6 text-sm text-muted-foreground">
        {mode === "login" ? "New here? " : "Already have an account? "}
        <Link href={otherHref} className="font-semibold text-ok hover:underline">
          {mode === "login" ? "Create an account" : "Log in"}
        </Link>
      </p>
    </div>
  );
}

export function AuthShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-1 flex-col bg-tint">
      <header className="mx-auto flex h-[72px] w-full max-w-[1312px] items-center px-5 md:px-8">
        <Logo />
      </header>
      <main className="flex flex-1 items-start justify-center px-5 pt-8 pb-16 md:pt-16">
        <div className="w-full max-w-[400px] rounded-xl border border-border bg-background p-7 shadow-[0_1px_2px_rgba(16,24,40,.04),0_24px_56px_-24px_rgba(16,24,40,.18)] md:p-8">
          {children}
        </div>
      </main>
    </div>
  );
}
