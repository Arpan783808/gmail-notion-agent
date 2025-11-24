import { Inter } from "next/font/google";
import "./globals.css";
import AuthProvider from "./components/authprovider";

const inter = Inter({ subsets: ["latin"] });

export const metadata = {
  title: "Connect Your Gmail Account",
  description: "AI Email Agent Authentication",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
