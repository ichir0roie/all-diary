"use client";

import { signOut } from "aws-amplify/auth";
import Link from "next/link";
import { usePathname } from "next/navigation";
import StreakBadge from "@/components/StreakBadge";
import { loginRequired } from "@/lib/auth";
import { clearDrafts } from "@/lib/draft";
import { T } from "@/lib/text";

const LINKS = [
  { href: "/", label: T.nav.diary },
  { href: "/board", label: T.nav.board },
  { href: "/search", label: T.nav.search },
  { href: "/tag-search", label: T.nav.tagSearch },
  { href: "/past", label: T.nav.past },
  { href: "/on-this-day", label: T.nav.onThisDay },
  { href: "/habit", label: T.nav.habit },
  { href: "/heatmap", label: T.nav.heatmap },
  { href: "/similar", label: T.nav.similar },
  { href: "/data", label: T.nav.data },
];

export default function Nav() {
  const pathname = usePathname();
  const leave = () => {
    clearDrafts();
    signOut();
  };

  return (
    <nav className="nav">
      <Link href="/" className="brand">{T.appName}</Link>
      {LINKS.map((link) => (
        <Link key={link.href} href={link.href} className={pathname === link.href ? "active" : ""}>
          {link.label}
          {link.href === "/habit" && <StreakBadge />}
        </Link>
      ))}
      {loginRequired && (
        <button type="button" className="ghost sign-out" onClick={leave}>
          {T.nav.signOut}
        </button>
      )}
    </nav>
  );
}
