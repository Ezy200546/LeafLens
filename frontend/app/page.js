"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { authClient, signOut, useSession } from "@/lib/auth-client";
import { Capsule, LeafWall, Shell } from "./ui";

// Address of FastAPI. On Vercel, set NEXT_PUBLIC_API_URL; on your laptop it is 127.0.0.1:8000.
const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export default function HomePage() {
  const { data: session, isPending } = useSession();
  const [health, setHealth] = useState("checking...");
  const [me, setMe] = useState(null);

  // 1) Is FastAPI running?
  useEffect(() => {
    fetch(`${API}/health`)
      .then((r) => r.json())
      .then((d) => setHealth(d.status))
      .catch(() => setHealth("not reachable"));
  }, []);

  // 2) When logged in: get a JWT and ask FastAPI "who am I?"
  useEffect(() => {
    if (!session) return setMe(null);
    authClient.token().then(async ({ data }) => {
      try {
        const r = await fetch(`${API}/me`, { headers: { Authorization: `Bearer ${data?.token}` } });
        setMe(r.ok ? await r.json() : { error: `FastAPI said ${r.status}` });
      } catch {
        setMe({ error: "FastAPI not reachable" });
      }
    });
  }, [session]);

  return (
    <Shell side={<Capsule />} below={<Steps health={health} me={me} />}>
      {isPending ? (
        <p>Loading...</p>
      ) : session ? (
        <>
          <h1 className="text-4xl font-semibold leading-tight md:text-5xl">Hello,<br />{session.user.name}</h1>
          <p className="mt-4 text-white/80">{session.user.email}</p>
          <span className="mt-3 inline-block rounded-full bg-white/15 px-4 py-1 text-sm capitalize">{session.user.role}</span>
          <div className="mt-8">
            <button onClick={() => signOut()} className="btn">Log out</button>
          </div>
        </>
      ) : (
        <>
          <h1 className="text-4xl font-semibold leading-tight md:text-5xl">Healthy rice,<br />clear answers</h1>
          <p className="mt-4 max-w-sm text-white/80">
            Photograph a rice leaf and get the disease and a treatment in seconds. Not sure? An agronomist will check it.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/register" className="btn">Get started</Link>
            <Link href="/login" className="btn-ghost">Log in</Link>
          </div>
        </>
      )}
    </Shell>
  );
}

// Camera viewfinder on the "Snap a leaf" card: focus corners, camera button, moving scan line
function Scanner() {
  const corner = "absolute h-8 w-8 border-white";
  return (
    <div className="absolute inset-x-8 top-7 bottom-36">
      <span className={`${corner} left-0 top-0 rounded-tl-2xl border-l-4 border-t-4`} />
      <span className={`${corner} right-0 top-0 rounded-tr-2xl border-r-4 border-t-4`} />
      <span className={`${corner} bottom-0 left-0 rounded-bl-2xl border-b-4 border-l-4`} />
      <span className={`${corner} bottom-0 right-0 rounded-br-2xl border-b-4 border-r-4`} />

      <div className="scan-line absolute inset-x-3 h-0.5 rounded-full bg-lime-300 shadow-[0_0_12px_3px_rgba(190,242,100,0.8)]" />

      <div className="absolute left-1/2 top-1/2 flex h-16 w-16 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-white/25 ring-4 ring-white/40 backdrop-blur-sm">
        <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z" />
          <circle cx="12" cy="13" r="3.5" />
        </svg>
      </div>
    </div>
  );
}

