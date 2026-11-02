// useHashRoute — minimal hash-based routing (#/, #/analyst, #/overview, …).
// Five flat pages plus a homepage don't justify a router dependency; the
// hash keeps URLs shareable and the back button working without any server
// config. An empty or unknown hash shows the homepage.

import { useCallback, useEffect, useState } from "react";
import { HOME_ROUTE, isRouteId, type AppRoute } from "../navigation";

function readHash(): AppRoute {
  const value = window.location.hash.replace(/^#\/?/, "");
  return isRouteId(value) ? value : HOME_ROUTE;
}

export function useHashRoute(): [AppRoute, (route: AppRoute) => void] {
  const [route, setRoute] = useState<AppRoute>(readHash);

  useEffect(() => {
    const onChange = () => setRoute(readHash());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const navigate = useCallback((next: AppRoute) => {
    window.location.hash = next === HOME_ROUTE ? "/" : `/${next}`;
  }, []);

  return [route, navigate];
}
