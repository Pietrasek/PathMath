import type { ReactNode } from "react";

export const metadata = {
  title: "MathDF++ (Sprint 00)",
  description: "Bootstrap placeholder for deterministic symbolic and physics calculator.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="pl">
      <body>{children}</body>
    </html>
  );
}
