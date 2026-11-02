// Homepage image slots. Both are empty by design: the page renders a
// gradient-and-dashboard treatment until licensed photography is added.
//
// To add a photo: put the file in frontend/public/home/ and set the path
// here, e.g. hero: { src: "/home/hero.jpg", alt: "…" }. Layout, overlays and
// text contrast are already handled — no other change is needed.

export interface HomeImage {
  /** Public path, e.g. "/home/hero.jpg". */
  src: string;
  /** Describe the photo; use "" if it is purely decorative. */
  alt: string;
}

export const HOME_IMAGES: { hero: HomeImage | null; cta: HomeImage | null } = {
  hero: null,
  cta: null,
};
