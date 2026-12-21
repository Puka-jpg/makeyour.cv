import { HeaderAuthLinks, HeroActions } from "@/components/landing/hero-actions";
import { TailorDemo } from "@/components/landing/tailor-demo";
import { Logo } from "@/components/logo";

const steps = [
  { title: "Import your CV", body: "Your PDF becomes sections you can edit." },
  { title: "Paste the job", body: "Get rewrites aimed at what the job asks for." },
  { title: "Approve each line", body: "Nothing changes until you accept it." },
];

export default function Home() {
  return (
    <div className="flex flex-1 flex-col">
      <header className="mx-auto flex h-[72px] w-full max-w-[1312px] items-center justify-between px-5 md:px-8">
        <Logo />
        <HeaderAuthLinks />
      </header>

      <main className="flex-1 border-t border-border">
        <div className="mx-auto w-full max-w-[1312px] px-5 pt-12 md:px-8 md:pt-[72px]">
          <div className="grid items-end gap-4 md:grid-cols-[1.15fr_1fr] md:gap-12">
            <h1 className="max-w-[16ch] text-[34px] leading-[1.05] font-bold tracking-[-0.035em] md:text-[clamp(34px,3.6vw,50px)]">
              Fit your resume to the job you want.
            </h1>
            <div>
              <p className="max-w-[44ch] text-base leading-normal text-muted-foreground md:text-lg">
                Paste a job ad. Accept only the changes that are true.
              </p>
              <div className="mt-5">
                <HeroActions />
              </div>
            </div>
          </div>

          <div className="mt-9 md:mt-12">
            <TailorDemo />
          </div>

          <ol className="mt-14 grid gap-5 border-t border-border pt-7 md:mt-[88px] md:grid-cols-3 md:gap-8">
            {steps.map((s) => (
              <li key={s.title}>
                <h2 className="text-base font-semibold tracking-[-0.01em]">{s.title}</h2>
                <p className="mt-1 text-[15px] text-muted-foreground">{s.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </main>

      <footer className="mt-[88px] border-t border-border">
        <div className="mx-auto flex w-full max-w-[1312px] flex-wrap items-center justify-between gap-6 px-5 pt-10 pb-16 text-sm text-muted-foreground md:px-8">
          <Logo className="text-[17px] text-foreground" />
          <a href="https://github.com/Puka-jpg/makeyour.cv" className="hover:text-foreground">
            GitHub
          </a>
        </div>
      </footer>
    </div>
  );
}
