export function SiteFooter() {
  return (
    <footer className="border-t border-border/70">
      <div className="mx-auto flex max-w-5xl flex-col gap-1 px-5 py-6 text-[13px] text-muted-foreground sm:flex-row sm:justify-between sm:px-8">
        <p>Evidence: MedEvidence (Zhang et al., ICLR 2026), 329 studies from Cochrane reviews.</p>
        <p>Decision support for reviewers. Not medical advice.</p>
      </div>
    </footer>
  );
}
