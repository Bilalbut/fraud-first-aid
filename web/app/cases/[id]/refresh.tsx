"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/** Looks for a new bank reply every few seconds. Text being edited is kept. */
export default function Refresh() {
  const router = useRouter();
  useEffect(() => {
    const timer = setInterval(() => router.refresh(), 5000);
    return () => clearInterval(timer);
  }, [router]);
  return null;
}
