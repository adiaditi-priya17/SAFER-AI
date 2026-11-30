import RecipientCard from "./RecipientCard";

function RecipientList({
  recipients,
  onDelete,
}) {
  if (!recipients.length) {
    return (
      <div className="rounded-2xl border border-dashed bg-white p-16 text-center">

        <h2 className="text-xl font-bold">
          No Recipients Yet
        </h2>

        <p className="mt-2 text-slate-500">
          Add your first recipient to
          speed up future payments.
        </p>

      </div>
    );
  }

  return (
    <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">

      {recipients.map((recipient) => (
        <RecipientCard
          key={recipient.id}
          recipient={recipient}
          onDelete={onDelete}
        />
      ))}

    </div>
  );
}

export default RecipientList;