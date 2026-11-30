function ReviewQueue({ queue }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">

      <h2 className="text-lg font-bold">
        Review Queue
      </h2>

      <div className="mt-6 space-y-5">

        <QueueItem
          title="Pending Reviews"
          value={queue.pending}
        />

        <QueueItem
          title="Completed Reviews"
          value={queue.completed}
        />

        <QueueItem
          title="Average Risk Score"
          value={`${queue.averageRisk}/100`}
        />

      </div>

    </div>
  );
}

function QueueItem({ title, value }) {
  return (
    <div className="flex items-center justify-between">

      <span className="text-slate-600">
        {title}
      </span>

      <span className="font-bold">
        {value}
      </span>

    </div>
  );
}

export default ReviewQueue;