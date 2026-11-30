import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import NewPayment from "./pages/NewPayment";
import NotFound from "./pages/NotFound";
import PaymentReview from "./pages/PaymentReview";
import PaymentStatus from "./pages/PaymentStatus";
import PlaceholderPage from "./pages/PlaceholderPage";
import Transactions from "./pages/Transactions";
import TransactionDetails from "./pages/TransactionDetails";
import Recipients from "./pages/Recipients";
import Wallet from "./pages/Wallet";
import RiskReview from "./pages/RiskReview";

function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/dashboard" replace />} />

      <Route path="/login" element={<Login />} />

      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<Dashboard />} />

        <Route
          path="/register"
          element={
            <PlaceholderPage
              title="Create Account"
              description="Registration and secure onboarding will be added in a later milestone."
            />
          }
        />

        <Route path="/payments/new" element={<NewPayment />} />

        <Route
          path="/payments/review"
          element={<PaymentReview />}
        />

        <Route
          path="/payments/status/:id"
          element={<PaymentStatus />}
        />

<Route
  path="/transactions"
  element={<Transactions />}
/>

<Route
  path="/transactions/:id"
  element={<TransactionDetails />}
/>

<Route
  path="/recipients"
  element={<Recipients />}
/>
<Route
    path="/wallet"
    element={<Wallet />}
/>

<Route
  path="/risk-review"
  element={<RiskReview />}
/>

        <Route
          path="/settings"
          element={
            <PlaceholderPage
              title="Settings"
              description="Manage profile, security, notifications, and preferences."
            />
          }
        />
      </Route>

      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}

export default App;