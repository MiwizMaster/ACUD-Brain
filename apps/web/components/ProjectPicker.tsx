"use client";
import Link from "next/link";
import { Card, ErrorBox, useData } from "@/components/ui";

export default function ProjectPicker({ title, hint, suffix }: { title: string; hint: string; suffix: string }) {
  const { data, error } = useData<any[]>("/projects");
  return (
    <>
      <h1>{title}</h1>
      <p className="muted">{hint}</p>
      <ErrorBox error={error} />
      <Card>
        <table><tbody>{data?.filter((p) => p.role).map((p) => <tr key={p.id}><td>{p.code}</td><td>{p.name}</td>
          <td><Link href={`/projects/${p.id}${suffix}`}>Mở →</Link></td></tr>)}</tbody></table>
      </Card>
    </>
  );
}
