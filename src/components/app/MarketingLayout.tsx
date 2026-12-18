import { useEffect, useState, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { Link } from "@tanstack/react-router";
import { Button } from "@/components/ui/button";
import { Logo } from "./Logo";
import { ThemeToggle } from "./ThemeToggle";

export function MarketingLayout({ children }: { children: ReactNode }) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on(); window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-40 px-3 pt-3 sm:px-6">
        <div className={cn("relative mx-auto flex h-14 max-w-6xl items-center gap-6 rounded-2xl border px-4 backdrop-blur-xl transition-[background-color,border-color,box-shadow] duration-300", scrolled ? "border-border bg-card/75 shadow-card" : "border-border/60 bg-card/45")}>
          <Link to="/" aria-label="CareerPilot AI home"><Logo /></Link>
          <nav className="absolute left-1/2 hidden -translate-x-1/2 gap-6 text-sm text-muted-foreground md:flex">
            <Link to="/product" className="hover:text-foreground">Product</Link>
            <Link to="/privacy" className="hover:text-foreground">Privacy</Link>
            <Link to="/about" className="hover:text-foreground">About</Link>
          </nav>
          <div className="ml-auto flex items-center gap-1.5">
            <ThemeToggle />
            <Button variant="ghost" size="sm" asChild className="hidden sm:inline-flex"><Link to="/login">Sign in</Link></Button>
            <Button size="sm" asChild><Link to="/signup">Get started</Link></Button>
          </div>
        </div>
      </header>
      {children}
      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-5 py-8 text-sm text-muted-foreground sm:flex-row sm:items-center">
          <Logo />
          <nav className="flex gap-5 sm:ml-auto"><Link to="/product" className="hover:text-foreground">Product</Link><Link to="/privacy" className="hover:text-foreground">Privacy</Link><Link to="/about" className="hover:text-foreground">About</Link></nav>
          <span>© 2026 CareerPilot AI</span>
        </div>
      </footer>
    </div>
  );
}

export function SimplePage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <MarketingLayout>
      <main className="mx-auto max-w-2xl px-5 py-16">
        <h1 className="font-display text-6xl leading-none">{title}</h1>
        <div className="mt-6 space-y-4 leading-relaxed text-muted-foreground">{children}</div>
      </main>
    </MarketingLayout>
  );
}
