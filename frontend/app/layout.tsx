import type { Metadata } from "next";
import { Schibsted_Grotesk, Source_Sans_3 } from "next/font/google";
import { Providers } from "@/components/providers";
import "./globals.css";

const ui = Schibsted_Grotesk({
  variable: "--font-ui",
  subsets: ["latin"],
});

// the resume face, used where the page shows a resume
const resume = Source_Sans_3({
  variable: "--font-resume",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "makeyour.cv",
  description:
    "Fit your resume to the job you want. Paste a job ad, accept only the changes that are true. Free.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${ui.variable} ${resume.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
