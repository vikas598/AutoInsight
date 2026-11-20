// useHashRoute — minimal hash-based routing. App pages carry the database
// they show, so two tabs can work on two databases and links open the right
// one:
//
//   #/                        homepage
//   #/db/retail/analyst       AI Analyst on the retail database
//   #/db/retail               same (the analyst is the default page)
//   #/analyst                 older link without a database: App redirects it
//                             to the last-used database
//
// Anything unrecognised shows the homepage. A handful of flat pages don't
// justify a router dependency; the hash keeps URLs shareable and the back
// button working without any server config.

import { useCallback, useEffect, useState } from "react";
import { DEFAULT_ROUTE, HOME_ROUTE, isAuthRoute, isRouteId, type AppRoute, type RouteId } from "../navigation";

export interface Location {
  route: AppRoute;
  /** Database id from the URL; null on the homepage or an older link. */
  dbId: string | null;
}

const DB_ID = /^[a-z0-9][a-z0-9-]{0,63}$/;

function readHash(): Location {
  const parts = window.location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  if (parts[0] === "db" && parts[1] && DB_ID.test(parts[1])) {
    const page = parts[2] ?? DEFAULT_ROUTE;
    return { route: isRouteId(page) ? page : DEFAULT_ROUTE, dbId: parts[1] };
  }
  if (parts.length === 1 && isRouteId(parts[0])) return { route: parts[0], dbId: null };
  if (parts.length === 1 && isAuthRoute(parts[0])) return { route: parts[0], dbId: null };
  return { route: HOME_ROUTE, dbId: null };
}

export function hrefFor(route: RouteId, dbId: string): string {
  return `#/db/${dbId}/${route}`;
}

export function useHashRoute(): [Location, (route: AppRoute, dbId?: string, replace?: boolean) => void] {
  const [location, setLocation] = useState<Location>(readHash);

  useEffect(() => {
    const onChange = () => setLocation(readHash());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  /** Go to a page; `dbId` defaults to the database in the current URL. */
  const navigate = useCallback((next: AppRoute, dbId?: string, replace = false) => {
    const target = next === HOME_ROUTE
      ? "#/"
      : isAuthRoute(next)
        ? `#/${next}`
        : hrefFor(next, dbId ?? readHash().dbId ?? "dealership");
    if (replace) {
      window.history.replaceState(null, "", target);
      setLocation(readHash());
    } else {
      window.location.hash = target.slice(1);
    }
  }, []);

  return [location, navigate];
}
