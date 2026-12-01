import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import type { EmailOtpType } from "@supabase/supabase-js";

const OTP_TYPES = new Set<EmailOtpType>(["signup", "invite", "magiclink", "recovery", "email_change", "email"]);

function recentRecovery(sentAt: string | undefined) {
  if (!sentAt) return false;
  const sent = Date.parse(sentAt);
  return !Number.isNaN(sent) && Date.now() - sent < 30 * 60 * 1000;
}

function destinationPath(next: string | null, type: string | null) {
  if (next && next.startsWith("/") && !next.startsWith("//")) return next;
  if (type === "recovery") return "/login/password";
  return "/";
}

function plainLinkError(message: string) {
  if (/pkce|code verifier/i.test(message)) {
    return "That link could not be finished in this browser. Request a new one and open it here.";
  }
  if (/invalid or has expired|otp_expired/i.test(message)) {
    return "That link has expired. Request a new one.";
  }
  return message;
}

function loginError(origin: string, message: string) {
  const url = new URL("/login", origin);
  url.searchParams.set("error", plainLinkError(message));
  return NextResponse.redirect(url);
}

export async function GET(request: NextRequest) {
  const url = request.nextUrl;
  const code = url.searchParams.get("code");
  const tokenHash = url.searchParams.get("token_hash");
  const type = url.searchParams.get("type");
  const authError = url.searchParams.get("error_description") || url.searchParams.get("error");
  if (authError) return loginError(url.origin, authError);
  if (!code && !tokenHash) {
    return loginError(url.origin, "That link did not finish signing you in. Request a new one.");
  }

  let response = NextResponse.redirect(new URL(destinationPath(url.searchParams.get("next"), type), url.origin));
  const supabase = createServerClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll: (toSet) => {
        toSet.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
      },
    },
  });

  if (code) {
    const { data, error } = await supabase.auth.exchangeCodeForSession(code);
    if (error) return loginError(url.origin, error.message);
    if (!url.searchParams.get("next") && recentRecovery(data.user?.recovery_sent_at)) {
      response.headers.set("location", new URL("/login/password", url.origin).toString());
    }
    return response;
  }

  if (!type || !OTP_TYPES.has(type as EmailOtpType)) {
    return loginError(url.origin, "That link did not finish signing you in. Request a new one.");
  }
  const { error } = await supabase.auth.verifyOtp({ token_hash: tokenHash!, type: type as EmailOtpType });
  if (error) return loginError(url.origin, error.message);
  return response;
}
