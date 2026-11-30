function Section({
  title,
  subtitle,
  children,
}) {
  return (
    <div className="space-y-4">

      <div>

        <h2 className="text-xl font-bold text-slate-900">
          {title}
        </h2>

        {subtitle && (
          <p className="text-sm text-slate-500">
            {subtitle}
          </p>
        )}

      </div>

      {children}

    </div>
  );
}

export default Section;