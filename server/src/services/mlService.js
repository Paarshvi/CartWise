const axios = require("axios");

const ML_API_URL = process.env.ML_API_URL || "http://127.0.0.1:8000";

const mlClient = axios.create({
    baseURL: ML_API_URL,
    timeout: 30000,
    headers: {
        "Content-Type": "application/json"
    }
});

const searchProducts = async (query, topK = 10) => {
    const response = await mlClient.get("/products/search", {
        params: {
            q: query,
            top_k: topK
        }
    });

    return response.data;
};

const matchProducts = async (productName, platform, minScore = 0.70) => {
    const response = await mlClient.post("/products/match", {
        product_name: productName,
        platform,
        min_score: minScore
    });

    return response.data;
};

const optimizeBasket = async (basketItems, strategy = "cheapest") => {
    const response = await mlClient.post("/basket/optimize", {
        basket_items: basketItems,
        strategy
    });

    return response.data;
};

module.exports = {
    searchProducts,
    matchProducts,
    optimizeBasket
};
