function DashboardGreeting() {

  const hour = new Date().getHours();

  let greeting = "Good Evening";

  if (hour < 12)
    greeting = "Good Morning";

  else if (hour < 17)
    greeting = "Good Afternoon";

  return (
    <div>

      <h1 className="text-3xl font-bold text-slate-900">
        {greeting},
      </h1>

      <p className="mt-2 text-slate-500">
        Welcome back to SAFER-AI.
      </p>

    </div>
  );
}

export default DashboardGreeting;