export type Health = {
  api: "up";
  ollama: "up" | "down";
  model: string;
  model_ready: boolean;
};

export type SentEmail = {
  status: "sent" | "unsure";
  to: string;
  at: string;
  letter: string;
};

export type Reply = {
  id: string;
  kind: string;
  quote: string;
  text: string;
  received_on: string;
  draft: string | null;
  draft_to: string | null;
  trace: { tool: string; detail: string }[];
  sent: SentEmail | null;
};

export type DaySummary = {
  day: string;
  cases: {
    case_id: string;
    bank: string;
    status: string;
    new_today: boolean;
    until: string | null;
    days_left: number | null;
    next_step: string;
    draft_waiting: boolean;
  }[];
};

export type Case = {
  report: { bank: string; reported_on: string | null; language: "en" | "ur" };
  claims: {
    text: string;
    title: string;
    quote: string;
    source: string;
    section: string;
    url: string;
    limits: string[];
  }[];
  no_rule: string | null;
  contact: string;
  dates: { bank_answers_by?: string; mohtasib_by?: string };
  missing: string[];
  next_step: string;
  letter: string | null;
  trace: { tool: string; detail: string }[];
  email_to: string;
  email: SentEmail | null;
  replies: Reply[];
  complaint_number: string | null;
  whatsapp: string;
};
