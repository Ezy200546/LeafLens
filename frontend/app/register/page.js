"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { signUp } from "@/lib/auth-client";
import { Shell } from "../ui";

export default function RegisterPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    const form = new FormData(e.target);
    const { error } = await signUp.email({
      name: form.get("name"),
      email: form.get("email"),
      password: form.get("password"),
      role: form.get("role"),
    });
    setLoading(false);
    if (error) setError(error.message || "Could not register");
    else router.push("/");
  }

  const form = (
    <div className="card">
      <h2 className="mb-6 text-2xl font-semibold">Create an account</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <input name="name" placeholder="Full name" required className="input" />
        <input name="email" type="email" placeholder="Email" required className="input" />
        <input name="password" type="password" placeholder="Password (8+ characters)" minLength={8} required className="input" />
        <select name="role" defaultValue="farmer" className="input">
          <option value="farmer">I am a farmer</option>
          <option value="agronomist">I am an agronomist</option>
        </select>
        {error && <p className="text-center text-sm text-red-600">{error}</p>}
        <button disabled={loading} className="btn mt-2 w-full">{loading ? "Please wait..." : "Register"}</button>
      </form>
      <p className="mt-5 text-center text-sm">
        Already have an account? <Link href="/login" className="font-semibold text-green-700">Log in</Link>
      </p>
    </div>
  );

  return (
    <Shell side={form} back>
      <h1 className="text-4xl font-semibold leading-tight md:text-5xl">Join<br />LeafLens</h1>
      <p className="mt-4 max-w-sm text-white/80">
        Farmers get quick answers about rice leaf diseases. Agronomists help when the app is not sure.
      </p>
    </Shell>
  );
}
