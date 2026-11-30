import { Construction } from "lucide-react";

function PagePlaceholder({ title, description }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white px-6 py-16 text-center shadow-sm">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
        <Construction className="h-7 w-7" />
      </div>

      <h2 className="mt-5 text-xl font-bold text-slate-900">{title}</h2>

      <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-slate-500">
        {description}
      </p>

      <div className="mx-auto mt-6 inline-flex items-center rounded-full border border-blue-100 bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
        Included in the next frontend milestone
      </div>
    </div>
  );
}

export default PagePlaceholder;