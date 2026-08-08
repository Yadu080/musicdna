import NextAuth, { type NextAuthConfig } from "next-auth";
import Credentials from "next-auth/providers/credentials";
import GitHub from "next-auth/providers/github";
import Google from "next-auth/providers/google";
import Spotify from "next-auth/providers/spotify";

const BACKEND = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
const INTERNAL_KEY = process.env.INTERNAL_API_KEY ?? "dev-internal-key-change-me";

interface BackendAuth {
  user: {
    id: string;
    email: string;
    username: string;
    display_name: string | null;
    avatar_seed: string;
  };
  tokens: { access_token: string; refresh_token: string };
}

async function backendJson<T>(path: string, body: unknown, headers: Record<string, string> = {}): Promise<T> {
  const res = await fetch(`${BACKEND}/api/v1${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const payload = (await res.json().catch(() => null)) as {
      error?: { detail?: string };
    } | null;
    throw new Error(payload?.error?.detail ?? `Backend error ${res.status}`);
  }
  return res.json() as Promise<T>;
}

/** Access tokens live 15 min on the backend; refresh at 14. */
const ACCESS_TTL_MS = 14 * 60 * 1000;

const providers: NextAuthConfig["providers"] = [
  Credentials({
    credentials: {
      email: {},
      password: {},
      username: {},
      mode: {},
    },
    async authorize(credentials) {
      const { email, password, username, mode } = credentials as Record<string, string>;
      if (!email || !password) return null;
      try {
        const auth =
          mode === "register"
            ? await backendJson<BackendAuth>("/auth/register", { email, username, password })
            : await backendJson<BackendAuth>("/auth/login", { email, password });
        return {
          id: auth.user.id,
          email: auth.user.email,
          name: auth.user.display_name ?? auth.user.username,
          username: auth.user.username,
          avatarSeed: auth.user.avatar_seed,
          backendAccessToken: auth.tokens.access_token,
          backendRefreshToken: auth.tokens.refresh_token,
        };
      } catch (err) {
        // NextAuth surfaces this as CredentialsSignin with the cause message
        throw new Error(err instanceof Error ? err.message : "Sign-in failed");
      }
    },
  }),
];

if (process.env.AUTH_GOOGLE_ID) providers.push(Google);
if (process.env.AUTH_GITHUB_ID) providers.push(GitHub);
if (process.env.AUTH_SPOTIFY_ID) providers.push(Spotify);

export const oauthProviderIds: string[] = [
  process.env.AUTH_GOOGLE_ID && "google",
  process.env.AUTH_GITHUB_ID && "github",
  process.env.AUTH_SPOTIFY_ID && "spotify",
].filter((p): p is string => Boolean(p));

export const { handlers, auth, signIn, signOut } = NextAuth({
  providers,
  session: { strategy: "jwt", maxAge: 30 * 24 * 60 * 60 },
  pages: { signIn: "/login" },
  callbacks: {
    async jwt({ token, user, account, profile }) {
      // Initial sign-in with credentials: user carries backend tokens.
      if (user && "backendAccessToken" in user) {
        const u = user as typeof user & {
          username: string;
          avatarSeed: string;
          backendAccessToken: string;
          backendRefreshToken: string;
        };
        token.username = u.username;
        token.avatarSeed = u.avatarSeed;
        token.backendAccessToken = u.backendAccessToken;
        token.backendRefreshToken = u.backendRefreshToken;
        token.backendExpiresAt = Date.now() + ACCESS_TTL_MS;
        return token;
      }
      // Initial sign-in via OAuth: exchange the verified provider identity
      // for backend tokens (server-to-server, shared secret).
      if (account && account.provider !== "credentials") {
        const email =
          (profile?.email as string | undefined) ?? token.email ?? undefined;
        if (email) {
          try {
            const backendAuth = await backendJson<BackendAuth>(
              "/auth/oauth",
              {
                provider: account.provider,
                provider_uid: account.providerAccountId,
                email,
                name: (profile?.name as string | undefined) ?? token.name,
              },
              { "X-Internal-Key": INTERNAL_KEY },
            );
            token.username = backendAuth.user.username;
            token.avatarSeed = backendAuth.user.avatar_seed;
            token.backendAccessToken = backendAuth.tokens.access_token;
            token.backendRefreshToken = backendAuth.tokens.refresh_token;
            token.backendExpiresAt = Date.now() + ACCESS_TTL_MS;
          } catch {
            token.backendError = "oauth-exchange-failed";
          }
        }
        return token;
      }
      // Subsequent requests: renew the backend access token when stale.
      const expiresAt = token.backendExpiresAt as number | undefined;
      if (
        !token.backendError &&
        expiresAt &&
        Date.now() > expiresAt &&
        typeof token.backendRefreshToken === "string"
      ) {
        try {
          const renewed = await backendJson<{
            access_token: string;
            refresh_token: string;
          }>("/auth/refresh", { refresh_token: token.backendRefreshToken });
          token.backendAccessToken = renewed.access_token;
          token.backendRefreshToken = renewed.refresh_token;
          token.backendExpiresAt = Date.now() + ACCESS_TTL_MS;
        } catch {
          // The backend has disowned this session and no retry can revive
          // it. Drop the credentials so we stop hammering /auth/refresh on
          // every single request, and so anything reading the session can
          // see plainly that it is no longer usable.
          token.backendError = "refresh-failed";
          delete token.backendAccessToken;
          delete token.backendRefreshToken;
          delete token.backendExpiresAt;
        }
      }
      return token;
    },
    async session({ session, token }) {
      session.user.username = (token.username as string) ?? "";
      session.user.avatarSeed = (token.avatarSeed as string) ?? "";
      session.backendAccessToken = (token.backendAccessToken as string) ?? "";
      session.backendError = token.backendError as string | undefined;
      return session;
    },
  },
});

declare module "next-auth" {
  interface Session {
    backendAccessToken: string;
    backendError?: string;
    user: {
      username: string;
      avatarSeed: string;
      email?: string | null;
      name?: string | null;
      image?: string | null;
    };
  }
}
