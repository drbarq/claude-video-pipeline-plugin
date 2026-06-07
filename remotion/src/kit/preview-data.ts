// Fixed sample content for the KitPreview composition (and any kit fixture).
// Pure data — no font/theme imports. Mirrors the lab Root.tsx overlay samples.
export const previewData = {
  title: {
    eyebrow: "Chapter 01",
    title: "Stop Budgeting.",
  },
  keyTerm: {
    term: "Daily Burn Rate",
    definition:
      "The exact cost required for your existence over a 24 hour window.",
  },
  text: {
    text: "Treat your life like a data problem.",
    attribution: "The thesis",
  },
  lowerThird: {
    title: "Joe Tustin",
    handle: "@joetustin",
  },
  step: {
    step: 1,
    label: "Measure the burn",
  },
  media: {
    landscape: "kit-burn-rate.png",
    vertical: "kit-mobile-ui.png",
  },
} as const;
