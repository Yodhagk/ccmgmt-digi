import Link from "next/link";
import Brand from "@/components/brand";
import Regions from "./regions";
import Preview from "./preview";

const cases = [
  ["01", "Email verification", "Who can open my dashboard?", "New accounts require a six-digit email code before the dashboard opens. FinEdge limits repeated unsuccessful sign-ins and stores password hashes.", "Codes expire after 10 minutes or five failed attempts."],
  ["02", "Record access", "Who can see my statements?", "The API checks your workspace and permissions. Personal profiles can read their own records. Authorized staff can review records within their organization.", "Use an individual account for a private profile. Never share your password or verification code."],
  ["03", "Browser protection", "How does the site limit unwanted scripts?", "Each page response uses a fresh script authorization value. Browser policies also restrict form submissions to this site and prevent other sites from framing the dashboard.", "FinEdge disables camera, microphone and location access on its pages."],
  ["04", "Session protection", "What happens when I sign out?", "FinEdge keeps the browser session in an HttpOnly cookie. Signing out invalidates existing sessions for that login, including sessions on other devices.", "Sign out when you finish on a shared computer."],
];

const features = [
  ["Review spending", "Compare a card bill with purchases and refunds. Check the last four digits to identify the right account."],
  ["Plan repayments", "Review the principal remaining on a loan and explore the effect of an extra payment with the calculators."],
  ["Check monthly bills", "See which payments have been recorded and what remains due before your next installment."],
];