// Diagnosis scene: a sick yellow leaf, a magnifying glass moving over it,
// a checklist that ticks itself off, and a result tag that pops up.
const CHECKS = ["Leaf colour", "Spot pattern", "Pests", "Treatment"];
const SPOTS = [[38, 40, 4], [58, 54, 5], [45, 68, 3], [60, 30, 3], [34, 56, 2.5], [52, 80, 3.5]];
function DiagnosisScene() {
  return (
    <svg viewBox="0 0 320 150" preserveAspectRatio="xMidYMid meet" className="h-36 w-full" aria-hidden="true">
      <defs>
        <linearGradient id="sickLeaf" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#4d7c0f" />
          <stop offset=".45" stopColor="#a3b818" />
          <stop offset="1" stopColor="#facc15" />
        </linearGradient>
        <clipPath id="lens"><circle cx="222" cy="70" r="22" /></clipPath>
      </defs>

      {/* checklist notepad */}
      <rect x="18" y="18" width="104" height="122" rx="10" fill="#fffbeb" />
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <circle key={i} cx={32 + i * 15} cy="18" r="3.5" fill="none" stroke="#9ca3af" strokeWidth="2" />
      ))}
      <text x="70" y="38" textAnchor="middle" fontSize="9" fontWeight="700" fill="#166534">CHECKLIST</text>
      {CHECKS.map((label, i) => (
        <g key={label}>
          <line x1="28" x2="112" y1={46 + i * 23} y2={46 + i * 23} stroke="#e5e7eb" />
          <circle cx="34" cy={58 + i * 23} r="6.5" fill="#dcfce7" stroke="#16a34a" strokeWidth="1.2" />
          <path className="tick" style={{ animationDelay: `${0.6 + i * 0.9}s` }} d={`M30.5 ${58 + i * 23}l2.5 2.5 4.5-5`} stroke="#15803d" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          <text x="46" y={61 + i * 23} fontSize="9" fill="#374151">{label}</text>
        </g>
      ))}

      {/* sick leaf with brown spots */}
      <circle cx="225" cy="72" r="64" fill="#ffffff" fillOpacity=".08" />
      <g transform="translate(225 72) rotate(50) scale(1.4) translate(-50 -50)">
        <path d="M50 4C82 24 86 70 50 96 14 70 18 24 50 4z" fill="url(#sickLeaf)" />
        <path d="M50 10V92" stroke="#3f6212" strokeOpacity=".5" strokeWidth="2" />
        {SPOTS.map(([x, y, r], i) => <circle key={i} cx={x} cy={y} r={r} fill="#78350f" fillOpacity=".75" />)}
      </g>

      {/* magnifying glass that moves around, showing spots up close */}
      <g className="search">
        <g clipPath="url(#lens)">
          <rect x="198" y="46" width="48" height="48" fill="#eab308" />
          <path d="M198 88 L246 52" stroke="#4d7c0f" strokeWidth="3" />
          <circle cx="212" cy="62" r="6" fill="#78350f" />
          <circle cx="232" cy="78" r="4.5" fill="#78350f" />
          <circle cx="228" cy="58" r="2.5" fill="#92400e" />
        </g>
        <circle cx="222" cy="70" r="22" fill="#ffffff" fillOpacity=".15" stroke="#1f2937" strokeWidth="5" />
        <path d="M238 86 L258 106" stroke="#1f2937" strokeWidth="8" strokeLinecap="round" />
      </g>

      {/* result tag */}
      <g className="pop">
        <rect x="190" y="118" width="116" height="24" rx="12" fill="#ffffff" />
        <circle cx="203" cy="130" r="4" fill="#b45309" />
        <text x="254" y="134" textAnchor="middle" fontSize="10" fontWeight="600" fill="#166534">Brown spot · 92%</text>
      </g>
    </svg>
  );
}

