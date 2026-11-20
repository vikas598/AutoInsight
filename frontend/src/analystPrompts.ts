// What the AI Analyst's welcome screen and suggestion chips show for a
// database. The text and questions come from the database's profile
// (GET /api/db/{id}/profile): hand-written for the built-in demo databases,
// generated from the schema for databases added by URI. This file only picks
// an icon per category and supplies a neutral guide while the profile loads.

import {
  Activity,
  BarChart3,
  Building2,
  CalendarClock,
  Coins,
  Filter,
  LineChart,
  MessageSquare,
  Package,
  PackageX,
  ScanSearch,
  Stethoscope,
  TrendingUp,
  Users,
  type LucideIcon,
} from "lucide-react";
import type { Profile } from "./types";

export interface SuggestedPrompt {
  category: string;
  question: string;
  icon: LucideIcon;
}

export interface AnalystGuide {
  /** Finishes "What would you like to know about …?" */
  about: string;
  /** What can be asked, in one or two sentences. */
  blurb: string;
  /** Period covered by the records; null when unknown. */
  coverage: string | null;
  prompts: readonly SuggestedPrompt[];
}

// First matching keyword in the category picks the icon
const ICONS: [RegExp, LucideIcon][] = [
  [/forecast|predict/i, TrendingUp],
  [/segment|customer|investor|patient|people|user|member/i, Users],
  [/anomal|unusual|outlier/i, ScanSearch],
  [/trend|price|month|time|growth/i, LineChart],
  [/return|refund/i, PackageX],
  [/inventor|stock|product|item/i, Package],
  [/doctor|clinic|health|treat/i, Stethoscope],
  [/no-?show|appoint|schedul/i, CalendarClock],
  [/bill|revenue|money|payment|invoice|dividend|cost|spend/i, Coins],
  [/store|depart|compan|branch|region|sector/i, Building2],
  [/tele|activity|volume|traffic/i, Activity],
  [/lead|breakdown|filter|category|type/i, Filter],
  [/sale|order|count|total/i, BarChart3],
];

export function iconFor(category: string): LucideIcon {
  return ICONS.find(([re]) => re.test(category))?.[1] ?? MessageSquare;
}

/** The guide for a database, from its profile (or a neutral one while it loads). */
export function analystGuide(profile: Profile | null, fallbackName: string): AnalystGuide {
  if (!profile) {
    return {
      about: fallbackName,
      blurb: "Ask in plain language about the data in this database.",
      coverage: null,
      prompts: [],
    };
  }
  return {
    about: profile.about,
    blurb: profile.blurb,
    coverage: profile.date_range?.label ?? null,
    prompts: profile.suggestions.map((s) => ({ ...s, icon: iconFor(s.category) })),
  };
}
