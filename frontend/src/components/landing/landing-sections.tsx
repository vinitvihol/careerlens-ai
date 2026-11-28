import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Briefcase,
  CheckCircle2,
  Compass,
  FileSearch,
  Layers,
  Sparkles,
  Target,
} from "lucide-react";

import { ProductPreview } from "@/components/landing/product-preview";
import { ApiStatusBadge } from "@/components/layout/api-status-badge";
import { BrandLogo } from "@/components/layout/brand-logo";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "cn";

const FEATURES = [
  {
    icon: FileSearch,
    title: "AI-Powered Resume Analysis",
    description:
      "Parse PDF resumes into structured profiles, extract technical skills, and evaluate clarity and ATS structure.",
  },
  {
    icon: Target,
    title: "Intelligent Job Matching",
    description:
      "Compare your background against role requirements using semantic similarity rather than brittle keyword matching.",
  },
  {
    icon: BarChart3,
    title: "Transparent Compatibility Scoring",
    description:
      "See exactly why a role fits with factor-by-factor scoring across skills, experience depth, and domain overlap.",
  },
  {
    icon: Layers,
    title: "Skill Gap Identification",
    description:
      "Spot high-impact missing skills across your target roles so you know what to learn or highlight next.",
  },
  {
    icon: Sparkles,
    title: "Actionable Career Recommendations",
    description:
      "Receive focused suggestions to strengthen project descriptions, quantify outcomes, and align with target roles.",
  },
  {
    icon: Briefcase,
    title: "Job Application Tracking",
    description:
      "Manage saved roles, interview stages, and follow-up timelines in one organized career workspace.",
  },
];

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Upload & Parse Your Resume",
    description:
      "Import a PDF resume to extract education, work history, projects, and technical competencies into a clean profile.",
  },
  {
    step: "02",
    title: "Evaluate Fit & Skill Gaps",
    description:
      "Measure compatibility against target opportunities and surface specific skills or phrasing that raise your match score.",
  },
  {
    step: "03",
    title: "Apply with Confidence & Track",
    description:
      "Prioritize high-fit applications, refine your resume per role, and monitor interview progress from one dashboard.",
  },
];

const BENEFITS = [
  {
    title: "Evidence over guesswork",
    description:
      "Replace generic resume advice with clear, role-specific compatibility breakdowns and skill gap signals.",
  },
  {
    title: "Focused upskilling",
    description:
      "Identify which missing skills appear repeatedly across your target roles before investing weeks in the wrong tutorial.",
  },
  {
    title: "Built for real workflows",
    description:
      "Keep resume versions, job matches, and application statuses connected in a single distraction-free interface.",
  },
];

export function HeroSection() {
  return (
    <section className="border-b border-border/70 bg-background">
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-22">
        <div className="grid items-center gap-12 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-6">
            <Badge
              variant="outline"
              className="border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary"
            >
              See your potential. Find your opportunity.
            </Badge>

            <h1 className="text-4xl font-semibold tracking-tight text-foreground sm:text-5xl leading-[1.12]">
              Career intelligence for modern job seekers.
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">
              CareerLens AI helps you analyze your resume, discover well-matched
              roles, uncover skill gaps, and organize every job application in one
              calm, analytical workspace.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                href="/dashboard"
                className={cn(buttonVariants({ size: "lg" }), "h-11 gap-2 px-5")}
              >
                Get Started
                <ArrowRight className="size-4" />
              </Link>
              <a
                href="#features"
                className={cn(
                  buttonVariants({ variant: "outline", size: "lg" }),
                  "h-11 px-5"
                )}
              >
                Explore Features
              </a>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-2 text-xs text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="size-3.5 text-emerald-500" />
                Resume parsing &amp; skill extraction
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="size-3.5 text-emerald-500" />
                Transparent match scoring
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="size-3.5 text-emerald-500" />
                Application pipeline
              </span>
            </div>
          </div>

          <div className="lg:col-span-6">
            <ProductPreview />
          </div>
        </div>
      </div>
    </section>
  );
}

