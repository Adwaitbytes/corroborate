"use client";

import { usePathname } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";

import { cn } from "@/lib/utils";

// On the landing page the header floats over the hero art until the art has scrolled away.
const SOLID_AFTER_PX = 120;

export function HeaderShell({ children }: { children: ReactNode }) {
  const onLanding = usePathname() === "/";
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    if (!onLanding) return;
    const update = () => setScrolled(window.scrollY > SOLID_AFTER_PX);
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, [onLanding]);

  const overlay = onLanding && !scrolled;
  return (
    <header
      data-overlay={overlay}
      className={cn(
        "group/header z-40 transition-[background-color,border-color,top] duration-300 ease-out motion-reduce:transition-none",
        onLanding ? "fixed inset-x-0" : "sticky",
        overlay
          ? "top-3 border-b border-transparent bg-transparent sm:top-5"
          : "top-0 border-b border-foreground/12 bg-background/85 backdrop-blur-md supports-[backdrop-filter]:bg-background/75",
      )}
    >
      {children}
    </header>
  );
}
