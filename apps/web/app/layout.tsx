import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "MathDF++",
  description: "Deterministic symbolic and physics step-by-step calculator.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="pl">
      <body>{children}</body>
    </html>
  );
}
