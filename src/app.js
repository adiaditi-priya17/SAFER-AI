
const express = require("express");
const path = require("path");
const cors = require("cors");
const helmet = require("helmet");
const morgan = require("morgan");
const transactionRoutes = require("./routes/transactionRoutes");
const solanaRoutes = require("./routes/solanaRoutes");
const aiRoutes = require("./routes/aiRoutes");
const paymentRoutes = require("./routes/paymentRoutes");
const dodoRoutes = require("./routes/dodoRoutes");
const authRoutes = require("./routes/authRoutes");
const dashboardRoutes = require("./routes/dashboardRoutes");
const walletRoutes = require("./routes/walletRoutes");
const app = express();

/*
|--------------------------------------------------------------------------
| Global Middleware
|--------------------------------------------------------------------------
*/

app.use(helmet());

app.use(cors());

app.use(express.json());

app.use(
  express.urlencoded({
    extended: true,
  })
);

app.use(morgan("dev"));

/*
|--------------------------------------------------------------------------
| Root
|--------------------------------------------------------------------------
*/

app.get("/api/info", (req, res) => {
  res.status(200).json({
    success: true,
    application: "SAFER-AI Backend",
    version: "1.0.0",
    environment: process.env.NODE_ENV,
    blockchain: "Solana Devnet",
    status: "Running",
    message: "Welcome to SAFER-AI Backend API",
  });
});

app.get("/api", (req, res) => {
  res.status(200).json({
    success: true,
    message: "SAFER-AI API is operational.",
  });
});

/*
|--------------------------------------------------------------------------
| Solana APIs
|--------------------------------------------------------------------------
*/

app.use("/api/solana", solanaRoutes);
app.use("/api/transactions", transactionRoutes);
app.use("/api/payments", paymentRoutes);
app.use("/api/dodo", dodoRoutes);
app.use("/api/auth", authRoutes);
app.use("/api/dashboard", dashboardRoutes);
app.use("/api/wallets", walletRoutes);
/*
|--------------------------------------------------------------------------
| 404
|--------------------------------------------------------------------------
*/
app.use("/api/ai", aiRoutes);

// Serve Vite compiled static production client assets
const distPath = path.join(__dirname, "../../client/dist");
app.use(express.static(distPath));

// Fallback for single-page React router navigation (non-API GET requests)
app.use((req, res, next) => {
  if (req.method === "GET" && !req.path.startsWith("/api")) {
    return res.sendFile(path.join(distPath, "index.html"));
  }
  next();
});

// JSON API 404 handler for unmatched api routes
app.use("/api", (req, res) => {
  res.status(404).json({
    success: false,
    message: "API endpoint not found",
    errors: null,
  });
});

app.use((req, res) => {
  res.status(404).json({
    success: false,
    message: "Route not found",
    errors: null,
  });
});

/*
|--------------------------------------------------------------------------
| Global Error Handler
|--------------------------------------------------------------------------
*/

app.use((err, req, res, next) => {
  console.error(err);

  res.status(err.status || 500).json({
    success: false,
    message: err.message || "Internal Server Error",
    errors: null,
  });
});

module.exports = app;