// Cartoon of an agronomist kneeling in a crop field, checking a tablet.
// Plants sway, the tablet screen glows, and an "answer sent" bubble pops up.
const VP = [215, 70]; // point where the crop rows meet on the horizon
const ROWS = [95, 175, 255, 335]; // where each row ends at the bottom
function AgronomistScene() {
  const lerp = (a, b, t) => a + (b - a) * t;
  return (
    <svg viewBox="0 0 320 150" preserveAspectRatio="xMidYMid slice" className="h-36 w-full" aria-hidden="true">
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#cfeafe" />
          <stop offset="1" stopColor="#f0fdf4" />
        </linearGradient>
      </defs>
      <rect width="320" height="150" fill="url(#sky)" />
      <circle cx="300" cy="60" r="10" fill="#fef9c3" />

      {/* far field and soil */}
      <rect y="62" width="320" height="10" rx="5" fill="#4d7c0f" />
      <rect y="70" width="320" height="80" fill="#9a7b56" />

      {/* crop rows going into the distance, with plants that sway */}
      {ROWS.map((x, r) => (
        <g key={r}>
          <polygon points={`${VP[0] - 2},${VP[1]} ${VP[0] + 2},${VP[1]} ${x + 24},150 ${x - 24},150`} fill="#65a30d" />
          {[0.25, 0.45, 0.65, 0.85, 1].map((t, i) => (
            <g key={i} className="sway" style={{ animationDelay: `${(r + i) * 0.3}s` }}>
              <ellipse cx={lerp(VP[0], x, t) - 4 * t} cy={lerp(VP[1], 150, t) - 2} rx={3 + 11 * t} ry={2 + 6 * t} fill={i % 2 ? "#4d7c0f" : "#84cc16"} />
              <ellipse cx={lerp(VP[0], x, t) + 6 * t} cy={lerp(VP[1], 150, t) - 5 * t} rx={2 + 8 * t} ry={1.5 + 5 * t} fill="#a3e635" />
            </g>
          ))}
        </g>
      ))}

      {/* the agronomist */}
      <g strokeLinecap="round" strokeLinejoin="round">
        {/* legs (jeans), kneeling */}
        <path d="M62 112 L84 140 L44 142" stroke="#3b6ea5" strokeWidth="15" fill="none" />
        <path d="M70 110 L106 114 L108 142" stroke="#4a80bd" strokeWidth="15" fill="none" />
        {/* shirt, leaning forward */}
        <path d="M50 116 L58 74 Q66 52 92 56 L104 68 L86 116 Z" fill="#374151" />
        {/* head and cap */}
        <circle cx="108" cy="50" r="11" fill="#e0a877" />
        <path d="M96 47 Q97 33 110 34 Q121 35 120 46 Z" fill="#4b5563" />
        <path d="M116 44 L132 48 L118 49 Z" fill="#4b5563" />
        {/* arms holding the tablet */}
        <path d="M86 64 L98 88 L128 84" stroke="#374151" strokeWidth="10" fill="none" />
        <path d="M98 88 L128 84" stroke="#e0a877" strokeWidth="7" fill="none" />
        <path d="M92 70 L112 78 L132 76" stroke="#e0a877" strokeWidth="7" fill="none" />
        {/* tablet with a glowing screen */}
        <g transform="rotate(-32 140 80)">
          <rect x="124" y="70" width="32" height="22" rx="3" fill="#111827" />
          <rect className="glow" x="127" y="73" width="26" height="16" rx="1.5" fill="#bef264" />
          <path d="M134 86c0-6 4-10 9-11 0 6-4 10-9 11z" fill="#166534" />
        </g>
      </g>

      {/* big leaves in front */}
      <g className="sway"><path d="M118 150 C112 128 124 116 136 112 C138 128 132 142 118 150z" fill="#65a30d" /></g>
      <g className="sway" style={{ animationDelay: "1s" }}><path d="M20 150 C14 132 22 120 34 116 C38 132 32 144 20 150z" fill="#84cc16" /></g>

      {/* "answer sent" bubble */}
      <g className="pop">
        <rect x="160" y="14" width="112" height="26" rx="13" fill="#ffffff" stroke="#bbf7d0" />
        <path d="M172 40 L168 48 L180 40 Z" fill="#ffffff" />
        <text x="216" y="31" textAnchor="middle" fontSize="11" fontWeight="600" fill="#166534">Expert answer sent ✓</text>
      </g>
    </svg>
  );
}

// White area: three rounded cards (how it works) + system status
function Steps({ health, me }) {
  return (
    <>
      <div className="grid gap-6 md:grid-cols-3">
        <div className="relative h-72 overflow-hidden rounded-[3rem] shadow-xl">
          <LeafWall className="absolute inset-0 h-full w-full" />
          <Scanner />
          <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-green-950/90 to-transparent p-7 text-white">
            <h3 className="text-xl font-semibold">Snap a leaf</h3>
            <p className="text-sm text-white/80">Take a clear photo of one rice leaf.</p>
          </div>
        </div>

        <div className="relative h-72 overflow-hidden rounded-[3rem] bg-gradient-to-br from-[#14532d] to-lime-500 text-white shadow-xl">
          <DiagnosisScene />
          <div className="px-8 pt-4">
            <h3 className="text-xl font-semibold">Get a diagnosis</h3>
            <p className="mt-1 text-sm text-white/85">See the disease, how sure the app is, and what treatment to use.</p>
          </div>
        </div>

        <div className="relative h-72 overflow-hidden rounded-[3rem] bg-white shadow-xl shadow-green-900/10 ring-1 ring-green-50">
          <AgronomistScene />
          <div className="px-8 pt-4">
            <h3 className="text-xl font-semibold">Ask an agronomist</h3>
            <p className="mt-1 text-sm text-green-800/80">Tap &quot;I don&apos;t agree&quot; and an expert answers right in the app.</p>
          </div>
        </div>
      </div>

      <p className="mt-10 text-center text-sm text-green-800/70">
        FastAPI: <b>{health}</b>
        {me && <> · /me: <b>{me.error || `${me.email} (${me.role})`}</b></>}
      </p>
    </>
  );
}
