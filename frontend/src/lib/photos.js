/**
 * Photos for the home page. Each `src` is a path under public/ (for example "/images/hero-vancouver.jpg").
 * Leave src null to show the built-in illustration instead, so no request is made for a missing file.
 * Use landscape JPG or WebP, about 1600px wide, under 300 KB. Credit the photographer in `credit` if the licence asks.
 */
export const HERO_PHOTO = {
  src: "/images/hero-false-creek.jpg",
  alt: "Boats in the False Creek marina, with downtown Vancouver and the North Shore mountains behind",
  credit: null, // Unsplash photo hgP_wazk0pA (Unsplash licence: free to use, credit optional)
};

export const REGIONS = [
  { city: "Vancouver", region: "Lower Mainland", src: "/images/vancouver-tile.jpg" }, // Unsplash W6UOPaT67fI
  { city: "Victoria", region: "Vancouver Island", src: "/images/victoria-tile.jpg" }, // Unsplash jgO1rPhqdEw
  { city: "Kelowna", region: "Okanagan", src: "/images/kelowna-tile.jpg" }, // Unsplash edr9kFO9qYI
  { city: "Surrey", region: "Fraser Valley", src: "/images/surrey-tile.jpg" }, // Unsplash uCG04iqR7z8 (Fraser Valley-style farmland)
  { city: "Kamloops", region: "Thompson", src: "/images/kamloops-tile.jpg" }, // Unsplash -WBx3KzcuM0
  { city: "Prince George", region: "Northern BC", src: "/images/prince-george-tile.jpg" }, // Unsplash -XfPqk0lrc0 (northern BC river)
];

/**
 * Category tile photos on the home page, keyed by category name. A missing or null entry shows the text-only tile.
 * Small landscape JPGs (about 800px wide, under 120 KB) in public/images/categories/.
 */
// All from Unsplash (free licence, no credit required).
const cat = (file) => `/images/categories/${file}.jpg`;
export const CATEGORY_PHOTOS = {
  "Electronics": cat("electronics"),
  "Vehicles": cat("vehicles"),
  "Collectibles & Art": cat("collectibles-art"),
  "Fashion": cat("fashion"),
  "Home & Garden": cat("home-garden"),
  "Sports & Outdoors": cat("sports-outdoors"),
  "Toys & Games": cat("toys-games"),
  "Books & Media": cat("books-media"),
  "Jewelry & Watches": cat("jewelry-watches"),
  "Musical Instruments": cat("musical-instruments"),
  "Tools & Equipment": cat("tools-equipment"),
  "Other": cat("other"),
};
