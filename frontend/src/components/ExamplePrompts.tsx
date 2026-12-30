const EXAMPLES = [
  "What is the expense ratio of HDFC Flexi Cap Fund?",
  "What is the lock-in period for HDFC ELSS Tax Saver Fund?",
  "What is the minimum SIP amount for HDFC Small Cap Fund?",
];

type ExamplePromptsProps = {
  onSelect: (question: string) => void;
};

export function ExamplePrompts({ onSelect }: ExamplePromptsProps) {
  return (
    <div className="mx-auto flex max-w-2xl flex-col items-center px-4 py-10 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500/20 to-sky-500/20 text-indigo-300 ring-1 ring-indigo-400/20">
        <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="1.8">
          <path strokeLinecap="round" strokeLinejoin="round" d="M8 10h8m-8 4h5m7-2a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
        </svg>
      </div>
      <h2 className="text-lg font-semibold text-white">Ask about the covered HDFC funds</h2>
      <p className="mt-2 max-w-md text-sm leading-6 text-slate-400">
        Get factual answers about expense ratio, exit load, SIP minimums, lock-in, riskometer, benchmark, returns, and scheme documents.
      </p>
      <div className="mt-6 grid w-full gap-2">
        {EXAMPLES.map((question) => (
          <button
            key={question}
            type="button"
            onClick={() => onSelect(question)}
            className="rounded-xl border border-white/10 bg-white/[0.03] px-4 py-3 text-left text-sm text-slate-200 transition hover:border-indigo-400/30 hover:bg-indigo-500/10 hover:text-white"
          >
            {question}
          </button>
        ))}
      </div>
    </div>
  );
}
