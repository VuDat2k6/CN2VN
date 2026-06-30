import { ReactNode } from "react";

export function PageHeader({
  title,
  eyebrow,
  actions,
}: {
  title: string;
  eyebrow?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-col gap-3 border-b pb-4 md:flex-row md:items-end md:justify-between">
      <div>
        {eyebrow ? <div className="mb-1 text-xs font-medium uppercase text-muted-foreground">{eyebrow}</div> : null}
        <h1 className="text-2xl font-semibold tracking-normal">{title}</h1>
      </div>
      {actions ? <div className="flex flex-wrap gap-2">{actions}</div> : null}
    </div>
  );
}
