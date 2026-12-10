import { CapabilitiesSection } from "@/components/landing/capabilities-section";
import { ClosingCtaSection } from "@/components/landing/closing-cta-section";
import { HeroSection } from "@/components/landing/hero-section";
import { LandingFooter } from "@/components/landing/landing-footer";
import { LandingNavbar } from "@/components/landing/landing-navbar";
import { ProductShowcase } from "@/components/landing/product-showcase";
import { WorkflowSection } from "@/components/landing/workflow-section";

/**
 * CareerLens AI — Public Landing Page (Optical Precision Architecture)
 */
export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <LandingNavbar />
      <main id="main-content" className="flex-1">
        <HeroSection />
        <ProductShowcase />
        <CapabilitiesSection />
        <WorkflowSection />
        <ClosingCtaSection />
      </main>
      <LandingFooter />
    </div>
  );
}
