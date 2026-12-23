import { cn } from 'cn';

/** The product's icon and name. The tab title and icon are in index.html. */
export function Brand({ className }: { className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-2 font-semibold', className)}>
      <img src="/favicon.svg" alt="" className="size-6" />
      Askboard
    </span>
  );
}
