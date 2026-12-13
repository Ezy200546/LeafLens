"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { signIn } from "@/lib/auth-client";
import { Shell } from "../ui";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    const form = new FormData(e.target);
    const { error } = await signIn.email({
      email: form.get("email"),
      password: form.get("password"),
    });
    setLoading(false);
    if (error) setError(error.message || "Could not log in");
    else router.push("/");
  }

  const form = (
    <div className="card">
      <h2 className="mb-6 text-2xl font-semibold">Log in</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <input name="email" type="email" placeholder="Email" required className="input" />
        <input name="password" type="password" placeholder="Password" required className="input" />
        {error && <p className="text-center text-sm text-red-600">{error}</p>}
        <button disabled={loading} className="btn mt-2 w-full">{loading ? "Please wait..." : "Log in"}</button>
      </form>
      <p className="mt-5 text-center text-sm">
        No account yet? <Link href="/register" className="font-semibold text-green-700">Register</Link>
      </p>
    </div>
  );

  return (
    <Shell side={form} back>
      <h1 className="text-4xl font-semibold leading-tight md:text-5xl">Welcome<br />back</h1>
      <p className="mt-4 max-w-sm text-white/80">Log in to check your rice leaves and see your past results.</p>
    </Shell>
  );
}
