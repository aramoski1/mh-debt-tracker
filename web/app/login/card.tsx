export function AccountCard({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen place-items-center bg-paper px-4">
      <div className="w-full max-w-sm rounded-md border border-line bg-panel">
        <div className="flex items-center gap-3 border-b border-line px-5 py-4">
          <span className="grid h-8 w-8 place-items-center rounded-sm bg-inverse text-xs font-medium text-on-inverse">CC</span>
          <div>
            <p className="text-xs text-muted">Cooper Cardinal</p>
            <h1 className="text-base font-medium">Debt desk</h1>
          </div>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}
