import { ArrowDown, Circle } from 'lucide-react';
// Highlights a step only when a live round is supplied; saved artifacts have none.
export default function PipelineVisualization({ currentRound = null }) {
  const steps = [
    { id: 1, label: 'Global Model', highlight: false },
    { id: 2, label: 'Distribute Model', highlight: currentRound },
    { id: 3, label: 'Local Training', highlight: false },
    { id: 4, label: 'Local Model Updates', highlight: false },
    { id: 5, label: 'Adaptive Aggregation', highlight: false },
    { id: 6, label: 'Updated Global Model', highlight: false },
  ];

  const activeStep = currentRound ? 2 : -1;

  return (
    <div className="flex flex-col items-center gap-1 py-2">
      {steps.map((step, index) => (
        <div key={step.id} className="flex w-full flex-col items-center">
          <div
            className={`flex w-full max-w-xs items-center gap-3 rounded-lg border px-4 py-3 transition-colors ${
              index === activeStep
                ? 'border-accent bg-accent/10'
                : 'border-surface-border bg-surface-raised'
            }`}
          >
            <Circle
              size={8}
              className={index === activeStep ? 'fill-accent text-accent' : 'fill-gray-600 text-gray-600'}
            />
            <div className="flex-1">
              <p className={`text-sm font-medium ${index === activeStep ? 'text-accent' : 'text-gray-300'}`}>
                {step.label}
              </p>
              {index === activeStep && (
                <p className="text-xs text-accent/70">Round {currentRound} — Active</p>
              )}
            </div>
          </div>
          {index < steps.length - 1 && (
            <ArrowDown size={16} className="my-1 text-surface-border" />
          )}
        </div>
      ))}
    </div>
  );
}
