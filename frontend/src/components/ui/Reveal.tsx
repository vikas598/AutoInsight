// Reveal — plays its entrance animation the first time it scrolls into view.
// `className` carries the animation: "reveal" fades the block up, "stagger"
// fades its children up one after another. Until visible the block is held
// at opacity 0 (`reveal-pending`); without IntersectionObserver it shows at
// once.

import { useEffect, useRef, useState, type ElementType, type ReactNode } from "react";

interface Props {
  as?: ElementType;
  className?: string;
  children: ReactNode;
  [attr: string]: unknown;
}

export function Reveal({ as: Tag = "div", className = "", children, ...rest }: Props) {
  const ref = useRef<HTMLElement>(null);
  const [visible, setVisible] = useState(() => typeof IntersectionObserver === "undefined");

  useEffect(() => {
    const el = ref.current;
    if (visible || !el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setVisible(true);
          io.disconnect();
        }
      },
      { rootMargin: "0px 0px -10% 0px", threshold: 0.1 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [visible]);

  return (
    <Tag ref={ref} className={`${className} ${visible ? "" : "reveal-pending"}`} {...rest}>
      {children}
    </Tag>
  );
}
