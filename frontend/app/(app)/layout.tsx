import Link from "next/link";
import { redirect } from "next/navigation";

import Avatar from "@/components/Avatar";
import { Wordmark } from "@/components/landing/Nav";
import AppNavLinks from "@/components/dashboard/AppNavLinks";
import { auth, signOut } from "@/lib/auth";

export default async function AppLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const session = await auth();
  if (!session) redirect("/login");

  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-nav border-b border-line bg-void/85 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-6 px-4 md:px-6">
          <div className="flex items-center gap-8">
            <Link href="/dashboard" className="rounded">
              <Wordmark />
            </Link>
            <AppNavLinks />
          </div>
          <div className="flex items-center gap-3">
            <Link
              href="/settings"
              className="flex items-center gap-2 rounded-full p-0.5 transition-opacity hover:opacity-80"
              aria-label="Account settings"
            >
              <span className="hidden text-sm text-muted sm:block">
                @{session.user.username}
              </span>
              <Avatar seed={session.user.avatarSeed || session.user.username} />
            </Link>
            <form
              action={async () => {
                "use server";
                await signOut({ redirectTo: "/" });
              }}
            >
              <button
                type="submit"
                className="whitespace-nowrap rounded-control px-2 py-1 text-sm text-muted transition-colors hover:bg-surface hover:text-ink"
              >
                Sign out
              </button>
            </form>
          </div>
        </div>
      </header>
      {children}
    </div>
  );
}
