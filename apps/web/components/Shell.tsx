"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, ReactNode, useContext, useEffect, useState } from "react";
import { get, post } from "@/lib/api";
import { ROLE } from "@/lib/labels";

type Me = { user: { id: string; email: string; full_name: string; system_role: string | null } };
const MeCtx = createContext<Me | null>(null);
export const useMe = () => useContext(MeCtx);

const NAV: [string, string][] = [
  ["/", "Tổng quan"], ["/projects", "Dự án"], ["/knowledge", "Kho tri thức"], ["/experts", "Chuyên gia AI"],
  ["/studio", "AI Studio"], ["/reviews", "Phản biện"], ["/strategy", "Định hướng"], ["/jobs", "Công việc"], ["/admin", "Quản trị"],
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
          <div className="brand"><strong>ACUD Brain</strong><small>Urban Intelligence · v1.0</small></div>
          <nav>
            {NAV.filter(([href]) => href !== "/admin" || me?.user.system_role).map(([href, label]) => (
              <Link key={href} href={href} className={(href === "/" ? path === "/" : path.startsWith(href)) ? "nav active" : "nav"}>{label}</Link>
            ))}
          </nav>
          <div className="sidebar-foot">
            <Link href="/notifications" className="nav">Thông báo {unread > 0 && <span className="badge bad">{unread}</span>}</Link>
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
