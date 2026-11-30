import { useState } from "react";

function RecipientForm({
  onSave,
  onCancel,
}) {
  const [form, setForm] = useState({
    name: "",
    country: "",
    wallet: "",
    email: "",
    bankName: "",
    preferredCurrency: "USD",
  });

  function updateField(
    field,
    value
  ) {
    setForm((previous) => ({
      ...previous,
      [field]: value,
    }));
  }

  function submit(e) {
    e.preventDefault();

    if (
      !form.name ||
      !form.country ||
      !form.wallet ||
      !form.email
    ) {
      alert(
        "Please fill all required fields."
      );
      return;
    }

    if (
      !form.email.includes("@")
    ) {
      alert("Invalid email.");
      return;
    }

    onSave({
      id:
        "REC-" +
        Date.now(),

      ...form,

      trustLevel:
        "Trusted",

      totalPayments: 0,

      lastPayment: "-",
    });
  }

  return (
    <div className="rounded-2xl border bg-white p-6 shadow-sm">

      <h2 className="mb-6 text-xl font-bold">
        Add Recipient
      </h2>

      <form
        onSubmit={submit}
        className="grid gap-4 md:grid-cols-2"
      >

        <Input
          label="Recipient Name"
          value={form.name}
          onChange={(v) =>
            updateField(
              "name",
              v
            )
          }
        />

        <Input
          label="Country"
          value={form.country}
          onChange={(v) =>
            updateField(
              "country",
              v
            )
          }
        />

        <Input
          label="Wallet / Account"
          value={form.wallet}
          onChange={(v) =>
            updateField(
              "wallet",
              v
            )
          }
        />

        <Input
          label="Email"
          value={form.email}
          onChange={(v) =>
            updateField(
              "email",
              v
            )
          }
        />

        <Input
          label="Bank Name"
          value={form.bankName}
          onChange={(v) =>
            updateField(
              "bankName",
              v
            )
          }
        />

        <div>

          <label className="mb-2 block text-sm font-semibold">

            Preferred Currency

          </label>

          <select
            value={
              form.preferredCurrency
            }
            onChange={(e) =>
              updateField(
                "preferredCurrency",
                e.target.value
              )
            }
            className="w-full rounded-xl border p-3"
          >
            <option>
              USD
            </option>

            <option>
              EUR
            </option>

            <option>
              GBP
            </option>

            <option>
              INR
            </option>

          </select>

        </div>

        <div className="md:col-span-2 mt-4 flex gap-3">

          <button
            type="submit"
            className="rounded-xl bg-blue-600 px-5 py-3 font-semibold text-white"
          >
            Save Recipient
          </button>

          <button
            type="button"
            onClick={onCancel}
            className="rounded-xl border px-5 py-3"
          >
            Cancel
          </button>

        </div>

      </form>

    </div>
  );
}

function Input({
  label,
  value,
  onChange,
}) {
  return (
    <div>

      <label className="mb-2 block text-sm font-semibold">
        {label}
      </label>

      <input
        value={value}
        onChange={(e) =>
          onChange(
            e.target.value
          )
        }
        className="w-full rounded-xl border p-3 outline-none focus:border-blue-500"
      />

    </div>
  );
}

export default RecipientForm;