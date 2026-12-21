import { Suspense } from "react";
import { AuthForm, AuthShell } from "@/components/auth/auth-form";

export default function Page() {
  return (
    <AuthShell>
      <Suspense>
        <AuthForm mode="signup" />
      </Suspense>
    </AuthShell>
  );
}
