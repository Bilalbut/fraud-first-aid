export type Health = {
  api: "up";
  ollama: "up" | "down";
  model: string;
  model_ready: boolean;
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
  email: { status: "sent" | "unsure"; to: string; at: string; letter: string } | null;
  whatsapp: string;
};
