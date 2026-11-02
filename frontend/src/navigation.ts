// Navigation — the five top-level destinations, in sidebar order.

import {
  Bot,
  Database,
  LayoutDashboard,
  ShieldCheck,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";

export type RouteId = "overview" | "analyst" | "insights" | "actions" | "data";

export interface NavItem {
  id: RouteId;
  label: string;
  icon: LucideIcon;
  /** One line shown under the page title in the topbar. */
  description: string;
}

export const NAV_ITEMS: readonly NavItem[] = [
  {
    id: "overview",
    label: "Overview",
    icon: LayoutDashboard,
    description: "A clear view of your dealership’s performance",
  },
  {
    id: "analyst",
    label: "AI Analyst",
    icon: Bot,
    description: "Ask about sales, inventory, customers, leads and service",
  },
  {
    id: "insights",
    label: "Insights & Forecasts",
    icon: TrendingUp,
    description: "Explore historical performance and predictive patterns",
  },
  {
    id: "actions",
    label: "Action Center",
    icon: ShieldCheck,
    description: "Review AI-proposed data changes and their audit trail",
  },
  {
    id: "data",
    label: "Data & Settings",
    icon: Database,
    description: "Explore the connected database and view system settings",
  },
];

export const DEFAULT_ROUTE: RouteId = "analyst";

/** The public homepage. Not an app destination, so not in NAV_ITEMS. */
export const HOME_ROUTE = "home";
/** Anything the address bar can show: the homepage or an app page. */
export type AppRoute = RouteId | typeof HOME_ROUTE;

export function isRouteId(value: string): value is RouteId {
  return NAV_ITEMS.some((item) => item.id === value);
}

export function getNavItem(id: RouteId): NavItem {
  return NAV_ITEMS.find((item) => item.id === id)!;
}
