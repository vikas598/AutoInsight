// Hero — large staggered headline over a 3D conveyor in which loose cubes
// gather into blocks. The visual is decorative and carries no figures, so
// nothing in it can be mistaken for business data.
//
// three.js is loaded on demand. Without WebGL the hero still shows all of its
// text.

import { useEffect, useRef, useState, type PointerEvent } from "react";
import type { CubeScene, SceneFocus } from "./cubeScene";

/** Shown on the block under the pointer; same order as the scene's shapes. */
const CAPABILITIES = [
  "Plain-language analytics",
  "Forecasts and trends",
  "Segments and unusual records",
  "Approval-controlled data changes",
];

const line = "block whitespace-nowrap";

export function Hero() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const stageRef = useRef<HTMLSpanElement>(null);
  const frameRef = useRef<HTMLDivElement>(null);
  const tagRef = useRef<HTMLSpanElement>(null);
  const sceneRef = useRef<CubeScene | null>(null);
  const [reducedMotion] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  useEffect(() => {
    let cancelled = false;

    // The frame and tag follow the pointed-at block; written straight to the DOM
    // so that React doesn't re-render on every animation frame.
    const onFocus = ({ x, y, size, shape, visible }: SceneFocus) => {
      const frame = frameRef.current;
      const tag = tagRef.current;
      if (!frame || !tag) return;
      frame.style.opacity = visible ? "1" : "0";
      if (!visible) return;
      const side = size * 1.45;
      frame.style.width = frame.style.height = `${side}px`;
      frame.style.transform = `translate(${x - side / 2}px, ${y - side / 2}px)`;
      const text = CAPABILITIES[shape];
      if (tag.textContent !== text) tag.textContent = text;
    };

    import("./cubeScene")
      .then(({ createCubeScene }) => {
        if (cancelled || !canvasRef.current || !stageRef.current) return;
        sceneRef.current = createCubeScene({
          canvas: canvasRef.current, stage: stageRef.current, reducedMotion, onFocus,
        });
      })
      .catch((error) => console.warn("Hero animation unavailable:", error));

    // Web fonts change the text height, which moves the stage
    document.fonts?.ready.then(() => sceneRef.current?.resize());

    return () => {
      cancelled = true;
      sceneRef.current?.dispose();
      sceneRef.current = null;
    };
  }, [reducedMotion]);

  const point = (event: PointerEvent<HTMLElement>) => {
    const box = canvasRef.current?.getBoundingClientRect();
    if (box) sceneRef.current?.setPointer({ x: event.clientX - box.left, y: event.clientY - box.top });
  };
  // A tap stays selected after the finger lifts
  const leave = (event: PointerEvent<HTMLElement>) => {
    if (event.pointerType !== "touch") sceneRef.current?.setPointer(null);
  };

  return (
    <section
      aria-labelledby="hero-heading"
      onPointerMove={point}
      onPointerDown={point}
      onPointerLeave={leave}
      className="cursor-dot relative isolate flex min-h-[calc(100dvh-4rem)] flex-col overflow-hidden bg-paper font-herotext text-graphite"
    >
      <canvas ref={canvasRef} aria-hidden className="pointer-events-none absolute inset-0 -z-10 h-full w-full" />

      {/* Corner brackets and tag around the pointed-at block */}
      <div
        ref={frameRef}
        aria-hidden
        className="pointer-events-none absolute left-0 top-0 z-10 opacity-0 transition-opacity duration-200"
      >
        {["left-0 top-0 border-l border-t", "right-0 top-0 border-r border-t",
          "bottom-0 left-0 border-b border-l", "bottom-0 right-0 border-b border-r"].map((corner) => (
          <span key={corner} className={`absolute h-3 w-3 border-primary ${corner}`} />
        ))}
        <span className="absolute bottom-full left-1/2 mb-1 flex -translate-x-1/2 items-center gap-2 whitespace-nowrap border border-graphite/15 bg-paper px-3 py-1.5 text-xs font-semibold">
          <span className="h-2 w-2 bg-primary" />
          <span ref={tagRef}>{CAPABILITIES[0]}</span>
        </span>
      </div>

      <div className="relative mx-auto flex w-full max-w-[1520px] flex-1 flex-col px-5 pb-3 pt-5 sm:px-10">
        {/* Once the entrance animation ends, the gap is in its final place */}
        <h1
          id="hero-heading"
          onAnimationEnd={() => sceneRef.current?.resize()}
          className="stagger text-center font-hero text-[min(8.2vw,2.1rem)] font-bold leading-[1] tracking-[-0.015em] sm:text-[min(6.2vw,10vh,6.25rem)]"
        >
          {/* Lines are nudged either side of centre */}
          <span className="block">
            <span className={`${line} -translate-x-[0.3em]`}>Your business data </span>
            <span className={`${line} translate-x-[0.6em]`}>has answers. </span>
          </span>
          {/* Room for the block conveyor; the scene measures it */}
          <span ref={stageRef} aria-hidden className="block h-[calc(clamp(10rem,28vh,18rem)+2rem)]" />
          <span className="block">
            <span className={`${line} -translate-x-[0.4em]`}>Ask the right </span>
            <span className={`${line} translate-x-[0.7em]`}>
              questions
              <span aria-hidden className="ml-[0.1em] inline-block h-[0.17em] w-[0.17em] rounded-full bg-primary ring-[0.1em] ring-primary/25" />
              <span className="sr-only">.</span>
            </span>
          </span>
        </h1>

        <p className="mx-auto mt-6 max-w-xs border-l border-graphite/40 pl-3 text-base font-semibold leading-normal xl:absolute xl:right-10 xl:top-[calc(1.25rem+min(6.2vw,10vh,6.25rem))] xl:m-0 xl:w-[14rem]">
          Ask your database in plain English. Nothing risky changes without approval.
        </p>

        <div className="mt-auto flex items-end justify-between gap-4 pt-4 text-xs font-semibold uppercase text-graphite/70">
          <span>In / your database rows</span>
          <span className="text-right">Out / clear answers</span>
        </div>
      </div>
    </section>
  );
}
