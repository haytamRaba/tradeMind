import { BookOpen, ExternalLink, GraduationCap, Layers3, ShieldCheck } from "lucide-react";
import { Card } from "@/components/Card";
import { SectionHeader } from "@/components/SectionHeader";

const learningPaths = [
  {
    title: "Market foundations",
    description: "Understand how listed shares, market orders, and exchange sessions work.",
    icon: BookOpen,
    status: "Planned",
  },
  {
    title: "Company analysis",
    description: "Read financial statements and combine company fundamentals with price analysis.",
    icon: Layers3,
    status: "Planned",
  },
  {
    title: "Risk and practice",
    description: "Learn position sizing, common risks, and how to practice before investing.",
    icon: ShieldCheck,
    status: "Planned",
  },
];

const resources = [
  {
    title: "Bourse de Casablanca e-learning",
    description: "Self-paced learning paths for investors, issuers, and futures markets.",
    href: "https://www.casablanca-bourse.com/investisseurs/se-former",
    source: "Bourse de Casablanca",
  },
  {
    title: "Educational tools",
    description: "Market education resources and a virtual trading simulation.",
    href: "https://www.casablanca-bourse.com/investisseurs/outils-pedagogiques",
    source: "Bourse de Casablanca",
  },
  {
    title: "Investor resources",
    description: "Guides and tools to help investors understand financial products and risks.",
    href: "https://www.ammc.ma/fr/espace-epargnants/tools-resources",
    source: "AMMC",
  },
];

export function Learning() {
  return (
    <div className="space-y-6">
      <SectionHeader
        title="Learning center"
        subtitle="A planned learning path for understanding markets, company analysis, and investment risk."
      />

      <div className="grid gap-4 md:grid-cols-3">
        {learningPaths.map(({ title, description, icon: Icon, status }, index) => (
          <Card key={title}>
            <div className="flex items-start justify-between gap-3">
              <div className="rounded-md border border-border bg-panel p-2 text-ink-secondary">
                <Icon size={18} />
              </div>
              <span className="text-[10px] uppercase tracking-wide text-muted">Step {index + 1}</span>
            </div>
            <h2 className="h3 mt-4">{title}</h2>
            <p className="mt-1.5 min-h-10 text-xs leading-relaxed text-ink-secondary">{description}</p>
            <span className="mt-4 inline-flex rounded-full border border-border px-2 py-1 text-[10px] uppercase tracking-wide text-muted">
              {status}
            </span>
          </Card>
        ))}
      </div>

      <section className="space-y-3">
        <div>
          <h2 className="h2">Recommended resources</h2>
          <p className="mt-1 text-xs text-ink-secondary">External resources from Moroccan market institutions.</p>
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          {resources.map((resource) => (
            <a
              key={resource.href}
              href={resource.href}
              target="_blank"
              rel="noreferrer"
              className="panel-white group flex items-start justify-between gap-4 p-4 transition hover:border-ink/30"
            >
              <div>
                <span className="text-[10px] uppercase tracking-wide text-muted">{resource.source}</span>
                <h3 className="mt-1 text-sm font-semibold text-ink">{resource.title}</h3>
                <p className="mt-1 text-xs leading-relaxed text-ink-secondary">{resource.description}</p>
              </div>
              <ExternalLink size={15} className="mt-1 shrink-0 text-muted group-hover:text-ink" />
            </a>
          ))}
        </div>
      </section>
      <p className="flex items-center gap-2 text-[11px] text-muted">
        <GraduationCap size={14} />
        Course tracking and in-app lessons are planned for a future release.
      </p>
    </div>
  );
}
