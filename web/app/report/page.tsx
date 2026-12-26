"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";

const MESSAGES: Record<string, string> = {
  AI_SERVICE_DOWN: "The AI service is not running.",
  OLLAMA_OFF: "Ollama is not running. Start it and try again.",
  MODEL_MISSING: "The Qwen model is not downloaded.",
  MODEL_TIMEOUT: "The model took too long. Please try again.",
  RULES_NOT_LOADED: "The official rules are not loaded yet.",
  WRONG_INPUT: "Please check your answers, especially the dates.",
};

export default function ReportPage() {
  const router = useRouter();
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const answers = Object.fromEntries(new FormData(event.currentTarget));
    setWorking(true);
    setError("");
    try {
      const reply = await fetch("/api/cases", {
        method: "POST",
        body: JSON.stringify({
          ...answers,
          occurred_on: answers.occurred_on || null,
          reported_on: answers.reported_on || null,
        }),
      });
      const result = await reply.json();
      if (reply.ok) return router.push(`/cases/${result.id}`);
      setError(MESSAGES[result.code] ?? "Something went wrong. Please try again.");
    } catch {
      setError("The website did not answer. Please try again.");
    }
    setWorking(false);
  }

  return (
    <>
      <h1>Tell us what happened</h1>
      <p>
        The agent finds the official rules, works out your deadline and drafts a
        complaint letter. Do not type a PIN, OTP, password or card number.
      </p>
      <form onSubmit={send}>
        <label htmlFor="what">What happened?</label>
        <textarea id="what" name="what_happened" rows={6} minLength={10} maxLength={3000} required />
        <label htmlFor="bank">Name of your bank</label>
        <input id="bank" name="bank" maxLength={80} />
        <label htmlFor="type">What kind of company is it?</label>
        <select id="type" name="bank_type" defaultValue="unsure">
          <option value="unsure">I am not sure</option>
          <option value="bank">Bank</option>
          <option value="microfinance_bank">Microfinance bank</option>
          <option value="emi">E-money company</option>
        </select>
        <label htmlFor="occurred">When was the money taken?</label>
        <input id="occurred" name="occurred_on" type="date" />
        <label htmlFor="reported">When did you report it? Leave empty if you have not.</label>
        <input id="reported" name="reported_on" type="date" />
        <label htmlFor="language">Language of the explanation</label>
        <select id="language" name="language">
          <option value="en">English</option>
          <option value="ur">اردو</option>
        </select>
        <button disabled={working}>{working ? "The agent is working…" : "Start the agent"}</button>
      </form>
      <p role="status">{working && "This usually takes about a minute. Keep this page open."}</p>
      {error && <p role="alert">{error}</p>}
    </>
  );
}
