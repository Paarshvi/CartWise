const basketRoutes = require("./routes/basketRoutes");
const express = require("express");
const cors = require("cors");

const productRoutes = require("./routes/productRoutes");
const mlRoutes = require("./routes/mlRoutes");

const app = express();

app.use(cors());
app.use(express.json());


app.use("/api/products", productRoutes);
app.use("/api/ml", mlRoutes);
app.use("/api/basket", basketRoutes);

app.get("/", (req, res) => {
    res.status(200).json({
        message: "Welcome to CartWise Backend!",
        status: "running"
    });
});

app.get("/health", (req, res) => {
    res.status(200).json({
        status: "healthy",
        service: "CartWise Express API"
    });
});

module.exports = app;
