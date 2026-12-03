import type { Metadata } from "next";
import "./globals.css";
import SafetyBar from "@/components/layout/SafetyBar";
import NavBar from "@/components/layout/NavBar";

export const metadata: Metadata = {
  title: "MindBridge — Mental Health Support",
  description:
    "An empathetic, proactive mental health support companion powered by IBM watsonx. " +
    "Educational and emotional support — not a substitute for professional care.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}): React.JSX.Element {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col bg-[#f8f9fb]">
        {/* Persistent safety bar — always visible, every page */}
        <SafetyBar />
        {/* Navigation */}
        <NavBar />
        {/* Page content */}
        <main className="flex-1 max-w-3xl w-full mx-auto px-4 py-6">
          {children}
        </main>
        {/* Footer */}
        <footer className="text-center text-xs text-muted py-4 border-t border-border mt-auto">
          MindBridge provides emotional support and psychoeducation only. It is not a clinical
          service, diagnosis tool, or emergency resource. If you are in crisis, please use the{" "}
          <strong>Get Immediate Help</strong> button above.
        </footer>
      </body>
    </html>
  );
}
