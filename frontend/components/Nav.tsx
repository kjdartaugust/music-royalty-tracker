"use client";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { clearToken } from "@/lib/api";

export default function Nav() {
  const path = usePathname();
  const router = useRouter();
  const links = [
    { href: "/dashboard", label: "Dashboard" },
    { href: "/reviews", label: "Review Queue" },
  ];
  return (
    <div className="nav">
      <div className="brand">
        Ghana<span>Royalty</span>
      </div>
      {links.map((l) => (
        <Link key={l.href} href={l.href} className={path === l.href ? "active" : ""}>
          {l.label}
        </Link>
      ))}
      <div className="spacer" />
      <button
        className="btn ghost"
        onClick={() => {
          clearToken();
          router.push("/login");
        }}
      >
        Sign out
      </button>
    </div>
  );
}
