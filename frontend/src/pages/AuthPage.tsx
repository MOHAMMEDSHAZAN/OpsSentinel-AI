import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../lib/api";

interface AuthPageProps {
  mode: "login" | "register";
}

export function AuthPage({ mode }: AuthPageProps) {
  const { login, register, isPublicDemo, startDemoSession } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(email, fullName, password);
      }
      navigate("/organizations");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Authentication failed."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoSession = async () => {
    setError(null);
    setSubmitting(true);
    try {
      await startDemoSession();
      navigate("/getting-started");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not start demo session."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="ops-auth min-h-screen flex items-center justify-center p-4">
      <div className="ops-auth-card ops-card w-full max-w-md p-6 sm:p-8">
        <div className="flex items-center gap-2.5 font-semibold text-lg mb-8">
          <ShieldCheck className="w-6 h-6 text-[var(--ops-accent)]" />
          <span>OpsSentinel AI</span>
        </div>

        <h1 className="text-2xl font-bold mb-1">
          {mode === "login" ? "Sign in to your account" : "Create your account"}
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
          {mode === "login"
            ? "Access your organization's reliability control plane."
            : "Start monitoring services with multi-tenant RBAC."}
        </p>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-500 text-sm" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "register" && (
            <div>
              <label
                htmlFor="full-name"
                className="block text-sm font-medium mb-1"
              >
                Full Name
              </label>
              <input
                id="full-name"
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Mohammed Shazan"
                className="ops-input w-full"
              />
            </div>
          )}

          <div>
            <label htmlFor="email" className="block text-sm font-medium mb-1">
              Work Email
            </label>
            <input
              id="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="engineer@company.com"
              className="ops-input w-full"
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium mb-1">
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="ops-input w-full"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="ops-btn-primary w-full py-3"
          >
            {submitting
              ? "Please wait..."
              : mode === "login"
              ? "Sign In"
              : "Create Account"}
          </button>
        </form>

        {isPublicDemo && (
          <div className="mt-4 pt-4 border-t border-slate-200 dark:border-slate-800 space-y-2">
            <button
              type="button"
              disabled={submitting}
              onClick={handleDemoSession}
              className="w-full py-2.5 rounded-lg bg-[#54DED1] hover:bg-sky-300 disabled:opacity-50 text-[#101719] font-semibold text-sm"
            >
              Try Isolated Public Demo
            </button>
            <p className="text-[11px] text-center text-slate-500 dark:text-slate-400">
              Provisions an ephemeral sandbox workspace with synthetic telemetry.
            </p>
          </div>
        )}

        <div className="mt-6 text-center text-sm text-slate-500 dark:text-slate-400">
          {mode === "login" ? (
            <>
              Need an account?{" "}
              <Link to="/register" className="text-[var(--ops-accent)] hover:underline">
                Register
              </Link>
            </>
          ) : (
            <>
              Already have an account?{" "}
              <Link to="/login" className="text-[var(--ops-accent)] hover:underline">
                Sign In
              </Link>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
