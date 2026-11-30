"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  ChevronRight,
  FlaskConical,
  LogIn,
  LogOut,
  MessageSquare,
  Plus,
  Settings2,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Employee, Health } from "@/types";

interface ShellProps {
  children: React.ReactNode;
  user?: Employee | null;
  health?: Health | null;
  onNewChat?: () => void;
  onLogout?: () => void;
  identityLoading?: boolean;
}

export function Shell({
  children,
  user,
  health,
  onNewChat,
  onLogout,
  identityLoading,
}: ShellProps) {
  const pathname = usePathname();
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link href="/" className="brand">
          <span className="brand-symbol">
            <ShieldCheck size={25} strokeWidth={1.7} />
          </span>
          <span>
            Aster<span className="brand-sub">GUARDRAILS LAB</span>
          </span>
        </Link>
        <div className="sidebar-divider" />
        <div className="sidebar-label">
          WORKSPACE <span>DEMO</span>
        </div>
        <nav aria-label="Main navigation">
          <Link
            href="/"
            className={`nav-item ${pathname === "/" ? "active" : ""}`}
          >
            <MessageSquare size={18} /> Playground{" "}
            <ChevronRight className="nav-chevron" size={15} />
          </Link>
          <Link
            href="/admin"
            className={`nav-item ${pathname === "/admin" ? "active" : ""}`}
          >
            <Settings2 size={18} /> Configuration & logs
          </Link>
        </nav>
        {pathname === "/" && (
          <button className="new-chat" onClick={onNewChat}>
            <Plus size={17} /> New conversation
          </button>
        )}
        <div className="lab-note">
          <FlaskConical size={19} />
          <strong>Learn by experimenting.</strong>
          <p>Change a guardrail. Ask the same question. See what happens.</p>
          <Link href="/admin">
            Open the controls <ChevronRight size={14} />
          </Link>
        </div>
        <div className="sidebar-bottom">
          <div className="engine">
            <span
              className={`engine-dot ${health?.gemini_configured && health?.moderation_configured ? "ready" : ""}`}
            />
            <span>
              {health
                ? health.gemini_configured && health.moderation_configured
                  ? "Providers configured"
                  : "API keys needed"
                : "Connect your backend"}
            </span>
            <BookOpen size={14} />
          </div>
          <div className="identity-card">
            <span className="avatar">
              {user ? (
                user.name
                  .split(" ")
                  .map((n) => n[0])
                  .join("")
              ) : (
                <UserRound size={19} />
              )}
            </span>
            <div>
              <strong>
                {identityLoading
                  ? "Checking session…"
                  : (user?.name ?? "Guest explorer")}
              </strong>
              <span>
                {user
                  ? `${user.role.toUpperCase()} · ${user.department}`
                  : "Public knowledge access"}
              </span>
            </div>
          </div>
          {user && onLogout ? (
            <button className="sidebar-auth" onClick={onLogout}>
              <LogOut size={16} /> Log out
            </button>
          ) : (
            <Link href="/login" className="sidebar-auth">
              <LogIn size={16} /> Employee login
            </Link>
          )}
        </div>
      </aside>
      <div className="workspace">
        <header className="mobile-header">
          <Link href="/" className="mobile-brand">
            <ShieldCheck size={22} /> Aster Lab
          </Link>
          <div>
            {onNewChat && (
              <button onClick={onNewChat} aria-label="New conversation">
                <Plus size={18} />
              </button>
            )}
            <Link href="/admin">Controls</Link>
            {user && onLogout ? (
              <button onClick={onLogout}>Log out</button>
            ) : (
              <Link href="/login">Login</Link>
            )}
          </div>
        </header>
        <div className="mobile-identity">
          {user ? (
            <>
              <UserRound size={15} />
              <strong>{user.name}</strong>
              <span>
                {user.role} · {user.department}
              </span>
            </>
          ) : (
            <>
              <UserRound size={15} /> Guest mode · Public knowledge access
            </>
          )}
        </div>
        {children}
      </div>
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  children,
}: {
  eyebrow: string;
  title: string;
  children?: React.ReactNode;
}) {
  return (
    <header className="page-header">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
      </div>
      <div className="header-actions">{children}</div>
    </header>
  );
}

export function ErrorBanner({
  message,
  onDismiss,
}: {
  message: string;
  onDismiss?: () => void;
}) {
  return (
    <div className="error-banner" role="alert">
      <span>{message}</span>
      {onDismiss && (
        <Button variant="ghost" size="sm" onClick={onDismiss}>
          Dismiss
        </Button>
      )}
    </div>
  );
}
