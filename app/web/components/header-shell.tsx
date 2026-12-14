"use client";

import { usePathname } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";

import { cn } from "@/lib/utils";

// On the landing page the hero carries its own nav pill, so the bar only slides in once the hero has scrolled away.
const REVEAL_AFTER_PX = 560;

export function HeaderShell({ className, children }: { className: string; children: ReactNode }) {
  const onLanding = usePathname() === "/";
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    if (!onLanding) return;
    const update = () => setScrolled(window.scrollY > REVEAL_AFTER_PX);
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, [onLanding]);

  const hidden = onLanding && !scrolled;
  return (
    <header
      inert={hidden}
      className={cn(
        className,
        onLanding && "fixed inset-x-0 transition-transform duration-300 ease-out motion-reduce:transition-none",
        hidden && "-translate-y-full",
      )}
    >
      {children}
    </header>
  );
}
