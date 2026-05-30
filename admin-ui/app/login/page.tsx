"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, setToken } from "@/lib/api";

export default function Login() {
  const router = useRouter();
  const [email, setEmail] = useState("admin@ascend.local");
  const [password, setPassword] = useState("admin1234");
  const [err, setErr] = useState("");

  async function submit() {
    setErr("");
    try {
      const r = await api.login(email, password);
      setToken(r.token);
      router.push("/");
    } catch (e) {
      setErr("Invalid credentials or backend unreachable.");
    }
  }

  return (
    <div className="max-w-sm mx-auto mt-24 card">
      <h1 className="text-xl font-bold mb-1">Sign in</h1>
      <p className="text-xs text-slate-400 mb-4">Admin actions require sign-in (RBAC).</p>
      <input value={email} onChange={(e) => setEmail(e.target.value)} placeholder="email"
             className="w-full mb-2 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
      <input value={password} onChange={(e) => setPassword(e.target.value)} type="password" placeholder="password"
             className="w-full mb-3 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
      <button onClick={submit} className="btn-primary w-full">Sign in</button>
      {err && <div className="text-bad text-sm mt-2">{err}</div>}
    </div>
  );
}
