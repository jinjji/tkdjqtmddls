export default function SiteHeader({ note }: { note: string }) {
  return (
    <header className="border-b bg-white px-5 py-3">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
        <h1 className="text-lg font-bold">공공주택 사업승인 이력</h1>
      </div>
      <p className="mt-1 text-sm text-slate-600">{note}</p>
    </header>
  );
}
