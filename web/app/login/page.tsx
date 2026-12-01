"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { supabaseBrowser } from "@/lib/supabase/client";
import { AccountCard } from "./card";

type Mode = "signin" | "create";
type Notice = "confirm" | "password" | null;

const field = "h-9 w-full rounded-sm border border-line bg-panel px-2 text-sm";

function readable(error: { message: string; code?: string }) {
  const message = error.message || "";
  if (/fetch failed|failed to fetch|network/i.test(message)) {
    return "The account service could not be reached. The Supabase address for this desk does not resolve, so no email can be sent until that project is restored.";
  }
  if (error.code === "email_not_confirmed" || /email not confirmed/i.test(message)) {
    return "Open the confirmation link in that email, then sign in with your password.";
  }
  if (error.code === "invalid_credentials" || /invalid login credentials/i.test(message)) {
    return "That email and password did not match. If this account was created from an email link, choose Set a password.";
  }
  if (/already registered|already been registered|user already exists/i.test(message)) {
    return "That email already has an account. Sign in with its password. No email was sent.";
  }
  if (/password/i.test(message) && /at least|characters|short|weak|should be/i.test(message)) {
    return "Use a password of at least 8 characters.";
  }
  if (/pkce|code verifier/i.test(message)) {
    return "That link could not be finished in this browser. Request a new one and open it here.";
  }
  if (/invalid or has expired|otp_expired/i.test(message)) return "That link has expired. Request a new one.";
  return message;
}

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [mode, setMode] = useState<Mode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [notice, setNotice] = useState<Notice>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    const linkError = searchParams.get("error_description") || searchParams.get("error");
    if (linkError) setErr(readable({ message: linkError }));
  }, [searchParams]);

  function switchMode(next: Mode) {
    setMode(next);
    setErr(null);
    setNotice(null);
    setConfirm("");
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setNotice(null);
    if (password.length < 8) {
      setErr("Use a password of at least 8 characters.");
      return;
    }
    if (mode === "create" && password !== confirm) {
      setErr("Those passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const supabase = supabaseBrowser();
      if (mode === "signin") {
        const { error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) setErr(readable(error));
        else {
          router.push("/");
          router.refresh();
        }
        return;
      }
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: { emailRedirectTo: `${window.location.origin}/auth/callback` },
      });
      if (error) {
        if (/already registered|already been registered|user already exists/i.test(error.message)) {
          await signInExisting(supabase, email, password);
        } else setErr(readable(error));
        return;
      }
      if (data.session) {
        router.push("/");
        router.refresh();
        return;
      }
      // Supabase hides an existing account behind an empty identity list and sends no mail.
      if ((data.user?.identities?.length ?? 0) === 0) {
        await signInExisting(supabase, email, password);
        return;
      }
      setNotice("confirm");
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : "Could not reach the account service.";
      setErr(readable({ message }));
    } finally {
      setBusy(false);
    }
  }

  async function signInExisting(supabase: ReturnType<typeof supabaseBrowser>, accountEmail: string, accountPassword: string) {
    const { error } = await supabase.auth.signInWithPassword({ email: accountEmail, password: accountPassword });
    if (!error) {
      router.push("/");
      router.refresh();
      return;
    }
    setMode("signin");
    setErr("That email already has an account. Sign in with its password. No email was sent.");
  }

  async function sendPasswordLink() {
    setErr(null);
    setNotice(null);
    if (!email.trim()) {
      setErr("Enter the work email, then set a password.");
      return;
    }
    setBusy(true);
    try {
      const { error } = await supabaseBrowser().auth.resetPasswordForEmail(email, {
        redirectTo: `${window.location.origin}/auth/callback?next=/login/password`,
      });
      if (error) setErr(readable(error));
      else setNotice("password");
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : "Could not reach the account service.";
      setErr(readable({ message }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AccountCard>
      {notice === "confirm" ? (
        <p className="text-sm">Check {email} for a confirmation link. Open it, then sign in here with your password.</p>
      ) : notice === "password" ? (
        <p className="text-sm">Check {email} for a link to set your password. Then sign in with that password.</p>
      ) : (
        <form onSubmit={submit} className="space-y-3">
          <div className="grid grid-cols-2 border-b border-line" role="tablist">
            <button type="button" role="tab" aria-selected={mode === "signin"} onClick={() => switchMode("signin")}
                    className={`h-9 text-sm ${mode === "signin" ? "border-b-2 border-accent font-medium text-fg" : "text-muted"}`}>
              Sign in
            </button>
            <button type="button" role="tab" aria-selected={mode === "create"} onClick={() => switchMode("create")}
                    className={`h-9 text-sm ${mode === "create" ? "border-b-2 border-accent font-medium text-fg" : "text-muted"}`}>
              Create account
            </button>
          </div>
          <label className="block text-xs text-muted" htmlFor="email">Work email</label>
          <input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className={field} />
          <label className="block text-xs text-muted" htmlFor="password">Password</label>
          <input id="password" type="password" required autoComplete={mode === "signin" ? "current-password" : "new-password"} value={password} onChange={(e) => setPassword(e.target.value)} className={field} />
          {mode === "create" && (
            <>
              <label className="block text-xs text-muted" htmlFor="confirm">Confirm password</label>
              <input id="confirm" type="password" required autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} className={field} />
            </>
          )}
          <button disabled={busy} className="h-9 w-full rounded-sm bg-accent text-sm font-medium text-on-accent hover:bg-accent-hover disabled:opacity-60">
            {busy ? "Working" : mode === "signin" ? "Sign in" : "Create account"}
          </button>
          {mode === "signin" && (
            <button type="button" disabled={busy} onClick={sendPasswordLink} className="h-9 w-full text-sm text-muted hover:text-fg disabled:opacity-60">
              Set a password
            </button>
          )}
          {err && <p className="text-sm text-negative">{err}</p>}
          <p className="text-xs text-muted">
            {mode === "signin"
              ? "Use the password on this account. Set a password only if you have forgotten it."
              : "Saves this password on a new account. If the email already has an account, this signs in with the password and does not send an email."}
          </p>
        </form>
      )}
    </AccountCard>
  );
}

export default function Login() {
  return (
    <Suspense fallback={<AccountCard><p className="text-sm text-muted">Loading</p></AccountCard>}>
      <LoginForm />
    </Suspense>
  );
}
