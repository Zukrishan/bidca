import { useEffect } from "react";

const SITE = "BidCa";
export const DEFAULT_TITLE = "BidCa | British Columbia's auction house";

/** Sets document.title to "<title> | BidCa" (or the default title when title is empty). */
export default function usePageTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} | ${SITE}` : DEFAULT_TITLE;
  }, [title]);
}
