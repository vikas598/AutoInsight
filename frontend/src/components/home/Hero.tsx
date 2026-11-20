// Hero — dark navy introduction. The visual on the right is a decorative
// composition of chart shapes: it carries no figures, so nothing in it can
// be mistaken for business data. If a licensed photo is configured in
// homeImages.ts it sits behind everything under a navy gradient.

import { ArrowRight, BarChart3, MessageSquareText, ShieldCheck, Users } from "lucide-react";
import { HOME_IMAGES } from "./homeImages";

interface Props {
  onExplore: () => void;
  onHowItWorks: () => void;
}

const HIGHLIGHTS = [
  { icon: MessageSquareText, label: "Plain-language analytics" },
  { icon: BarChart3, label: "Forecasts and trends" },
  { icon: Users, label: "Segments and unusual records" },
  { icon: ShieldCheck, label: "Approval-controlled data changes" },
];

export function Hero({ onExplore, onHowItWorks }: Props) {
  const photo = HOME_IMAGES.hero;

  return (
    <section aria-labelledby="hero-heading" className="relative isolate overflow-hidden bg-navy-950 text-white">
      {/* Background: optional photo, then gradients */}
      {photo && (
        <img src={photo.src} alt={photo.alt} className="absolute inset-0 -z-20 h-full w-full object-cover object-right" />
      )}
      <div
        aria-hidden
        className={`absolute inset-0 -z-10 ${photo
          ? "bg-gradient-to-r from-navy-950 via-navy-950/90 to-navy-950/30"
          : "bg-[radial-gradient(ellipse_at_75%_40%,rgb(37_99_235/0.28),transparent_60%),radial-gradient(ellipse_at_10%_100%,rgb(28_41_77/0.9),transparent_55%)]"}`}
      />
      <div aria-hidden className="absolute -right-32 -top-40 -z-10 h-[36rem] w-[36rem] animate-glow rounded-full bg-[radial-gradient(circle,rgb(37_99_235/0.32),transparent_65%)] blur-2xl" />
      <div aria-hidden className="absolute inset-0 -z-10 bg-[linear-gradient(rgb(255_255_255/0.03)_1px,transparent_1px),linear-gradient(90deg,rgb(255_255_255/0.03)_1px,transparent_1px)] bg-[size:48px_48px] [mask-image:linear-gradient(to_bottom,black,transparent)]" />

      <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-12 px-4 pb-16 pt-14 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:pb-24 lg:pt-20">
        <div className="stagger">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#60a5fa]">
            AI business intelligence for any PostgreSQL database
          </p>
          <h1 id="hero-heading" className="mt-4 text-4xl font-semibold leading-[1.08] tracking-tight sm:text-5xl">
            Your business data has answers.
            <span className="block text-[#60a5fa]">Ask the right questions.</span>
          </h1>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-navy-100 sm:text-lg">
            Connect your own database, or try the built-in demos for a car dealership, a retailer, a hospital and a
            stock market. Turn their records into clear answers, forecasts and safer decisions — by asking in plain language.
          </p>

          <div className="mt-8 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={onExplore}
              className="focus-ring-navy group inline-flex h-11 items-center gap-2 rounded-control bg-primary px-5 text-sm font-semibold text-white shadow-raised transition-[background-color,transform,box-shadow] duration-200 hover:-translate-y-0.5 hover:bg-primary-hover hover:shadow-[0_10px_30px_-8px_rgb(37_99_235/0.7)] active:translate-y-0"
            >
              Explore AutoInsight
              <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" aria-hidden />
            </button>
            <button
              type="button"
              onClick={onHowItWorks}
              className="focus-ring-navy inline-flex h-11 items-center gap-2 rounded-control border border-white/25 px-5 text-sm font-semibold text-white transition-colors hover:bg-white/5"
            >
              See how it works
            </button>
          </div>

          <ul className="mt-10 grid max-w-xl grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
            {HIGHLIGHTS.map(({ icon: Icon, label }) => (
              <li key={label} className="group flex flex-col gap-2 text-sm leading-snug text-navy-100">
                <Icon className="h-5 w-5 text-[#60a5fa] transition-transform duration-300 group-hover:-translate-y-0.5 group-hover:scale-110" aria-hidden />
                {label}
              </li>
            ))}
          </ul>
        </div>

        <HeroVisual />
      </div>
    </section>
  );
}

