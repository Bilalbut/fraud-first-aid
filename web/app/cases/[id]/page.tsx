import { notFound } from "next/navigation";
import { AiServiceError, callAiService } from "@/lib/ai-service";
import type { Case } from "@/lib/types";

const TOOLS: Record<string, string> = {
  search_rules: "Searched the rules",
  get_bank_contact: "Looked up the bank's helpline",
  calculate_deadline: "Calculated the deadline",
};

async function load(id: string): Promise<Case> {
  try {
    return await callAiService<Case>(`/cases/${encodeURIComponent(id)}`);
  } catch (error) {
    if (error instanceof AiServiceError && error.status === 404) notFound();
    throw error;
  }
}

export default async function CasePage({ params }: { params: Promise<{ id: string }> }) {
  const found = await load((await params).id);
  const urdu = found.report.language === "ur";
  return (
    <>
      <h1>Your case</h1>
      <h2>Next step</h2>
      <p>{found.next_step}</p>
      <dl>
        <dt>Bank helpline</dt>
        <dd>
          {found.contact === "TO CHECK"
            ? "TO CHECK. Use the number on your card or the bank's official website."
            : found.contact}
        </dd>
        {found.dates.bank_answers_by && (
          <>
            <dt>The bank should give its final answer by</dt>
            <dd>{found.dates.bank_answers_by}</dd>
          </>
        )}
        {found.dates.mohtasib_by && (
          <>
            <dt>If it does not, last day to go to the Banking Mohtasib</dt>
            <dd>{found.dates.mohtasib_by}. If the bank refuses earlier, count 30 days from its answer.</dd>
          </>
        )}
      </dl>
      {found.missing.length > 0 && <p>Still missing: {found.missing.join(", ")}.</p>}

      <h2>Rules that may help you</h2>
      {found.no_rule && <p>{found.no_rule}</p>}
      <ul>
        {found.claims.map((claim) => (
          <li key={claim.source + claim.section + claim.title}>
            {urdu && claim.text !== claim.title && (
              <p lang="ur" dir="rtl">{claim.text}</p>
            )}
            <strong>{claim.title}</strong>
            {claim.limits.map((limit) => (
              <p key={limit}>But: {limit}</p>
            ))}
            <blockquote>{claim.quote}</blockquote>
            <a href={claim.url}>{claim.source}, section {claim.section}</a>
          </li>
        ))}
      </ul>

      {found.letter && (
        <>
          <h2>Draft complaint letter</h2>
          <p>Check it, change what you need and send it yourself. The app sends nothing.</p>
          <textarea aria-label="Complaint letter" rows={22} defaultValue={found.letter} />
        </>
      )}

      <h2>What the agent did</h2>
      <ol>
        {found.trace.map((step, index) => (
          <li key={index}>{TOOLS[step.tool] ?? step.tool}: {step.detail}</li>
        ))}
      </ol>
    </>
  );
}
