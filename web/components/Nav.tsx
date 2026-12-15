"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const items = [
  ["/", "Trends"],
  ["/cooccurrence", "Together"],
  ["/search", "Search"],
  ["/gap", "Skill gap"],
] as const;

export default function Nav() {
  const path = usePathname();
  return (
    <nav aria-label="Main">
      {items.map(([href, label]) => (
        <Link key={href} href={href} aria-current={path === href ? "page" : undefined}>
          {label}
        </Link>
      ))}
    </nav>
  );
}
