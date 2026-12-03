/** A page's heading and the one sentence under it. */
export function PageHeader({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <header className="page-head">
      <h1>{title}</h1>
      {children && <p className="lead">{children}</p>}
    </header>
  );
}
