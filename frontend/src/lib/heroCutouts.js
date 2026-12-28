/**
 * Items cut out of their backgrounds for the red first screen, matched to a live listing by its exact title.
 * Only live lots are shown: when none of these is open, the first screen uses ordinary listing photos instead.
 * Replace these with real items at launch (transparent WebP in public/cutouts, cropped to the item).
 * slot: where it stands on large screens, in % of the item area. tag: where its price tag hangs, in % of the item.
 */
export const HERO_CUTOUTS = {
  "Two-person dome tent": { src: "/cutouts/tent.webp", slot: { left: -2, bottom: 0, width: 56, z: 1 }, tag: { left: 14, top: -16, tilt: -5 } },
  "White city bike, 56 cm frame": { src: "/cutouts/bike.webp", slot: { left: 27, bottom: 5, width: 72, z: 3 }, tag: { left: 34, top: 34, tilt: -4 } },
  "Cordless drill with two batteries and charger": { src: "/cutouts/drill.webp", slot: { left: 34, bottom: 61, width: 29, rotate: 8, z: 2 }, tag: { left: 92, top: 6, tilt: 5 } },
};