/** Decorative dashboard shapes — no numbers, hidden from assistive tech. */
function HeroVisual() {
  const glass = "rounded-card border border-white/10 bg-white/[0.06] p-4 shadow-overlay backdrop-blur-md";
  const label = "h-2 rounded-full bg-white/25";

  return (
    <div aria-hidden className="relative mx-auto hidden w-full max-w-[520px] animate-scale-in [animation-delay:250ms] sm:block">
      <div className="grid grid-cols-5 gap-4">
        {/* Trend card */}
        <div className={`${glass} col-span-3 mt-8 animate-float`}>
          <div className={`${label} w-24`} />
          <svg viewBox="0 0 220 110" className="mt-4 w-full">
            {[18, 30, 24, 42, 36, 55, 48, 66, 60, 78].map((h, i) => (
              <rect key={i} x={6 + i * 21} y={104 - h} width="13" height={h} rx="2" fill="#2563eb" opacity={0.35 + i * 0.05}
                    className="origin-bottom animate-grow-y [transform-box:fill-box]" style={{ animationDelay: `${400 + i * 60}ms` }} />
            ))}
            <polyline points="12,80 33,72 54,76 75,58 96,62 117,46 138,50 159,34 180,38 201,20"
                      fill="none" stroke="#60a5fa" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round"
                      pathLength={400} strokeDasharray="400" className="animate-draw [animation-delay:700ms]" />
            <circle cx="201" cy="20" r="4" fill="#93c5fd" className="origin-center animate-ping-soft [transform-box:fill-box]" />
            <circle cx="201" cy="20" r="4" fill="#93c5fd" className="animate-fade-in [animation-delay:2200ms]" />
          </svg>
        </div>

        {/* Ranked bars card */}
        <div className={`${glass} col-span-2 animate-float [animation-delay:-1.5s]`}>
          <div className={`${label} w-16`} />
          <div className="mt-4 space-y-3">
            {[92, 74, 56, 40, 28].map((w, i) => (
              <div key={w} className="flex items-center gap-2">
                <div className="h-1.5 w-6 rounded-full bg-white/15" />
                <div className="h-2 origin-left animate-grow-x rounded-full bg-[#3b82f6]" style={{ width: `${w}%`, animationDelay: `${600 + i * 90}ms` }} />
              </div>
            ))}
          </div>
        </div>

        {/* Distribution card */}
        <div className={`${glass} col-span-2 animate-float [animation-delay:-3s]`}>
          <div className={`${label} w-14`} />
          <svg viewBox="0 0 100 100" className="mx-auto mt-3 w-24 animate-[spin_40s_linear_infinite]">
            <circle cx="50" cy="50" r="36" fill="none" stroke="rgb(255 255 255 / 0.1)" strokeWidth="12" />
            <circle cx="50" cy="50" r="36" fill="none" stroke="#3b82f6" strokeWidth="12" strokeDasharray="140 226" strokeLinecap="round" transform="rotate(-90 50 50)" />
            <circle cx="50" cy="50" r="36" fill="none" stroke="#10b981" strokeWidth="12" strokeDasharray="50 226" strokeDashoffset="-148" strokeLinecap="round" transform="rotate(-90 50 50)" />
          </svg>
        </div>

        {/* Conversation card */}
        <div className={`${glass} col-span-3 -mt-8 space-y-2.5 self-end animate-float [animation-delay:-4.5s]`}>
          <div className="ml-auto h-7 w-3/5 animate-slide-in-right rounded-xl rounded-br-sm bg-primary/80 [animation-delay:900ms]" />
          <div className="flex items-start gap-2">
            <div className="h-6 w-6 shrink-0 rounded-control bg-white/15" />
            <div className="flex-1 space-y-1.5">
              <div className={`${label} w-full origin-left animate-grow-x [animation-delay:1300ms]`} />
              <div className={`${label} w-4/5 origin-left animate-grow-x [animation-delay:1450ms]`} />
              <div className={`${label} w-2/5 origin-left animate-grow-x [animation-delay:1600ms]`} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
