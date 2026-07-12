import AuroraBackground from '@/components/landing/AuroraBackground';
import Navbar from '@/components/landing/Navbar';
import HeroSection from '@/components/landing/HeroSection';
import HeroComposition from '@/components/landing/HeroComposition';

export default function Home() {
  return (
    <div
      className="w-full overflow-hidden relative"
      style={{
        background:
          'linear-gradient(180deg, rgba(21,22,24,0.56) 0%, #0d0e10 55%, #0a0b0c 100%)',
      }}
    >
      <div className="max-w-[1500px] mx-auto relative pb-5">
        {/* Aurora background effects */}
        <AuroraBackground />

        {/* Main content layer */}
        <div className="relative z-[1]">
          {/* Navigation */}
          <Navbar />

          {/* Hero area - stacks vertically on mobile, side-by-side on desktop */}
          <div className="flex flex-col md:flex-row items-center gap-6 pt-12 md:pt-[70px] px-6 sm:px-10 md:px-16">
            {/* Left column - text content */}
            <HeroSection />

            {/* Right column - interactive 3D composition (hidden on mobile via internal class) */}
            <HeroComposition />
          </div>
        </div>
      </div>
    </div>
  );
}
