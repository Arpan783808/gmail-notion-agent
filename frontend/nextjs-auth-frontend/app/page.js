"use client";

import { useSession, signIn, signOut } from "next-auth/react";
import Head from "next/head";

export default function Home() {
  const { data: session, status } = useSession();

  const handleSignIn = () => {
    signIn("google", {
      prompt: "consent",
      accessType: "offline",
      responseType: "code",
    });
  };

  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-gray-50">
      <main className="flex flex-col items-center justify-center w-full flex-1 px-20 text-center">
        <div className="bg-white rounded-2xl shadow-2xl flex w-full max-w-4xl">
          <div className="w-full p-12">
            <h1 className="text-4xl font-bold text-gray-800 mb-4">
              AI Email Agent
            </h1>
            <p className="text-lg text-gray-600 mb-8">
              Securely connect your Gmail account to turn your inbox into an
              automated, actionable database.
            </p>

            {status === "loading" && (
              <p className="text-gray-500">Loading...</p>
            )}

            {status === "unauthenticated" && (
              <button
                onClick={handleSignIn}
                className="bg-blue-600 hover:bg-blue-700 text-white font-bold py-3 px-8 rounded-full transition duration-300 ease-in-out transform hover:scale-105"
              >
                Connect Your Gmail Account
              </button>
            )}

            {status === "authenticated" && (
              <div className="mt-8">
                <h2 className="text-2xl font-semibold text-gray-700">
                  Welcome, {session.user.name}!
                </h2>
                <p className="text-gray-600 mt-2">
                  Your account is successfully connected. Our agent will now
                  begin processing your emails in the background.
                </p>
                <img
                  src={session.user.image}
                  alt="User profile picture"
                  className="w-24 h-24 rounded-full mx-auto mt-6 border-4 border-blue-500"
                />
                <button
                  onClick={() => signOut()}
                  className="mt-8 bg-red-500 hover:bg-red-600 text-white font-bold py-2 px-6 rounded-full transition duration-300"
                >
                  Disconnect Account
                </button>
              </div>
            )}
            <footer className="mt-12 text-gray-500 text-sm">
              We will never store your password. You can revoke access at any
              time from your Google account settings.
            </footer>
          </div>
        </div>
      </main>
    </div>
  );
}
