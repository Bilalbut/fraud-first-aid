"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

const MESSAGES: Record<string, string> = {
  BLANKS_LEFT: "Fill in or delete the parts in [brackets] first.",
  SECRET_FOUND: "The letter seems to contain a PIN, code or card number. Remove it first.",
  ALREADY_SENT: "This letter was already sent.",
  INBOX_OFF: "The fake bank inbox is not running. Nothing was sent.",
  WRONG_INPUT: "Check your email address and the letter. Nothing was sent.",
  WRONG_RECIPIENT: "This address is not allowed. Nothing was sent.",
};
const UNSURE = "We don't know if the email arrived. Reload this page before you try again.";

type Props = {
  id: string;
  title: string;
  to: string;
  letter: string;
  whatsapp?: string;
  replyId?: string; // set when this answers a bank's reply
};

export default function SendBox({ id, title, to, letter, whatsapp, replyId }: Props) {
  const router = useRouter();
  const [text, setText] = useState(letter);
  const [replyTo, setReplyTo] = useState("");
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function ask() {
    setError("");
    setAsking(true);
  }

  async function send() {
    setBusy(true);
    setError("");
    try {
      const reply = await fetch(`/api/cases/${id}/send`, {
        method: "POST",
        body: JSON.stringify({ to, reply_to: replyTo, letter: text, reply_id: replyId }),
      });
      if (reply.ok) router.refresh();
      else setError(MESSAGES[(await reply.json()).code] ?? UNSURE);
    } catch {
      setError(UNSURE);
    }
    setBusy(false);
    setAsking(false);
  }

  return (
    <>
      <h2>{title}</h2>
      <p>Check it and change what you need. Nothing is sent until you say yes.</p>
      <textarea
        aria-label={title}
        rows={22}
        value={text}
        readOnly={asking}
        onChange={(event) => setText(event.target.value)}
      />
      <label htmlFor="reply">Your email address, for the bank&apos;s reply</label>
      <input
        id="reply"
        type="email"
        value={replyTo}
        readOnly={asking}
        onChange={(event) => setReplyTo(event.target.value)}
      />
      {!asking && <button onClick={ask}>Email this letter</button>}
      {asking && (
        <div role="group" aria-label="Confirm sending">
          <p>
            <strong>Send exactly the letter above?</strong>
            <br />
            To: {to} (test inbox on this computer)
            <br />
            Replies go to: {replyTo || "no address yet"}
          </p>
          <button disabled={busy} onClick={send}>
            {busy ? "Sending…" : "Yes, send it"}
          </button>
          <button className="quiet" disabled={busy} onClick={() => setAsking(false)}>
            No, go back
          </button>
        </div>
      )}
      {error && <p role="alert">{error}</p>}

      {whatsapp && (
        <>
          <h2>WhatsApp</h2>
          <p>
            This opens WhatsApp with a short message. Choose your bank&apos;s official
            chat and press Send yourself. Never send a PIN or OTP.
          </p>
          <a className="whatsapp" href={whatsapp} target="_blank" rel="noreferrer">
            Open WhatsApp with my message
          </a>
        </>
      )}
    </>
  );
}
