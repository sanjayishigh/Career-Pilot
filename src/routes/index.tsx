import { useEffect, useRef, useState, type MouseEvent } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { motion, useMotionValue, useReducedMotion, useScroll, useSpring, useTransform } from "framer-motion";
import { ArrowRight, Ban, Calendar, ChevronDown, Clock, FileText, Lock, Mail, MailCheck, ShieldCheck, Sparkles, UserCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { MarketingLayout } from "@/components/app/MarketingLayout";
import { ActivityChart } from "@/components/app/ActivityChart";
import { CompanyLogo, MatchScore, PriorityBadge, StatusBadge } from "@/components/app/shared";
import { Counter, Reveal, Stagger, StaggerItem, ease } from "@/components/app/motion";
import { activity30d, resume } from "@/lib/mock-data";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "CareerPilot AI — Your career search, powered by intelligence" },
      { name: "description", content: "Resume insights, job discovery, recruiter email, and interview prep in one intelligent workspace." },
      { property: "og:title", content: "CareerPilot AI — Your career search, powered by intelligence" },
      { property: "og:description", content: "Resume insights, job discovery, recruiter email, and interview prep in one intelligent workspace." },
    ],
  }),
  component: Landing,
});

function useTilt() {
  const reduce = useReducedMotion();
  const mx = useMotionValue(0), my = useMotionValue(0);
  const cfg = { stiffness: 140, damping: 20 };
  const rx = useSpring(useTransform(my, [-0.5, 0.5], [4, -4]), cfg);
  const ry = useSpring(useTransform(mx, [-0.5, 0.5], [-4, 4]), cfg);
  const useParallaxLayer = (depth: number) => ({
    x: useSpring(useTransform(mx, [-0.5, 0.5], [-depth, depth]), cfg),
    y: useSpring(useTransform(my, [-0.5, 0.5], [-depth, depth]), cfg),
  });
  const l1 = useParallaxLayer(3), l2 = useParallaxLayer(6), l3 = useParallaxLayer(8), l4 = useParallaxLayer(5);
  const onMove = (e: MouseEvent<HTMLDivElement>) => {
    if (reduce || window.matchMedia("(hover: none)").matches) return;
    const r = e.currentTarget.getBoundingClientRect();
    mx.set((e.clientX - r.left) / r.width - 0.5); my.set((e.clientY - r.top) / r.height - 0.5);
  };
  const onLeave = () => { mx.set(0); my.set(0); };
  return { rx, ry, l1, l2, l3, l4, onMove, onLeave };
}

const BRIEF = "Confirm the Lumen Labs onsite by tomorrow — then prep for Quill AI.";
function TypedText({ text, delay }: { text: string; delay: number }) {
  const reduce = useReducedMotion();
  const [n, setN] = useState(reduce ? text.length : 0);
  useEffect(() => {
    if (reduce) return;
    let i = 0, id: ReturnType<typeof setInterval>;
    const t = setTimeout(() => { id = setInterval(() => { i++; setN(i); if (i >= text.length) clearInterval(id); }, 22); }, delay);
    return () => { clearTimeout(t); clearInterval(id); };
  }, [text, delay, reduce]);
  return <span>{text.slice(0, n)}{n < text.length && <span className="ml-px inline-block h-3 w-px translate-y-0.5 bg-foreground/60" />}</span>;
}

type MV = { x: ReturnType<typeof useSpring>; y: ReturnType<typeof useSpring> };
function Layer({ m, i, className, children }: { m: MV; i: number; className: string; children: React.ReactNode }) {
  const pos = className.split(" ").filter((c) => /^(absolute|relative|-?(top|bottom|left|right)-|sm:-?(top|bottom|left|right)-|hidden$|sm:flex$|w-|sm:w-|max-w-)/.test(c)).join(" ");
  const rest = className.split(" ").filter((c) => !pos.split(" ").includes(c)).join(" ");
  return (
    <motion.div {...layerIn(i)} className={pos}>
      <motion.div style={m} className={rest + " h-full w-full"}>{children}</motion.div>
    </motion.div>
  );
}

const layerIn = (i: number) => ({ initial: { opacity: 0, y: 16 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.5, ease, delay: 0.35 + i * 0.1 } });

