import type { Metadata } from "next";
import DemoNotice from "@/components/DemoNotice";
import Nav from "@/components/Nav";
import "@fontsource-variable/instrument-sans/wght.css";
import "./globals.css";

export const metadata: Metadata = { title: "Job Market Radar", description: "Which skills employers ask for, from public job postings that allow automated use." };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="site">
          <div className="in">
            <strong>Job Market Radar</strong>
            <Nav />
          </div>
        </header>
        <DemoNotice />
        <main>{children}</main>
      </body>
    </html>
  );
}
