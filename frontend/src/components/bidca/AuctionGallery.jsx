/**
 * AuctionGallery - main image with thumbnail strip. Props: images (string[]), title.
 */
import React, { useState, useEffect } from "react";
import { ImageOff, ChevronLeft, ChevronRight } from "lucide-react";

export default function AuctionGallery({ images = [], title }) {
  const [i, setI] = useState(0);
  useEffect(() => { setI(0); }, [images]);
  const n = images.length;
  return (
    <div>
      <div className="relative aspect-[5/4] overflow-hidden rounded-[20px] bg-wash">
        {n ? <img src={images[i]} alt={title} className="h-full w-full object-cover" /> : (
          <div className="flex h-full w-full items-center justify-center text-ink-3"><ImageOff size={40} strokeWidth={1.5} /></div>
        )}
        {n > 1 && (
          <>
            <button type="button" aria-label="Previous image" onClick={() => setI((i + n - 1) % n)} className="absolute left-3 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full bg-white shadow"><ChevronLeft size={18} /></button>
            <button type="button" aria-label="Next image" onClick={() => setI((i + 1) % n)} className="absolute right-3 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full bg-white shadow"><ChevronRight size={18} /></button>
            <span className="absolute bottom-3.5 right-4 rounded-full bg-ink/75 px-2.5 py-1 font-mono text-xs text-white">{i + 1} / {n}</span>
          </>
        )}
      </div>
      {n > 1 && (
        <div className="mt-3 flex gap-2.5 overflow-x-auto pb-1">
          {images.map((src, k) => (
            <button key={src + k} type="button" onClick={() => setI(k)} aria-label={`Show image ${k + 1}`} aria-current={k === i}
              className={`h-16 w-16 shrink-0 overflow-hidden rounded-[10px] border-2 ${k === i ? "border-ink" : "border-transparent"}`}>
              <img src={src} alt="" className="h-full w-full object-cover" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
