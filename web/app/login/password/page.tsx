"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { supabaseBrowser } from "@/lib/supabase/client";
import { AccountCard } from "../card";

const field = "h-9 w-full rounded-sm border border-line bg-panel px-2 text-sm";

export default function SetPassword() {
  const router = useRouter();
  const [ready, setReady] = useState<"loading" | "ready" | "missing">("loading");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    supabaseBrowser().auth.getUser().then(({ data }) => {
      setReady(data.user ? "ready" : "missing");
    }).catch(() => setReady("missing"));
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    if (password.length < 8) {
      setErr("Use a password of at least 8 characters.");
      return;
    }
    if (password !== confirm) {
      setErr("Those passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const { error } = await supabaseBrowser().auth.updateUser({ password });
      if (error) setErr(error.message);
      else {
        router.push("/");
        router.refresh();
      }
    } catch (caught) {
      setErr(caught instanceof Error ? caught.message : "Could not save that password.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AccountCard>
      {ready === "loading" ? (
        <p className="text-sm text-muted">Loading</p>
      ) : ready === "missing" ? (
        <div className="space-y-3">
          <p className="text-sm">This link has expired, or it was opened in a different browser. On the sign-in page, choose Set a password again.</p>
          <Link href="/login" className="inline-block text-sm text-accent">Back to sign in</Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-3">
          <p className="text-sm">Choose a password for this account. After this, sign in with the email and that password.</p>
          <label className="block text-xs text-muted" htmlFor="password">New password</label>
          <input id="password" type="password" required autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} className={field} />
          <label className="block text-xs text-muted" htmlFor="confirm">Confirm password</label>
          <input id="confirm" type="password" required autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} className={field} />
          <button disabled={busy} className="h-9 w-full rounded-sm bg-accent text-sm font-medium text-on-accent hover:bg-accent-hover disabled:opacity-60">
            {busy ? "Saving" : "Save password"}
          </button>
          {err && <p className="text-sm text-negative">{err}</p>}
        </form>
      )}
    </AccountCard>
  );
}
