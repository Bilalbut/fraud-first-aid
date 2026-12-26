import Link from "next/link";

// Fixed text only: no AI and no data loading, so it always opens instantly.
const steps = [
  "Call your bank now. Use the number on the back of your card or on the bank's official website.",
  "Ask them to block your cards and your mobile and internet banking.",
  "Ask for a complaint number and write it down.",
  "Change your banking and email passwords.",
  "Save the evidence: messages, screenshots, call times and transaction details.",
];

export default function EmergencyPage() {
  return (
    <>
      <h1>Money stolen? Do this now</h1>
      <ol>
        {steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      <p>
        After that: <Link href="/report">find the rules and draft your complaint</Link>
      </p>
      <p>
        Already sent it? <Link href="/summary">See the daily summary</Link>
      </p>
    </>
  );
}
