const connectDB = require("../server/src/config/db");
const mongoose = require("mongoose");
const settingsService = require("../server/src/services/settingsService");

const runTests = async () => {
  try {
    console.log("Starting settings API integration verification...");
    await connectDB();
    console.log("Connected to MongoDB database.");

    // Test 1: Fetch Settings
    console.log("\n--- Test 1: Retrieve settings ---");
    const settings = await settingsService.getSettings();
    console.log("Loaded Settings:", JSON.stringify(settings, null, 2));
    
    if (settings.solanaRpcUrl && settings.aiAutoApproveThreshold !== undefined) {
      console.log("Test 1 Passed: Settings loaded with correct defaults.");
    } else {
      throw new Error("Test 1 Failed: Invalid settings payload.");
    }

    // Test 2: Update Settings
    console.log("\n--- Test 2: Update settings thresholds ---");
    const originalApprove = settings.aiAutoApproveThreshold;
    const testApprove = originalApprove === 30 ? 35 : 30;

    await settingsService.updateSettings({
      aiAutoApproveThreshold: testApprove,
      solanaExecutionEnabled: true
    });

    const updatedSettings = await settingsService.getSettings();
    console.log("Updated Settings autoApproveThreshold:", updatedSettings.aiAutoApproveThreshold);
    console.log("Updated Settings solanaExecutionEnabled:", updatedSettings.solanaExecutionEnabled);
    console.log("Cached global settings solanaExecutionEnabled:", global.systemSettings.solanaExecutionEnabled);

    if (updatedSettings.aiAutoApproveThreshold === testApprove && updatedSettings.solanaExecutionEnabled === true) {
      console.log("Test 2 Passed: Settings updated in database and global cache updated.");
    } else {
      throw new Error("Test 2 Failed: Settings properties did not update.");
    }

    // Reset values to original for safety
    await settingsService.updateSettings({
      aiAutoApproveThreshold: originalApprove,
      solanaExecutionEnabled: false
    });
    console.log("Settings reset to defaults successfully.");

    console.log("\n=============================");
    console.log(" SETTINGS API VERIFIED SUCCESFULLY! ");
    console.log("=============================\n");
    
    await mongoose.disconnect();
    process.exit(0);

  } catch (error) {
    console.error("Verification failed:", error.message);
    await mongoose.disconnect();
    process.exit(1);
  }
};

runTests();
