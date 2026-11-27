import { useEffect } from "react";
import { useMarketplace } from "../app/providers/MarketplaceProvider";
import { toast } from "../lib/toast";
import { HeroSection } from "../features/home/components/HeroSection";
import { BenefitsSection } from "../features/home/components/BenefitsSection";
import { CategoriesSection } from "../features/home/components/CategoriesSection";
import { FlashSaleSection } from "../features/home/components/FlashSaleSection";
import { FeaturedSection } from "../features/home/components/FeaturedSection";
import { EditorialSection } from "../features/home/components/EditorialSection";
import { NewsletterSection } from "../features/home/components/NewsletterSection";
import { RecommendedSection } from "../features/home/components/RecommendedSection";
export default function HomePage() {
  const { platformNotice } = useMarketplace();
  useEffect(() => {
    if (!platformNotice.trim()) return;
    toast.info(platformNotice, {
      id: "platform-notice",
      title: "Thông báo hệ thống",
    });
  }, [platformNotice]);
  return (
    <main>
      <HeroSection />
      <BenefitsSection />
      <CategoriesSection />
      <FlashSaleSection />
      <FeaturedSection />
      <RecommendedSection />
      <EditorialSection />
      <NewsletterSection />
    </main>
  );
}
