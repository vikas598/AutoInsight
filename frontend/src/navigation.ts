// Navigation — the five top-level destinations, in sidebar order.

import {
  Bot,
  Users,
  Database,
  LayoutDashboard,
  ShieldCheck,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";

export type RouteId = "overview" | "analyst" | "insights" | "actions" | "data" | "users";

export interface NavItem {
  id: RouteId;
  label: string;
  icon: LucideIcon;
  /** One line shown under the page title in the topbar. */
  description: string;
  /** Shown only to admins. */
  adminOnly?: boolean;
}

export const NAV_ITEMS: readonly NavItem[] = [
  {
    id: "overview",
    label: "Overview",
    icon: LayoutDashboard,
    description: "Key figures at a glance",
  },
  {
    id: "analyst",
    label: "AI Analyst",
    icon: Bot,
    description: "Ask questions about your data in plain language",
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
    description: "Review AI-proposed data changes on every database, and their audit trail",
  },
  {
    id: "data",
    label: "Data & Settings",
    icon: Database,
    description: "Explore the database and view system settings",
  },
  {
    id: "users",
    label: "Users",
    icon: Users,
    description: "Accounts and roles",
    adminOnly: true,
  },
];

export const DEFAULT_ROUTE: RouteId = "analyst";

/** The public homepage. Not an app destination, so not in NAV_ITEMS. */
export const HOME_ROUTE = "home";
/** Account pages (#/login, #/signup). */
export type AuthRoute = "login" | "signup";
/** Anything the address bar can show: the homepage, an account page or an app page. */
export type AppRoute = RouteId | typeof HOME_ROUTE | AuthRoute;

export function isAuthRoute(value: string): value is AuthRoute {
  return value === "login" || value === "signup";
}

export function isRouteId(value: string): value is RouteId {
  return NAV_ITEMS.some((item) => item.id === value);
}

export function getNavItem(id: RouteId): NavItem {
  return NAV_ITEMS.find((item) => item.id === id)!;
}
