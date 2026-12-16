/**
 * Photos for the home page. Each `src` is a path under public/ (for example "/images/hero-vancouver.jpg").
 * Leave src null to show the built-in illustration instead, so no request is made for a missing file.
 * Use landscape JPG or WebP, about 1600px wide, under 300 KB. Credit the photographer in `credit` if the licence asks.
 */
export const HERO_PHOTO = { src: null, alt: "", credit: null };

export const REGIONS = [
  { city: "Vancouver", region: "Lower Mainland", src: null },
  { city: "Victoria", region: "Vancouver Island", src: null },
  { city: "Kelowna", region: "Okanagan", src: null },
  { city: "Surrey", region: "Fraser Valley", src: null },
  { city: "Kamloops", region: "Thompson", src: null },
  { city: "Prince George", region: "Northern BC", src: null },
];
