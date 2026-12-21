import type { Metadata } from "next";
import { Suspense } from "react";
import { Editor } from "@/components/editor/editor";

export const metadata: Metadata = { title: "Editor | makeyour.cv" };

export default function Page() {
  return (
    <Suspense>
      <Editor />
    </Suspense>
  );
}
