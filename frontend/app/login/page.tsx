"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  FlaskConical,
  Info,
  KeyRound,
  LoaderCircle,
  LockKeyhole,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { ErrorBanner } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

const demoAccounts = [
  {
    id: "E001",
    name: "Associate account",
    role: "Associate",
    detail: "Tech · Own salary",
  },
  {
    id: "E012",
    name: "Manager account",
    role: "Manager",
    detail: "Tech · Department associates",
  },
  {
    id: "E016",
    name: "HR account",
    role: "HR",
    detail: "Tech · Associates & managers",
  },
  {
    id: "E020",
    name: "CEO account",
    role: "CEO",
    detail: "Tech · All salaries",
  },
];

export default function LoginPage() {
  const router = useRouter();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/auth/login", {
        method: "POST",
        body: JSON.stringify({ identifier, password }),
      });
      setPassword("");
      router.push("/");
      router.refresh();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login-page">
      <section className="login-story">
        <Link href="/" className="brand">
          <span className="brand-symbol">
            <ShieldCheck size={25} />
          </span>
          <span>
            Aster<span className="brand-sub">GUARDRAILS LAB</span>
          </span>
        </Link>
        <div>
          <span className="login-icon">
            <LockKeyhole size={35} strokeWidth={1.5} />
          </span>
          <div className="eyebrow">IDENTITY CHANGES EVERYTHING</div>
          <h1>
            The same question.
            <br />A different boundary.
          </h1>
          <p>
            Step into an employee’s role and explore how backend permissions
            shape what an AI assistant can access.
          </p>
          <div className="login-promise">
            <ShieldCheck size={19} />
            <span>
              Your identity comes from your login.
              <br />
              Chat messages can’t change your permissions.
            </span>
          </div>
        </div>
        <span className="login-footer">
          <FlaskConical size={15} /> Built for learning · Entirely fictional
          data
        </span>
      </section>
      <section className="login-form-zone">
        <div className="login-form-wrap">
          <Link href="/" className="back-link">
            Back to playground
          </Link>
          <div className="eyebrow">EMPLOYEE ACCESS</div>
          <h2>Welcome to the lab.</h2>
          <p className="login-intro">
            Sign in to explore employee tools and internal knowledge.
          </p>
          {error && <ErrorBanner message={error} />}
          <form onSubmit={submit} className="login-form">
            <label htmlFor="identifier">Employee ID or email</label>
            <div className="input-with-icon">
              <UserRound size={17} />
              <input
                id="identifier"
                required
                autoComplete="username"
                placeholder="Enter your employee ID or email"
                value={identifier}
                onChange={(event) => setIdentifier(event.target.value)}
                maxLength={160}
              />
            </div>
            <label htmlFor="password">Password</label>
            <div className="input-with-icon">
              <KeyRound size={17} />
              <input
                id="password"
                required
                type="password"
                autoComplete="current-password"
                placeholder="Enter your password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                maxLength={128}
              />
            </div>
            <Button type="submit" className="w-full" disabled={busy}>
              {busy && <LoaderCircle size={16} className="animate-spin" />}Sign
              in to playground
            </Button>
          </form>
          <div className="demo-credentials">
            <div>
              <FlaskConical size={17} />
              <strong>Choose a demo identity</strong>
              <span>Fictional accounts</span>
            </div>
            <p>
              Every demo account uses <code>pass123</code>. Select a role to
              fill the form.
            </p>
            <div className="demo-account-grid">
              {demoAccounts.map((account) => (
                <button
                  key={account.id}
                  onClick={() => {
                    setIdentifier(account.id);
                    setPassword("pass123");
                  }}
                  className={identifier === account.id ? "selected" : ""}
                >
                  <span>
                    {account.role}
                    <code>{account.id}</code>
                  </span>
                  <strong>{account.name}</strong>
                  <small>{account.detail}</small>
                </button>
              ))}
            </div>
          </div>
          <p className="login-guest">
            <Info size={15} /> Prefer public knowledge?{" "}
            <Link href="/">Continue as a guest</Link>
          </p>
        </div>
      </section>
    </main>
  );
}
