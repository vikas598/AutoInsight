// Suggested questions for the AI Analyst, per database. Each maps to a
// capability the backend actually implements for that database: SQL reads
// everywhere; forecasts, segments and anomaly checks only where the database
// has the "insights" feature (the dealership, for now).
//
// Hand-written for the built-in demo databases. Phase 3 replaces this with
// per-database profiles (generated for custom databases).

import {
  Activity,
  BarChart3,
  Building2,
  CalendarClock,
  Coins,
  Filter,
  LineChart,
  PackageX,
  ScanSearch,
  Stethoscope,
  TrendingUp,
  Users,
  type LucideIcon,
} from "lucide-react";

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
  /** Period covered by the records; null when unknown (custom databases). */
  coverage: string | null;
  prompts: readonly SuggestedPrompt[];
}

/**
 * The built-in generators (database/…/generate_seed_data.py) all produce
 * Jan 2022 – Dec 2024. Prompts name explicit years so they don't silently
 * assume current-period data exists.
 */
const DEMO_COVERAGE = "January 2022 – December 2024";

const GUIDES: Record<string, AnalystGuide> = {
  dealership: {
    about: "your dealership",
    blurb: "Ask in plain language about sales, inventory, customers, leads and service — or request forecasts, customer segments and anomaly checks.",
    coverage: DEMO_COVERAGE,
    prompts: [
      { category: "Sales",        icon: BarChart3,  question: "Which vehicle models sold the most in 2024?" },
      { category: "Trends",       icon: LineChart,  question: "Show me the monthly sales trend." },
      { category: "Forecast",     icon: TrendingUp, question: "Forecast sales for the next 3 months." },
      { category: "Segmentation", icon: Users,      question: "Segment customers by spending behavior." },
      { category: "Anomalies",    icon: ScanSearch, question: "Find unusual sales transactions." },
      { category: "Leads",        icon: Filter,     question: "Analyze lead conversion by source." },
    ],
  },
  retail: {
    about: "your stores",
    blurb: "Ask in plain language about stores, products, customers, orders, inventory and returns.",
    coverage: DEMO_COVERAGE,
    prompts: [
      { category: "Revenue",   icon: BarChart3, question: "Which product categories brought in the most revenue in 2024?" },
      { category: "Trends",    icon: LineChart, question: "Show the monthly number of orders." },
      { category: "Stores",    icon: Building2, question: "Compare total sales by store in 2024." },
      { category: "Customers", icon: Users,     question: "Who are the top 10 customers by total spend?" },
      { category: "Returns",   icon: PackageX,  question: "Which products are returned most often?" },
      { category: "Inventory", icon: Filter,    question: "Which products are low on stock?" },
    ],
  },
  clinic: {
    about: "your hospital",
    blurb: "Ask in plain language about departments, doctors, patients, appointments, treatments and invoices.",
    coverage: DEMO_COVERAGE,
    prompts: [
      { category: "Departments",  icon: Building2,     question: "Which departments had the most appointments in 2024?" },
      { category: "Trends",       icon: LineChart,     question: "Show the monthly number of appointments." },
      { category: "No-shows",     icon: CalendarClock, question: "What share of appointments were no-shows each year?" },
      { category: "Doctors",      icon: Stethoscope,   question: "Which doctors completed the most appointments in 2024?" },
      { category: "Billing",      icon: Coins,         question: "What was the total invoiced amount by department in 2024?" },
      { category: "Teleconsults", icon: Activity,      question: "How has the share of teleconsultations changed by year?" },
    ],
  },
  markets: {
    about: "these markets",
    blurb: "Ask in plain language about the companies, the index, gold and silver prices, dividends, investors and trades. All of it is synthetic demo data.",
    coverage: DEMO_COVERAGE,
    prompts: [
      { category: "Prices",    icon: LineChart,  question: "Show the index's closing value at the end of each month." },
      { category: "Gold",      icon: TrendingUp, question: "How did gold's price change during March 2023?" },
      { category: "Companies", icon: Building2,  question: "Which companies paid the most dividends in 2024?" },
      { category: "Investors", icon: Users,      question: "Which 10 investors traded the most by value in 2024?" },
      { category: "Volume",    icon: BarChart3,  question: "Which month had the highest trading volume?" },
      { category: "Sectors",   icon: Filter,     question: "List the companies by sector." },
    ],
  },
};

/** The guide for a database; a neutral one for custom databases. */
export function analystGuide(connectionId: string, name: string): AnalystGuide {
  return GUIDES[connectionId] ?? {
    about: name,
    blurb: "Ask in plain language about the data in this database. AutoInsight reads its tables and columns to answer.",
    coverage: null,
    prompts: [],
  };
}
