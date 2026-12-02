"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, ReactNode, useContext, useEffect, useState } from "react";
import { get, post } from "@/lib/api";
import { ROLE } from "@/lib/labels";

type Me = { user: { id: string; email: string; full_name: string; system_role: string | null } };
const MeCtx = createContext<Me | null>(null);
export const useMe = () => useContext(MeCtx);

const P = {
  home: "M3 12l9-8 9 8M5 10v10h5v-6h4v6h5V10",
  folder: "M3 6h6l2 2h10v11H3z",
  db: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zm0 0v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  users: "M16 19v-1a4 4 0 00-4-4H7a4 4 0 00-4 4v1M9.5 10a3 3 0 100-6 3 3 0 000 6M21 19v-1a4 4 0 00-3-3.9M15.5 4.1a3 3 0 010 5.8",
  spark: "M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2z",
  check: "M9 12l2 2 4-4M12 3a9 9 0 100 18 9 9 0 000-18",
  compass: "M12 3a9 9 0 100 18 9 9 0 000-18M15.5 8.5l-2 5-5 2 2-5z",
  list: "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
  gear: "M12 15a3 3 0 100-6 3 3 0 000 6M19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z",
  bell: "M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 01-3.4 0",
};

export function Icon({ d }: { d: string }) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>;
}

const NAV: [string, string, string][] = [
  ["/", "Tổng quan", P.home], ["/projects", "Dự án", P.folder], ["/knowledge", "Kho tri thức", P.db], ["/experts", "Chuyên gia AI", P.users],
  ["/studio", "AI Studio", P.spark], ["/reviews", "Phản biện", P.check], ["/strategy", "Định hướng", P.compass], ["/jobs", "Công việc", P.list],
  ["/admin", "Quản trị", P.gear],
];

export default function Shell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [unread, setUnread] = useState(0);
  const isLogin = path.startsWith("/login");

  useEffect(() => {
    if (isLogin) return;
    get<Me>("/auth/me").then(setMe).catch(() => {});
    const load = () => get<any[]>("/notifications?unread=true").then((n) => setUnread(n.length)).catch(() => {});
    load();
    const t = setInterval(load, 30000);
    return () => clearInterval(t);
  }, [isLogin, path]);

  if (isLogin) return <>{children}</>;
  return (
    <MeCtx.Provider value={me}>
      <div className="layout">
        <aside className="sidebar">
          <div className="brand"><div className="logo">ACUD</div><div><strong>ACUD Brain</strong><small>In-house AI operating system</small></div></div>
          <nav>
            <div className="nav-label">Không gian làm việc</div>
            {NAV.filter(([href]) => href !== "/admin" || me?.user.system_role).map(([href, label, d]) => (
              <Link key={href} href={href} className={(href === "/" ? path === "/" : path.startsWith(href)) ? "nav active" : "nav"}><Icon d={d} />{label}</Link>
            ))}
          </nav>
          <div className="sidebar-foot">
            <Link href="/notifications" className={path.startsWith("/notifications") ? "nav active" : "nav"}><Icon d={P.bell} />Thông báo {unread > 0 && <span className="badge red">{unread}</span>}</Link>
            {me && <div className="me"><div>{me.user.full_name}</div><small>{me.user.email}</small>
              {me.user.system_role && <small>{ROLE[me.user.system_role]}</small>}</div>}
            <button className="btn ghost" onClick={async () => { await post("/auth/logout").catch(() => {}); router.push("/login"); }}>Đăng xuất</button>
          </div>
        </aside>
        <main className="main">{children}</main>
      </div>
    </MeCtx.Provider>
  );
}
