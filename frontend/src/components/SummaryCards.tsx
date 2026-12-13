interface SummaryCard {
  label: string;
  value: string | number;
  hint?: string;
  tone?: string;
}

export default function SummaryCards({ cards }: { cards: SummaryCard[] }) {
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
      {cards.map((card) => (
        <div key={card.label} className={"card p-4 " + (card.tone || "")}>
          <div className="text-xs text-slate-500">{card.label}</div>
          <div className="text-xl font-bold text-slate-900 mt-1">{card.value}</div>
          {card.hint && <div className="text-[11px] text-slate-400 mt-0.5">{card.hint}</div>}
        </div>
      ))}
    </div>
  );
}
