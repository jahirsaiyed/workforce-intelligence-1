"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Section, StatusBadge } from "@/components/ui";

export default function Governance() {
  const [bias, setBias] = useState<any>(null);
  const [notice, setNotice] = useState<any>(null);
  const [privacy, setPrivacy] = useState<any>(null);
  const [consents, setConsents] = useState<any>(null);
  useEffect(() => {
    api.biasAudit().then(setBias).catch(() => {});
    api.candidateNotice().then(setNotice).catch(() => {});
    api.privacyPolicy().then(setPrivacy).catch(() => {});
    api.consents().then(setConsents).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Governance & Responsible AI</h1>
      <p className="text-slate-400 text-sm">NYC Local Law 144 bias audits, EU AI Act transparency, model cards, human oversight.</p>

      <Section title="Bias / Adverse-Impact Audit — Four-Fifths Rule">
        {bias && (
          <>
            <div className="mb-3">
              {bias.passes_four_fifths
                ? <StatusBadge status="success" />
                : <StatusBadge status="failed" />}
              <span className="ml-2 text-sm text-slate-400">{bias.rule}</span>
            </div>
            <table className="w-full text-sm">
              <thead className="text-slate-400 text-xs text-left">
                <tr><th className="py-1">Group</th><th>N</th><th>Selected</th><th>Rate</th><th>Impact ratio</th></tr>
              </thead>
              <tbody>
                {Object.entries(bias.groups || {}).map(([g, v]: any) => (
                  <tr key={g} className="border-t border-edge/40">
                    <td className="py-1">{g}</td>
                    <td>{v.n}</td>
                    <td>{v.selected}</td>
                    <td>{v.selection_rate}</td>
                    <td className={bias.impact_ratios[g] < 0.8 ? "text-bad" : "text-good"}>{bias.impact_ratios[g]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="text-xs text-slate-500 mt-2">{bias.note}</div>
          </>
        )}
      </Section>

      <Section title="Candidate Transparency Notice (LL144)">
        {notice && (
          <div className="text-sm space-y-1">
            <div><b>What it evaluates:</b> {notice.what_it_evaluates}</div>
            <div><b>Data collected:</b> {notice.data_collected}</div>
            <div><b>Retention:</b> {notice.data_retention}</div>
            <div><b>Alternative process:</b> {notice.alternative_process}</div>
            <div><b>Human oversight:</b> {notice.human_oversight}</div>
          </div>
        )}
      </Section>

      <Section title="Privacy & Data Governance (NFR-05, AC-09)">
        {privacy && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-2 text-sm">
            {Object.entries(privacy).map(([k, v]: any) => (
              <div key={k} className="border-b border-edge/40 py-1">
                <span className="text-slate-400 capitalize">{k.replace(/_/g, " ")}: </span>
                <span className="text-slate-200">{v}</span>
              </div>
            ))}
          </div>
        )}
        <div className="text-xs text-slate-400 mt-4 mb-1">Data-access consent registry (employee-communication sources)</div>
        {consents && Object.keys(consents).length > 0 ? (
          <div className="space-y-1">
            {Object.entries(consents).map(([src, rec]: any) => (
              <div key={src} className="flex items-center justify-between text-sm border-b border-edge/40 py-1">
                <span>{src}</span>
                <span className="text-xs text-slate-500">{rec.approver} · {rec.scope}</span>
                <StatusBadge status={rec.approved ? "success" : "failed"} />
              </div>
            ))}
          </div>
        ) : (
          <div className="text-xs text-slate-500">No consents recorded yet — activity sources (email/Teams/Slack/Jira/
            ServiceNow/Monday) are blocked from ingestion until approved.</div>
        )}
      </Section>
    </div>
  );
}
