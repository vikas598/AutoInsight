// AuthPage — log in or create an account (#/login, #/signup). Shown in
// place of any app page while nobody is logged in; after success the app
// continues to the page that was asked for.

import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowLeft, CircleAlert, Gauge, ShieldCheck } from "lucide-react";
import { Button } from "../components/ui/Button";
import { errorMessage } from "../api";
import type { Auth } from "../hooks/useAuth";

const MIN_PASSWORD = 8;

interface Props {
  mode: "login" | "signup";
  auth: Auth;
  /** Shown above the form, e.g. "Your session has ended". */
  notice?: string;
  onSwitch: (mode: "login" | "signup") => void;
  onHome: () => void;
}

const inputCls =
  "focus-ring mt-1 h-10 w-full rounded-control border border-line-strong bg-surface px-3 text-sm text-ink placeholder:text-ink-muted";

export function AuthPage({ mode, auth, notice, onSwitch, onHome }: Props) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const firstField = useRef<HTMLInputElement>(null);
  const signup = mode === "signup";

  useEffect(() => { setError(null); firstField.current?.focus(); }, [mode]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (signup && password.length < MIN_PASSWORD) {
      setError(`Use a password of at least ${MIN_PASSWORD} characters.`);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      if (signup) await auth.signUp(name.trim(), email.trim(), password);
      else await auth.logIn(email.trim(), password);
    } catch (err) {
      setError(errorMessage(err));
      setPassword("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-dvh flex-col bg-canvas">
      <header className="flex h-16 items-center justify-between border-b border-line bg-surface px-4 sm:px-6">
        <a
          href="#/"
          onClick={(e) => { e.preventDefault(); onHome(); }}
          className="focus-ring -m-1 flex items-center gap-2.5 rounded-control p-1"
          aria-label="AutoInsight home"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-control bg-primary">
            <Gauge className="h-[18px] w-[18px] text-white" aria-hidden />
          </span>
          <span className="font-semibold tracking-tight text-ink">AutoInsight</span>
        </a>
        <Button size="sm" variant="ghost" icon={ArrowLeft} onClick={onHome}>Home</Button>
      </header>

      <main className="flex flex-1 items-start justify-center px-4 py-10 sm:items-center">
        <div className="w-full max-w-sm animate-fade-up">
          <h1 className="text-2xl font-semibold tracking-tight text-ink">
            {signup ? "Create your account" : "Log in to AutoInsight"}
          </h1>
          <p className="mt-1.5 text-sm text-ink-secondary">
            {signup
              ? "Your conversations and the databases you add stay private to your account."
              : "Welcome back. Log in to continue to your databases."}
          </p>

          {notice && !error && (
            <p role="status" className="mt-4 rounded-control border border-warning/30 bg-warning-soft px-3 py-2 text-sm text-ink">
              {notice}
            </p>
          )}

          <form onSubmit={submit} className="card mt-5 space-y-4 px-5 py-5" noValidate>
            {signup && (
              <label className="block text-xs font-medium text-ink-secondary">
                Name
                <input ref={firstField} className={inputCls} value={name} onChange={(e) => setName(e.target.value)}
                       autoComplete="name" required maxLength={80} />
              </label>
            )}
            <label className="block text-xs font-medium text-ink-secondary">
              Email
              <input ref={signup ? undefined : firstField} className={inputCls} type="email" value={email}
                     onChange={(e) => setEmail(e.target.value)} autoComplete="email" required maxLength={320} />
            </label>
            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                Password
                <input className={inputCls} type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                       autoComplete={signup ? "new-password" : "current-password"} required maxLength={256}
                       aria-describedby={signup ? "password-hint" : undefined} />
              </label>
              {signup && (
                <p id="password-hint" className="mt-1 text-2xs text-ink-muted">
                  At least {MIN_PASSWORD} characters, and not your name or email.
                </p>
              )}
            </div>

            {error && (
              <p role="alert" className="flex items-start gap-2 rounded-control border border-danger/25 bg-danger-soft px-3 py-2 text-sm text-danger">
                <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /> {error}
              </p>
            )}

            <Button type="submit" variant="primary" className="w-full" disabled={busy || !email || !password || (signup && !name.trim())}
                    aria-busy={busy}>
              {busy ? (signup ? "Creating account…" : "Logging in…") : signup ? "Create account" : "Log in"}
            </Button>
          </form>

          <p className="mt-4 text-center text-sm text-ink-secondary">
            {signup ? "Already have an account?" : "New to AutoInsight?"}{" "}
            <a
              href={signup ? "#/login" : "#/signup"}
              onClick={(e) => { e.preventDefault(); onSwitch(signup ? "login" : "signup"); }}
              className="focus-ring rounded font-medium text-primary underline-offset-2 hover:underline"
            >
              {signup ? "Log in" : "Create an account"}
            </a>
          </p>

          {signup && (
            <p className="mt-6 flex items-start gap-2 text-2xs text-ink-muted">
              <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
              The first account on a new installation becomes its admin, who approves data changes.
              Everyone after that joins as an analyst.
            </p>
          )}
        </div>
      </main>
    </div>
  );
}
