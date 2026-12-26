import type { Metadata } from "next";
import Link from "next/link";
import { callAiService } from "@/lib/ai-service";
import type { DaySummary } from "@/lib/types";

export const metadata: Metadata = { title: "Daily summary" };
export const dynamic = "force-dynamic";

function Day({ summary }: { summary: DaySummary }) {
  if (summary.cases.length === 0) return <p>No complaint has been sent yet.</p>;
  return (
    <ul>
      {summary.cases.map((line) => (
        <li key={line.case_id}>
          <strong>{line.bank}: {line.status}</strong>
          {line.new_today && " (new today)"}
          <br />
          {line.until && (
            <>
              Date to watch: {line.until} ({line.days_left} days left)
              <br />
            </>
          )}
          {line.next_step}
          {line.draft_waiting && " A draft is waiting for your approval."}
          <br />
          <Link href={`/cases/${line.case_id}`}>Open the case</Link>
        </li>
      ))}
    </ul>
  );
}

export default async function SummaryPage() {
  const { now, saved } = await callAiService<{ now: DaySummary; saved: DaySummary[] }>(
    "/summaries",
  );
  return (
    <>
      <h1>Daily summary</h1>
      <h2>Right now</h2>
      <Day summary={now} />
      <h2>Saved at the end of each day</h2>
      {saved.length === 0 && <p>Nothing saved yet.</p>}
      {saved.map((summary) => (
        <details key={summary.day}>
          <summary>{summary.day}</summary>
          <Day summary={summary} />
        </details>
      ))}
    </>
  );
}