export function FeaturesSection() {
  return (
    <section id="features" className="border-b border-border/70 py-18 sm:py-22">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="max-w-2xl space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wider text-primary">
            Platform Capabilities
          </p>
          <h2 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            Everything required to go from raw resume to targeted applications
          </h2>
          <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
            Designed as an end-to-end career intelligence workflow combining
            structured NLP extraction, compatibility scoring, and application
            management.
          </p>
        </div>

        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feature) => {
            const Icon = feature.icon;
            return (
              <Card
                key={feature.title}
                className="border-border/80 bg-card/90 transition-colors hover:border-primary/40"
              >
                <CardHeader className="space-y-3">
                  <div className="flex size-10 items-center justify-center rounded-lg border border-primary/25 bg-primary/10 text-primary">
                    <Icon className="size-5" />
                  </div>
                  <CardTitle className="text-base">{feature.title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <CardDescription className="leading-relaxed">
                    {feature.description}
                  </CardDescription>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>
    </section>
  );
}

export function HowItWorksSection() {
  return (
    <section
      id="how-it-works"
      className="border-b border-border/70 bg-muted/25 py-18 sm:py-22"
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="max-w-2xl space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wider text-primary">
            Workflow
          </p>
          <h2 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            How CareerLens AI works
          </h2>
          <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
            Three structured stages turn unstructured resume PDFs and job postings
            into clear next actions.
          </p>
        </div>

        <div className="mt-10 grid gap-6 md:grid-cols-3">
          {WORKFLOW_STEPS.map((item) => (
            <div
              key={item.step}
              className="rounded-xl border border-border bg-card p-6 shadow-xs"
            >
              <span className="inline-block font-mono text-xs font-semibold text-primary">
                STEP {item.step}
              </span>
              <h3 className="mt-3 text-base font-semibold text-foreground">
                {item.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                {item.description}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export function BenefitsSection() {
  return (
    <section id="benefits" className="border-b border-border/70 py-18 sm:py-22">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
          <div className="space-y-4 lg:col-span-5">
            <p className="text-xs font-semibold uppercase tracking-wider text-primary">
              Why CareerLens AI
            </p>
            <h2 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
              Built for clarity, not noise
            </h2>
            <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
              Job hunting often feels opaque. CareerLens AI surfaces the exact
              evidence behind every score and recommendation so you stay in control.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-3 lg:col-span-7">
            {BENEFITS.map((benefit) => (
              <div
                key={benefit.title}
                className="rounded-xl border border-border bg-card p-5"
              >
                <Compass className="size-5 text-primary" />
                <h3 className="mt-3 text-sm font-semibold text-foreground">
                  {benefit.title}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                  {benefit.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

export function FinalCtaSection() {
  return (
    <section className="py-18 sm:py-22">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="rounded-2xl border border-border bg-card px-6 py-12 text-center sm:px-12">
          <p className="text-xs font-semibold uppercase tracking-wider text-primary">
            Milestone 2 Workspace Preview
          </p>
          <h2 className="mx-auto mt-3 max-w-2xl text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            Explore the CareerLens AI dashboard foundation
          </h2>
          <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-muted-foreground sm:text-base">
            Inspect the responsive SaaS workspace, review the module layout with
            clearly labelled sample data, and verify live FastAPI health connectivity.
          </p>
          <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/dashboard"
              className={cn(buttonVariants({ size: "lg" }), "h-11 gap-2 px-6")}
            >
              Open Dashboard
              <ArrowRight className="size-4" />
            </Link>
            <a
              href="#features"
              className={cn(
                buttonVariants({ variant: "outline", size: "lg" }),
                "h-11 px-6"
              )}
            >
              Review Capabilities
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}

export function LandingFooter() {
  return (
    <footer className="mt-auto border-t border-border bg-card/50">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-3 sm:col-span-2">
            <BrandLogo />
            <p className="max-w-sm text-xs leading-relaxed text-muted-foreground">
              See your potential. Find your opportunity. An AI-powered career
              intelligence platform built with Next.js, FastAPI, and Python ML.
            </p>
          </div>

          <div className="space-y-2.5 text-xs">
            <p className="font-semibold text-foreground">Navigation</p>
            <ul className="space-y-2 text-muted-foreground">
              <li>
                <a href="#features" className="hover:text-foreground">
                  Features
                </a>
              </li>
              <li>
                <a href="#how-it-works" className="hover:text-foreground">
                  How It Works
                </a>
              </li>
              <li>
                <a href="#benefits" className="hover:text-foreground">
                  Benefits
                </a>
              </li>
              <li>
                <Link href="/dashboard" className="hover:text-foreground">
                  Dashboard Preview
                </Link>
              </li>
            </ul>
          </div>

          <div className="space-y-2.5 text-xs">
            <p className="font-semibold text-foreground">System Status</p>
            <ApiStatusBadge showDetails />
            <p className="text-muted-foreground">
              Live check against FastAPI{" "}
              <code className="rounded bg-muted px-1 py-0.5 font-mono text-[11px]">
                GET /api/health
              </code>
            </p>
          </div>
        </div>

        <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-t border-border pt-6 text-xs text-muted-foreground">
          <p>© 2026 CareerLens AI. Application Foundation (Milestone 2).</p>
          <p>Demonstration metrics on the dashboard use static sample data.</p>
        </div>
      </div>
    </footer>
  );
}