function HeroMockup() {
  const { rx, ry, l1, l2, l3, l4, onMove, onLeave } = useTilt();
  const stages = ["Saved", "Applied", "Interviewing", "Offer"];
  return (
    <div onMouseMove={onMove} onMouseLeave={onLeave} className="relative mx-auto w-full max-w-[640px] [perspective:1400px]">
      <div className="pointer-events-none absolute -inset-16 rounded-full bg-gradient-hero" />
      <motion.div style={{ rotateX: rx, rotateY: ry }} className="relative [transform-style:preserve-3d]">
        {/* 1. Main window */}
        <Layer m={l1} i={0} className="surface relative overflow-hidden rounded-[20px] shadow-elevated">
          <div className="flex items-center gap-1.5 border-b border-border px-4 py-2.5">
            <span className="size-2 rounded-full bg-border" /><span className="size-2 rounded-full bg-border" /><span className="size-2 rounded-full bg-border" />
            <span className="ml-auto text-[10px] uppercase tracking-wider text-muted-foreground">Sample data</span>
          </div>
          <div className="flex">
            <div className="hidden w-36 shrink-0 space-y-1 border-r border-border bg-sidebar p-3 sm:block">
              <div className="mb-3 flex items-center gap-1.5"><span className="size-4 rounded bg-gradient-ai" /><span className="text-[11px] font-semibold">CareerPilot</span></div>
              {["Overview", "Discover Jobs", "Email Center", "Tracker", "Interview Prep"].map((n, i) => (
                <div key={n} className={i === 1 ? "rounded-md border border-border bg-card px-2 py-1 text-[11px] font-medium shadow-card" : "px-2 py-1 text-[11px] text-muted-foreground"}>{n}</div>
              ))}
            </div>
            <div className="min-w-0 flex-1 p-4 sm:p-5">
              <div className="font-display text-2xl leading-none">Top matches</div>
              <div className="mt-1 text-[11px] text-muted-foreground">Resume–Job Compatibility estimates</div>
              <div className="mt-4 space-y-2">
                {[["Senior Frontend Engineer", "Lumen Labs", 91], ["Product Engineer", "Orbit Health", 88], ["Founding Full-stack Eng.", "Quill AI", 85], ["Software Engineer II", "Northwind Finance", 82]].map(([t, c, m]) => (
                  <div key={t as string} className="flex items-center gap-3 rounded-xl border border-border bg-background p-2.5">
                    <CompanyLogo name={c as string} size="sm" />
                    <div className="min-w-0 flex-1"><div className="truncate text-[13px] font-medium">{t}</div><div className="truncate text-[11px] text-muted-foreground">{c}</div></div>
                    <MatchScore value={m as number} size={34} />
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Layer>

        {/* 2. Email card, top-right */}
        <Layer m={l3} i={1} className="surface absolute -right-3 -top-8 w-56 p-3.5 shadow-elevated sm:-right-10 sm:w-64">
          <div className="flex items-center justify-between"><PriorityBadge p="P1" full /><span className="text-[10px] text-muted-foreground">8:12 AM</span></div>
          <div className="mt-2 text-[13px] font-medium leading-snug">Onsite loop — confirm your availability</div>
          <div className="mt-1.5 flex items-center gap-1 text-[11px] text-muted-foreground"><Clock className="size-3" /> Reply by Oct 29 · Lumen Labs</div>
        </Layer>

        {/* 3. Pipeline card, bottom-left */}
        <Layer m={l2} i={2} className="surface absolute -bottom-10 -left-3 w-60 p-3.5 shadow-elevated sm:-left-12 sm:w-72">
          <div className="text-[11px] font-medium text-muted-foreground">Pipeline · Lumen Labs</div>
          <div className="mt-3 flex items-center gap-1">
            {stages.map((s, i) => (
              <div key={s} className="flex-1">
                <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                  <motion.div className="h-full rounded-full bg-gradient-ai" initial={{ width: 0 }} animate={{ width: i < 3 ? "100%" : "0%" }} transition={{ duration: 0.4, ease, delay: 0.9 + i * 0.15 }} />
                </div>
                <div className={i < 3 ? "mt-1.5 text-[10px] font-medium" : "mt-1.5 text-[10px] text-muted-foreground"}>{s}</div>
              </div>
            ))}
          </div>
        </Layer>

        {/* 4. AI briefing chip */}
        <Layer m={l4} i={3} className="absolute -bottom-20 right-2 hidden max-w-[260px] flex items-start gap-2 rounded-2xl border border-border bg-card/90 p-3 text-[12px] shadow-elevated backdrop-blur sm:flex">
          <span className="grid size-6 shrink-0 place-items-center rounded-lg bg-gradient-ai text-primary-foreground"><Sparkles className="size-3.5" /></span>
          <TypedText text={BRIEF} delay={1100} />
        </Layer>
      </motion.div>
    </div>
  );
}

const word = { hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0, transition: { duration: 0.5, ease } } };
function BentoCard({ title, body, children, className }: { title: string; body: string; children: React.ReactNode; className?: string }) {
  return (
    <StaggerItem className={className}>
      <div className="surface surface-hover flex h-full flex-col overflow-hidden p-6">
        <div className="mb-6 flex-1">{children}</div>
        <h3 className="text-[15px] font-semibold tracking-tight">{title}</h3>
        <p className="mt-1 text-sm text-muted-foreground">{body}</p>
      </div>
    </StaggerItem>
  );
}

function HowItWorks() {
  const ref = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start 80%", "end 50%"] });
  const scaleX = useSpring(scrollYProgress, { stiffness: 80, damping: 20 });
  const steps = [["Upload your resume", "We extract skills, experience, and projects, then suggest concrete improvements."], ["Discover and prioritize", "Explained job matches, plus recruiter mail sorted into five priorities."], ["Apply and prepare", "Draft outreach you approve, track every application, practice for interviews."]];
  return (
    <section className="mx-auto max-w-6xl px-6 py-28">
      <Reveal><p className="text-sm font-medium text-primary">How it works</p><h2 className="mt-2 max-w-xl font-display text-5xl leading-[1.05]">Three steps from <em>scattered</em> to sorted.</h2></Reveal>
      <div ref={ref} className="relative mt-16">
        <div className="absolute left-0 right-0 top-5 hidden h-px bg-border md:block" />
        <motion.div style={{ scaleX }} className="absolute left-0 right-0 top-5 hidden h-px origin-left bg-gradient-ai md:block" />
        <Stagger className="grid gap-10 md:grid-cols-3" gap={0.12}>
          {steps.map(([t, d], i) => (
            <StaggerItem key={t}>
              <div className="relative grid size-10 place-items-center rounded-full border border-border bg-card font-display text-xl shadow-card">{i + 1}</div>
              <h3 className="mt-6 text-lg font-semibold tracking-tight">{t}</h3>
              <p className="mt-2 max-w-xs text-sm text-muted-foreground">{d}</p>
            </StaggerItem>
          ))}
        </Stagger>
      </div>
    </section>
  );
}

const MARQUEE = ["Resume parsing", "ATS readiness estimate", "Job matching", "Gmail (coming soon)", "Google Calendar (coming soon)", "Company research", "Outreach drafts", "Kanban tracking", "STAR practice", "CSV export"];

function Landing() {
  return (
    <MarketingLayout>
      <section className="relative -mt-[68px] overflow-hidden pt-[68px]">
        <div className="pointer-events-none absolute inset-0 bg-dots" />
        <div className="relative mx-auto grid max-w-6xl items-center gap-20 px-6 pb-32 pt-14 sm:pt-20 lg:grid-cols-[1.05fr_1fr] lg:gap-10 lg:pb-36">
          <motion.div initial="hidden" animate="show" variants={{ show: { transition: { staggerChildren: 0.06 } } }} className="text-center lg:text-left">
            <motion.div variants={word} className="inline-flex items-center gap-2 text-xs text-muted-foreground">
              <span className="relative flex size-2"><span className="absolute inline-flex size-full animate-ping rounded-full bg-success opacity-40 [animation-duration:2.4s]" /><span className="relative size-2 rounded-full bg-success" /></span>
              Demo workspace, sample data
            </motion.div>
            <h1 className="mt-6 font-display text-[52px] leading-[0.96] tracking-[-0.035em] sm:text-[76px] lg:text-[84px]">
              {["Your", "career", "search,", "powered", "by"].map((w) => <motion.span key={w} variants={word} className="mr-[0.22em] inline-block">{w}</motion.span>)}
              <motion.em variants={word} className="inline-block text-primary">intelligence.</motion.em>
            </h1>
            <motion.p variants={word} className="mx-auto mt-6 max-w-md text-lg leading-relaxed text-muted-foreground lg:mx-0">One calm workspace that connects your resume, the roles that fit, recruiter email, and interview prep.</motion.p>
            <motion.div variants={word} className="mt-9 flex flex-col justify-center gap-3 sm:flex-row lg:justify-start">
              <Button size="lg" asChild className="group shadow-glow"><Link to="/signup">Start your career journey <ArrowRight className="transition-transform duration-200 group-hover:translate-x-0.5" /></Link></Button>
              <Button size="lg" variant="ghost" asChild className="border border-border"><Link to="/app">Explore the platform</Link></Button>
            </motion.div>
            <motion.ul variants={word} className="mt-8 flex flex-wrap justify-center gap-x-6 gap-y-2 text-xs text-muted-foreground lg:justify-start">
              {([[ShieldCheck, "Your data stays yours"], [MailCheck, "You approve every email"], [Ban, "No auto-apply"]] as const).map(([Icon, t]) => <li key={t} className="flex items-center gap-1.5"><Icon className="size-3.5" />{t}</li>)}
            </motion.ul>
          </motion.div>
          <div className="lg:-mr-16"><HeroMockup /></div>
        </div>
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: [0, 1, 0.4] }} transition={{ duration: 2.4, delay: 1.6 }} className="absolute bottom-6 left-1/2 -translate-x-1/2 text-muted-foreground" aria-hidden><ChevronDown className="size-5" /></motion.div>
      </section>
      <div className="border-y border-border bg-card/40 py-5">
        <div className="overflow-hidden [mask-image:linear-gradient(90deg,transparent,black_10%,black_90%,transparent)]">
          <div className="animate-marquee flex w-max gap-10 text-sm text-muted-foreground">
            {[...MARQUEE, ...MARQUEE].map((m, i) => <span key={i} className="flex items-center gap-10">{m}<span className="size-1 rounded-full bg-border" /></span>)}
          </div>
        </div>
      </div>

      <section className="mx-auto max-w-6xl px-6 py-28">
        <Reveal><p className="text-sm font-medium text-primary">Capabilities</p><h2 className="mt-2 max-w-2xl font-display text-5xl leading-[1.05]">Everything your search needs, <em>nothing</em> it doesn't.</h2></Reveal>
        <Stagger className="mt-14 grid gap-4 md:grid-cols-6">
          <BentoCard className="md:col-span-4" title="Job matches that explain themselves" body="Compatibility estimates with matched skills, gaps, and the reasoning behind every score.">
            <div className="grid gap-3 sm:grid-cols-3">
              {[["Lumen Labs", "Sr. Frontend", 91], ["Orbit Health", "Product Eng.", 88], ["Quill AI", "Founding Eng.", 85]].map(([c, t, m]) => (
                <div key={c as string} className="rounded-xl border border-border bg-background p-4"><div className="flex items-center justify-between"><CompanyLogo name={c as string} size="sm" /><MatchScore value={m as number} size={44} /></div><div className="mt-4 text-sm font-medium">{t}</div><div className="text-xs text-muted-foreground">{c}</div></div>
              ))}
            </div>
          </BentoCard>
          <BentoCard className="md:col-span-2" title="Inbox, prioritized" body="Five clear priority levels with suggested next actions.">
            <ul className="space-y-2">
              {(["P1", "P2", "P3", "P5"] as const).map((p, i) => <li key={p} className="flex items-center gap-2 rounded-lg border border-border bg-background px-2.5 py-2 text-xs" style={{ opacity: 1 - i * 0.18 }}><PriorityBadge p={p} /><span className="truncate">{["Confirm onsite slot", "Take-home details", "Senior React role", "Weekly digest"][i]}</span></li>)}
            </ul>
          </BentoCard>
          <BentoCard className="md:col-span-2" title="Resume intelligence" body="Skill coverage, strengths, and before-and-after rewrites.">
            <ul className="space-y-2.5">
              {resume.technicalSkills.slice(0, 5).map((s, i) => (
                <li key={s.name}><div className="mb-1 flex justify-between text-[11px]"><span>{s.name}</span><span className="text-muted-foreground">{s.level}</span></div><div className="h-1.5 rounded-full bg-muted"><motion.div className="h-full rounded-full bg-gradient-ai" initial={{ width: 0 }} whileInView={{ width: `${s.level}%` }} viewport={{ once: true }} transition={{ duration: 0.9, delay: i * 0.08, ease }} /></div></li>
              ))}
            </ul>
          </BentoCard>
          <BentoCard className="md:col-span-4" title="A pipeline you can actually see" body="Drag applications from saved to offer, with timelines and follow-ups.">
            <div className="grid grid-cols-4 gap-2">
              {([["Applied", ["Northwind", "Parcel"]], ["Assessment", ["Orbit Health"]], ["Interviewing", ["Lumen Labs", "Quill AI"]], ["Offer", ["Kestrel Cloud"]]] as const).map(([s, cs]) => (
                <div key={s} className="rounded-xl bg-muted/60 p-2"><StatusBadge s={s} /><div className="mt-2 space-y-1.5">{cs.map((c) => <div key={c} className="flex items-center gap-1.5 rounded-lg border border-border bg-card p-1.5 text-[11px] shadow-card"><CompanyLogo name={c} size="sm" /><span className="truncate">{c}</span></div>)}</div></div>
              ))}
            </div>
          </BentoCard>
        </Stagger>
      </section>

      <div className="border-y border-border bg-card/40"><HowItWorks /></div>

      <section className="mx-auto grid max-w-6xl items-center gap-14 px-6 py-28 lg:grid-cols-[1fr_1.2fr]">
        <Reveal>
          <p className="text-sm font-medium text-primary">Analytics</p>
          <h2 className="mt-2 font-display text-5xl leading-[1.05]">See your search <em>clearly.</em></h2>
          <p className="mt-4 text-muted-foreground">Spot when momentum stalls and know exactly which follow-ups are due.</p>
          <dl className="mt-10 grid grid-cols-3 gap-6 border-t border-border pt-6">
            {[["Applications", 18, ""], ["Replies", 11, ""], ["Response rate", 71, "%"]].map(([l, v, s]) => <div key={l as string}><dt className="text-xs text-muted-foreground">{l}</dt><dd className="mt-1 text-3xl font-semibold"><Counter to={v as number} suffix={s as string} /></dd></div>)}
          </dl>
          <p className="mt-3 text-[11px] text-muted-foreground">Sample workspace figures.</p>
        </Reveal>
        <Reveal delay={0.1}><div className="surface p-6 shadow-elevated"><div className="mb-4 flex justify-between text-sm"><span className="font-semibold">Application activity</span><span className="text-xs text-muted-foreground">Last 30 days</span></div><ActivityChart data={activity30d} height={240} /></div></Reveal>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-28">
        <Reveal>
          <div className="grid gap-10 rounded-[28px] border border-border bg-card p-10 shadow-card md:grid-cols-[1fr_2fr]">
            <div><ShieldCheck className="size-6 text-success" /><h2 className="mt-4 font-display text-4xl leading-[1.05]">You stay in <em>control.</em></h2></div>
            <Stagger className="grid gap-8 sm:grid-cols-3">
              {([[Lock, "Approve every send", "No email leaves without your explicit confirmation."], [Mail, "Read-only access", "Integrations request minimal scope and can be revoked anytime."], [UserCheck, "Honest labels", "Estimates, demo data, and unverified reports are always marked."]] as const).map(([Icon, t, d]) => <StaggerItem key={t}><Icon className="size-4 text-primary" /><h3 className="mt-3 text-sm font-semibold">{t}</h3><p className="mt-1 text-sm text-muted-foreground">{d}</p></StaggerItem>)}
            </Stagger>
          </div>
        </Reveal>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-28">
        <Reveal>
          <div className="relative overflow-hidden rounded-[28px] bg-gradient-mesh px-8 py-20 text-center text-primary-foreground shadow-glow">
            <div className="absolute inset-0 bg-dots opacity-30" />
            <div className="relative">
              <Sparkles className="mx-auto size-6 opacity-80" />
              <h2 className="mx-auto mt-5 max-w-2xl font-display text-5xl leading-[1.02] sm:text-6xl">Make your next move with <em>confidence.</em></h2>
              <p className="mx-auto mt-4 max-w-md opacity-85">Set up your workspace in minutes and explore with sample data.</p>
              <div className="mt-8 flex justify-center gap-3"><Button size="lg" variant="secondary" asChild><Link to="/signup">Start your career journey <ArrowRight /></Link></Button></div>
              <div className="mt-6 flex justify-center gap-5 text-xs opacity-75"><span className="flex items-center gap-1.5"><FileText className="size-3.5" />Resume</span><span className="flex items-center gap-1.5"><Mail className="size-3.5" />Email</span><span className="flex items-center gap-1.5"><Calendar className="size-3.5" />Interviews</span></div>
            </div>
          </div>
        </Reveal>
      </section>
    </MarketingLayout>
  );
}
