export function Loading({ what }: { what: string }) {
  return (
    <div className="state" role="status">
      Loading {what}…
    </div>
  );
}
export function ErrorBox({ error, retry }: { error: string; retry?: () => void }) {
  return (
    <div className="state error" role="alert">
      <p style={{ margin: 0 }}>{error}</p>
      {retry && (
        <button className="quiet" onClick={retry} style={{ marginTop: "0.5rem" }}>
          Try again
        </button>
      )}
    </div>
  );
}
export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="state">{children}</div>;
}
