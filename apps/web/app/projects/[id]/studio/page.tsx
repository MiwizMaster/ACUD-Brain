"use client";
import { useParams, useRouter } from "next/navigation";
import { useEffect } from "react";
import { get } from "@/lib/api";

export default function StudioIndex() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  useEffect(() => {
    get(`/projects/${id}/outline`).then((o) => o.nodes[0] && router.replace(`/projects/${id}/studio/${o.nodes[0].id}`)).catch(() => {});
  }, [id, router]);
  return <p className="muted">Đang mở Studio…</p>;
}
