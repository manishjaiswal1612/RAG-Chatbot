import {
  ArrowRight,
  BadgeIndianRupee,
  BarChart3,
  Crosshair,
  Landmark,
  TrendingUp,
} from "lucide-react";

export type Scheme = {
  id: string;
  name: string;
  shortName: string;
  category: string;
  description: string;
  prompt: string;
  icon: typeof TrendingUp;
  accent: string;
};

export const SCHEMES: Scheme[] = [
  {
    id: "hdfc-elss-tax-saver-fund",
    name: "HDFC ELSS - Tax Saver Fund",
    shortName: "HDFC ELSS Tax Saver",
    category: "ELSS · Tax saver",
    description: "Equity-linked savings scheme for long-term growth with a three-year lock-in and Section 80C eligibility.",
    prompt: "Tell me about HDFC ELSS Tax Saver Fund lock-in, tax benefits, and key scheme details.",
    icon: BadgeIndianRupee,
    accent: "from-violet-500/20 to-indigo-500/10 text-violet-300 ring-violet-400/20",
  },
  {
    id: "hdfc-flexi-cap-fund",
    name: "HDFC Flexi Cap Fund",
    shortName: "HDFC Flexi Cap",
    category: "Flexi-cap · Diversified equity",
    description: "A multi-cap strategy that adjusts allocations across market segments according to market conditions.",
    prompt: "Tell me about HDFC Flexi Cap Fund investment strategy, risk profile, and key scheme details.",
    icon: Landmark,
    accent: "from-sky-500/20 to-cyan-500/10 text-sky-300 ring-sky-400/20",
  },
  {
    id: "hdfc-mid-cap-fund",
    name: "HDFC Mid Cap Fund",
    shortName: "HDFC Mid Cap",
    category: "Mid-cap · Equity",
    description: "Focuses on mid-sized companies with growth potential and a benchmark of Nifty Midcap 150.",
    prompt: "Tell me about HDFC Mid Cap Fund benchmark, investment approach, and key scheme details.",
    icon: BarChart3,
    accent: "from-emerald-500/20 to-teal-500/10 text-emerald-300 ring-emerald-400/20",
  },
  {
    id: "hdfc-focused-fund",
    name: "HDFC Focused Fund",
    shortName: "HDFC Focused",
    category: "Focused · Equity",
    description: "Concentrates in a focused portfolio of quality companies across market capitalisations.",
    prompt: "Tell me about HDFC Focused Fund portfolio approach, risk profile, and key scheme details.",
    icon: Crosshair,
    accent: "from-amber-500/20 to-orange-500/10 text-amber-300 ring-amber-400/20",
  },
  {
    id: "hdfc-small-cap-fund",
    name: "HDFC Small Cap Fund",
    shortName: "HDFC Small Cap",
    category: "Small-cap · Equity",
    description: "Targets small-cap companies for long-term capital growth, with higher potential volatility.",
    prompt: "Tell me about HDFC Small Cap Fund investment strategy, risk profile, and key scheme details.",
    icon: TrendingUp,
    accent: "from-rose-500/20 to-pink-500/10 text-rose-300 ring-rose-400/20",
  },
];

export function getScheme(id: string) {
  return SCHEMES.find((scheme) => scheme.id === id);
}
