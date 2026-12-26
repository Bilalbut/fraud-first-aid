import { notFound } from "next/navigation";
import { AiServiceError, callAiService } from "@/lib/ai-service";
import type { Case, SentEmail } from "@/lib/types";
import Refresh from "./refresh";
import SendBox from "./send-box";

const TOOLS: Record<string, string> = {
  search_rules: "Searched the rules",
  get_bank_contact: "Looked up the bank's helpline",
  calculate_deadline: "Calculated the deadline",
};

const KINDS: Record<string, string> = {
  refusal: "The bank refused",
  needs_documents: "The bank asks for documents",
  accepted: "The bank accepted your complaint",
  received: "The bank received your complaint",
  asks_for_secret: "Warning: suspicious message",
  unclear: "The reply is not clear",
};

function sentLine(email: SentEmail) {
  return email.status === "sent"
    ? `Sent to ${email.to} on ${email.at.replace("T", " at ").slice(0, 19)}.`
    : "We don't know if this email arrived, so it is not sent again.";
}

async function load(id: string): Promise<Case> {
  try {
    return await callAiService<Case>(`/cases/${encodeURIComponent(id)}`);
  } catch (error) {
    if (error instanceof AiServiceError && error.status === 404) notFound();
    throw error;
  }
}

export default async function CasePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const found = await load(id);
  const refused = found.replies.at(-1)?.kind === "refusal";
  const urdu = found.report.language === "ur";
  return (
    <>
      {found.email && <Refresh />}
      <h1>Your case</h1>
      <h2>Next step</h2>
      <p>{found.next_step}</p>
      <dl>
        {found.complaint_number && (
          <>
            <dt>Complaint number</dt>
            <dd>{found.complaint_number}</dd>
          </>
        )}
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
            <dt>{refused ? "Last" : "If it does not, last"} day to go to the Banking Mohtasib</dt>
            <dd>
              {found.dates.mohtasib_by}.
              {!refused && " If the bank refuses earlier, count 30 days from its answer."}
            </dd>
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

      {found.email && (
        <>
          <h2>Email to your bank</h2>
          <p>{sentLine(found.email)}</p>
          <blockquote className="sent">{found.email.letter}</blockquote>
          <a className="whatsapp" href={found.whatsapp} target="_blank" rel="noreferrer">
            Open WhatsApp with my message
          </a>
        </>
      )}
      {!found.email && found.letter && (
        <SendBox id={id} title="Your complaint letter" to={found.email_to} letter={found.letter} whatsapp={found.whatsapp} />
      )}

      {found.replies.map((reply, index) => (
        <section key={reply.id}>
          <h2>{KINDS[reply.kind]}</h2>
          <p>Reply of {reply.received_on}:</p>
          <blockquote className="sent" dir="auto">{reply.text}</blockquote>
          {reply.trace.length > 0 && (
            <>
              <p>Before writing the draft, the agent searched for:</p>
              <ol>
                {reply.trace.map((step, number) => <li key={number}>{step.detail}</li>)}
              </ol>
            </>
          )}
          {reply.sent && (
            <>
              <p>Your answer. {sentLine(reply.sent)}</p>
              <blockquote className="sent">{reply.sent.letter}</blockquote>
            </>
          )}
          {!reply.sent && reply.draft && reply.draft_to && index === found.replies.length - 1 && (
            <SendBox
              id={id}
              title="Draft of your next message"
              to={reply.draft_to}
              letter={reply.draft}
              replyId={reply.id}
            />
          )}
        </section>
      ))}

      <h2>What the agent did first</h2>
      <ol>
        {found.trace.map((step, index) => (
          <li key={index}>{TOOLS[step.tool] ?? step.tool}: {step.detail}</li>
        ))}
      </ol>
    </>
  );
}
