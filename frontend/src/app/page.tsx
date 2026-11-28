import { LandingNavbar } from "@/components/landing/landing-navbar";
import { HeroSection } from "@/components/landing/hero-section";
import { ProductShowcase } from "@/components/landing/product-showcase";

/**
 * CareerLens AI — Public Landing Page
 *
 * Stage 3: Hero section ✅
 * Stage 4: Product demonstration ✅
 * Stages 5-7: Remaining sections coming after Stage 4 approval.
 */
export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col bg-[#050811] text-foreground">
      <LandingNavbar />
      <main className="flex-1">
        <HeroSection />
        <ProductShowcase />
      </main>
    </div>
  );
}
