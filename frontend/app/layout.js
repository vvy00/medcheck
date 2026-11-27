import { Atkinson_Hyperlegible } from "next/font/google";
import "./globals.css";

// Atkinson Hyperlegible was designed for legibility, which suits a safety tool
// where a misread dose or drug name matters.
const font = Atkinson_Hyperlegible({ weight: ["400", "700"], subsets: ["latin"] });

export const metadata = {
  title: "MedCheck: medication overlap checker",
  description: "Check a list of medications for duplicate ingredients, class overlap and dose risks.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className={font.className}>{children}</body>
    </html>
  );
}