export default function Home() {
  return (
    <main className="bg-[#f4f6f8] text-[#092137]">
      <div className="finance-sky relative isolate overflow-hidden text-white">
      <svg aria-hidden="true" viewBox="0 0 1440 650" className="pointer-events-none absolute inset-x-0 top-24 -z-10 w-full text-cyan-300/15" fill="none" stroke="currentColor">
        {Array.from({ length: 18 }, (_, i) => (
          <path key={i} d={`M-20 ${435+i*11} C310 ${670+i*4} 470 ${335+i*12} 760 380 S1230 ${110+i*16} 1470 ${60+i*7}`} />
        ))}
      </svg>
      <div className="mx-auto max-w-7xl px-5 sm:px-10">
        <nav className="flex items-center justify-between border-b border-white/15 py-5">
          <div className="flex items-center gap-3"><Brand /><span className="border-l border-white/30 pl-3 text-xs text-slate-200">by AINexusOps</span></div>
          <div className="hidden gap-7 text-sm text-slate-200 lg:flex">
            <a href="#platform">Tracking</a><a href="#security">Security</a><a href="#regions">Regions</a><a href="#access">Accounts</a>
          </div>
          <div className="flex items-center gap-6 font-semibold">
            <Link href="/login" className="hover:underline">Sign in</Link>
            <Link href="/register" className="hidden rounded-full border border-white/40 px-5 py-2 hover:bg-white/10 sm:block">Create workspace</Link>
          </div>
        </nav>
        <section className="grid items-center gap-12 py-14 lg:grid-cols-[1.15fr_1fr] lg:py-24">
          <div>
            <p className="mb-6 text-xs font-bold uppercase tracking-[.22em] text-teal-300">Personal finance · FinEdge</p>
            <h1 className="text-5xl font-semibold leading-[1.06] tracking-[-.045em] sm:text-6xl xl:text-7xl">Your cards.<br />Your loans.<br /><span className="font-serif font-normal italic text-teal-300">Your next payment.</span></h1>
            <p className="my-7 max-w-lg text-lg leading-8 text-slate-200">Check card spending, see what’s left on a loan and review upcoming bills in one dashboard. Choose from 32 currencies when you register.</p>
            <div className="flex flex-wrap items-center gap-5 font-semibold">
              <Link href="/register?type=individual" className="rounded-full bg-teal-300 px-6 py-4 text-slate-950 hover:bg-teal-200">Start personal tracking &rarr;</Link>
              <Link href="/overview" className="hover:underline">Open workspace</Link>
            </div>
            <p className="mt-5 text-sm text-slate-300">Demo only. Use sample records. Never enter a full card number, PIN or security code.</p>
            <p className="mt-5 flex flex-wrap gap-x-6 gap-y-2 text-sm font-semibold text-teal-200">
              <a className="inline-flex items-center gap-2 hover:underline" href="#security">
                <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                  <path d="M12 2 3 6v5q0 7 9 11 9-4 9-11V6Z"/><path d="m8 12 3 3 5-6"/>
                </svg>Account protection
              </a>
              <a href="#regions" className="hover:underline">Regional privacy guide ↓</a></p>
          </div>
          <Preview />
        </section>
        <section id="platform" aria-label="Features" className="grid gap-9 border-t border-white/15 py-10 md:grid-cols-3">
          {features.map(([title, detail], i) => (
            <div key={title}>
              <h2 className="flex items-center gap-3 text-xl font-semibold">
                <span className="font-mono text-sm text-teal-300">0{i+1}</span>{title}
              </h2>
              <p className="mt-3 max-w-sm leading-7 text-slate-300">{detail}</p>
            </div>
          ))}
        </section>
      </div>
      </div>
      <section id="security" className="mx-auto grid max-w-7xl gap-10 px-5 py-16 sm:px-10 lg:grid-cols-[2fr_3fr] lg:py-24">
        <div>
          <p className="text-xs font-bold uppercase tracking-[.2em] text-teal-800">Security at FinEdge</p>
          <h2 className="mt-5 max-w-sm text-4xl font-semibold tracking-tight sm:text-5xl">How your account is protected</h2>
          <p className="mt-5 max-w-sm leading-7 text-slate-600">See what happens when you register, open a statement or sign out. FinEdge is a demonstration environment. No funds move through the app.</p>
          <p className="mt-5 text-sm text-slate-600">Technical reference · <a className="font-semibold text-teal-800 underline" href="https://owasp.org/projects/secure-headers-project">OWASP Secure Headers</a></p>
        </div>
        <div className="border-t border-slate-300">
          {cases.map(([id, team, title, body, result], i) => (
            <details key={id} open={i === 0} className="group border-b border-slate-300 py-6">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4">
                <span><span className="block text-sm text-teal-800">{id} &nbsp; / &nbsp; {team}</span>
                  <span className="mt-2 block text-xl font-semibold">{title}</span></span>
                <span aria-hidden="true" className="text-3xl font-light group-open:rotate-45">+</span>
              </summary>
              <p className="my-4 leading-7 text-slate-600">{body}</p>
              <p className="rounded-lg bg-teal-100 p-4 text-sm font-semibold text-teal-950">{result}</p>
            </details>
          ))}
        </div>
      </section>
      <Regions />
      <section id="access" className="border-t border-slate-200 bg-white">
        <div className="mx-auto grid max-w-7xl gap-8 px-5 py-16 sm:px-10 md:grid-cols-3">
          <h2 className="text-3xl font-semibold tracking-tight">Choose your account</h2>
          <div><h3 className="text-xl font-semibold">Individual</h3>
            <p className="my-4 text-slate-600">Use a private profile to view your own records and explore loan calculators.</p>
            <Link className="font-semibold text-teal-800" href="/register?type=individual">Register individually →</Link>
          </div>
          <div><h3 className="text-xl font-semibold">Workspace</h3>
            <p className="my-4 text-slate-600">Manage multiple clients, assign employee IDs and give staff access by role.</p>
            <Link className="font-semibold text-teal-800" href="/register">Set up a workspace →</Link>
          </div>
        </div>
      </section>
      <footer className="bg-[#071729] text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm sm:px-10">
          <Brand /><span>AINexusOps · Financial software</span><span>Commercial terms are confidential.</span>
        </div>
      </footer>
    </main>
  );
}
