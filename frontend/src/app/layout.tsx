import type { Metadata } from "next";
import { headers } from "next/headers";
import Providers from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "FinEdge by AINexusOps | Personal card and loan tracking",
  description: "Review card spending, check upcoming loan installments and explore FinEdge account protections and regional privacy resources.",
};

// Applies the saved theme before first paint to avoid a flash.
const themeScript = `try{var t=localStorage.getItem("theme")||"system";
document.documentElement.classList.toggle("dark",t==="dark"||(t==="system"&&matchMedia("(prefers-color-scheme: dark)").matches))}catch(e){}`;

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const nonce = (await headers()).get("x-nonce") ?? undefined;
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <script nonce={nonce} dangerouslySetInnerHTML={{ __html: themeScript }} />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
