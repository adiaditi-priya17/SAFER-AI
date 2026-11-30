import { AlertCircle, ArrowRight } from "lucide-react";
import { useMemo, useState } from "react";
import {
  countries,
  currencies,
  paymentPurposes,
  settlementRails,
} from "../../data/paymentOptions";
import Button from "../common/Button";

function PaymentForm({ initialValues, onSubmit }) {
  const [formData, setFormData] = useState(initialValues);
  const [errors, setErrors] = useState({});

  const selectedCountry = useMemo(
    () =>
      countries.find((country) => country.code === formData.recipientCountry),
    [formData.recipientCountry],
  );

  function handleChange(event) {
    const { name, value, type, checked } = event.target;

    const nextValue = type === "checkbox" ? checked : value;

    setFormData((current) => ({
      ...current,
      [name]: nextValue,
      ...(name === "recipientCountry" && selectedCountry
        ? { destinationCurrency: selectedCountry.currency }
        : {}),
    }));

    if (errors[name]) {
      setErrors((current) => ({
        ...current,
        [name]: "",
      }));
    }
  }

  function handleCountryChange(event) {
    const countryCode = event.target.value;
    const country = countries.find((item) => item.code === countryCode);

    setFormData((current) => ({
      ...current,
      recipientCountry: countryCode,
      destinationCurrency:
        country?.currency || current.destinationCurrency,
    }));

    setErrors((current) => ({
      ...current,
      recipientCountry: "",
    }));
  }

  function validateForm() {
    const nextErrors = {};

    if (!formData.sender.trim()) {
      nextErrors.sender = "Sender name is required.";
    }

    if (!formData.recipient.trim()) {
      nextErrors.recipient = "Recipient name is required.";
    }

    if (!formData.recipientCountry) {
      nextErrors.recipientCountry = "Select a recipient country.";
    }

    if (!formData.recipientWallet.trim()) {
      nextErrors.recipientWallet =
        "Recipient wallet or account is required.";
    } else if (formData.recipientWallet.trim().length < 6) {
      nextErrors.recipientWallet =
        "Enter at least 6 characters for the wallet or account.";
    }

    if (!formData.amount) {
      nextErrors.amount = "Payment amount is required.";
    } else if (Number(formData.amount) <= 0) {
      nextErrors.amount = "Payment amount must be greater than zero.";
    } else if (Number(formData.amount) > 100000) {
      nextErrors.amount =
        "Demo payments cannot exceed 100,000 units.";
    }

    if (!formData.sourceCurrency) {
      nextErrors.sourceCurrency = "Select a source currency.";
    }

    if (!formData.destinationCurrency) {
      nextErrors.destinationCurrency =
        "Select a destination currency.";
    }

    if (!formData.paymentPurpose) {
      nextErrors.paymentPurpose = "Select a payment purpose.";
    }

    setErrors(nextErrors);

    return Object.keys(nextErrors).length === 0;
  }

  function handleSubmit(event) {
    event.preventDefault();

    if (!validateForm()) {
      return;
    }

    onSubmit({
      ...formData,
      amount: Number(formData.amount),
    });
  }

  const inputClass = (field) =>
    `mt-2 w-full rounded-xl border bg-white px-3.5 py-3 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:ring-4 ${
      errors[field]
        ? "border-red-300 focus:border-red-500 focus:ring-red-100"
        : "border-slate-200 focus:border-blue-500 focus:ring-blue-100"
    }`;

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="rounded-2xl border border-slate-200 bg-white shadow-sm"
    >
      <div className="border-b border-slate-100 px-5 py-5 sm:px-6">
        <h2 className="text-lg font-bold text-slate-950">
          Payment information
        </h2>

        <p className="mt-1 text-sm text-slate-500">
          Enter the sender, recipient, amount, and settlement preferences.
        </p>
      </div>

      <div className="space-y-7 p-5 sm:p-6">
        <section>
          <h3 className="text-sm font-bold text-slate-900">
            Sender and recipient
          </h3>

          <div className="mt-4 grid gap-5 md:grid-cols-2">
            <FormField
              label="Sender"
              required
              error={errors.sender}
            >
              <input
                name="sender"
                value={formData.sender}
                onChange={handleChange}
                placeholder="Enter sender name"
                className={inputClass("sender")}
              />
            </FormField>

            <FormField
              label="Recipient"
              required
              error={errors.recipient}
            >
              <input
                name="recipient"
                value={formData.recipient}
                onChange={handleChange}
                placeholder="Enter recipient name"
                className={inputClass("recipient")}
              />
            </FormField>

            <FormField
              label="Recipient country"
              required
              error={errors.recipientCountry}
            >
              <select
                name="recipientCountry"
                value={formData.recipientCountry}
                onChange={handleCountryChange}
                className={inputClass("recipientCountry")}
              >
                <option value="">Select country</option>

                {countries.map((country) => (
                  <option key={country.code} value={country.code}>
                    {country.name}
                  </option>
                ))}
              </select>
            </FormField>

            <FormField
              label="Recipient wallet or account"
              required
              error={errors.recipientWallet}
            >
              <input
                name="recipientWallet"
                value={formData.recipientWallet}
                onChange={handleChange}
                placeholder="Wallet address or bank account"
                className={inputClass("recipientWallet")}
              />
            </FormField>
          </div>

          <label className="mt-5 flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <input
              type="checkbox"
              name="isNewRecipient"
              checked={formData.isNewRecipient}
              onChange={handleChange}
              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-blue-600"
            />

            <span>
              <span className="block text-sm font-semibold text-slate-800">
                This is a new recipient
              </span>

              <span className="mt-1 block text-xs leading-5 text-slate-500">
                New recipients receive a higher simulated risk score and may
                require additional verification.
              </span>
            </span>
          </label>
        </section>

        <div className="border-t border-slate-100" />

        <section>
          <h3 className="text-sm font-bold text-slate-900">
            Payment amount
          </h3>

          <div className="mt-4 grid gap-5 md:grid-cols-3">
            <FormField
              label="Amount"
              required
              error={errors.amount}
            >
              <input
                type="number"
                min="0"
                step="0.01"
                name="amount"
                value={formData.amount}
                onChange={handleChange}
                placeholder="0.00"
                className={inputClass("amount")}
              />
            </FormField>

            <FormField
              label="Source currency"
              required
              error={errors.sourceCurrency}
            >
              <select
                name="sourceCurrency"
                value={formData.sourceCurrency}
                onChange={handleChange}
                className={inputClass("sourceCurrency")}
              >
                {currencies.map((currency) => (
                  <option key={currency} value={currency}>
                    {currency}
                  </option>
                ))}
              </select>
            </FormField>

            <FormField
              label="Destination currency"
              required
              error={errors.destinationCurrency}
            >
              <select
                name="destinationCurrency"
                value={formData.destinationCurrency}
                onChange={handleChange}
                className={inputClass("destinationCurrency")}
              >
                {currencies.map((currency) => (
                  <option key={currency} value={currency}>
                    {currency}
                  </option>
                ))}
              </select>
            </FormField>
          </div>
        </section>

        <div className="border-t border-slate-100" />

        <section>
          <h3 className="text-sm font-bold text-slate-900">
            Routing details
          </h3>

          <div className="mt-4 grid gap-5 md:grid-cols-2">
            <FormField
              label="Payment purpose"
              required
              error={errors.paymentPurpose}
            >
              <select
                name="paymentPurpose"
                value={formData.paymentPurpose}
                onChange={handleChange}
                className={inputClass("paymentPurpose")}
              >
                <option value="">Select payment purpose</option>

                {paymentPurposes.map((purpose) => (
                  <option key={purpose} value={purpose}>
                    {purpose}
                  </option>
                ))}
              </select>
            </FormField>

            <FormField label="Preferred settlement rail">
              <select
                name="preferredRail"
                value={formData.preferredRail}
                onChange={handleChange}
                className={inputClass("preferredRail")}
              >
                {settlementRails.map((rail) => (
                  <option key={rail.value} value={rail.value}>
                    {rail.label}
                  </option>
                ))}
              </select>
            </FormField>

            <div className="md:col-span-2">
              <FormField label="Notes">
                <textarea
                  name="notes"
                  value={formData.notes}
                  onChange={handleChange}
                  rows="4"
                  maxLength="500"
                  placeholder="Add payment instructions or supporting details"
                  className={`${inputClass("notes")} resize-none`}
                />

                <p className="mt-1 text-right text-xs text-slate-400">
                  {formData.notes.length}/500
                </p>
              </FormField>
            </div>
          </div>
        </section>

        <div className="rounded-xl border border-blue-100 bg-blue-50 p-4">
          <div className="flex gap-3">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-blue-600" />

            <div>
              <p className="text-sm font-bold text-blue-900">
                Simulated payment workflow
              </p>

              <p className="mt-1 text-xs leading-5 text-blue-700">
                No real funds will be transferred. Risk scoring, exchange
                rates, fees, and settlement recommendations are generated
                locally for demonstration purposes.
              </p>
            </div>
          </div>
        </div>
      </div>

      <div className="flex justify-end border-t border-slate-100 px-5 py-4 sm:px-6">
        <Button type="submit" icon={ArrowRight}>
          Validate and review
        </Button>
      </div>
    </form>
  );
}

function FormField({ label, required, error, children }) {
  return (
    <label className="block">
      <span className="text-sm font-semibold text-slate-700">
        {label}

        {required && <span className="ml-1 text-red-500">*</span>}
      </span>

      {children}

      {error && (
        <span className="mt-1.5 flex items-center gap-1 text-xs font-medium text-red-600">
          <AlertCircle className="h-3.5 w-3.5" />
          {error}
        </span>
      )}
    </label>
  );
}

export default PaymentForm;