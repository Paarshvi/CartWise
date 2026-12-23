const mlService = require("../services/mlService");

const searchProducts = async (req, res) => {
    try {
        const { q, top_k = 10 } = req.query;

        if (!q || !q.trim()) {
            return res.status(400).json({
                message: "Search query is required"
            });
        }

        const result = await mlService.searchProducts(
            q.trim(),
            Number(top_k)
        );

        res.status(200).json(result);

    } catch (error) {
        res.status(502).json({
            message: "ML product search failed",
            error: error.message
        });
    }
};

const matchProducts = async (req, res) => {
    try {
        const { product_name, platform, min_score = 0.70 } = req.body;

        if (!product_name || !platform) {
            return res.status(400).json({
                message: "Product name and platform are required"
            });
        }

        const result = await mlService.matchProducts(
            product_name,
            platform,
            Number(min_score)
        );

        res.status(200).json(result);

    } catch (error) {
        res.status(502).json({
            message: "Product matching failed",
            error: error.message
        });
    }
};

const optimizeBasket = async (req, res) => {
    try {
        const { basket_items, strategy = "cheapest" } = req.body;

        if (!Array.isArray(basket_items) || basket_items.length === 0) {
            return res.status(400).json({
                message: "Basket items are required"
            });
        }

        const result = await mlService.optimizeBasket(
            basket_items,
            strategy
        );

        res.status(200).json(result);

    } catch (error) {
        res.status(502).json({
            message: "Basket optimization failed",
            error: error.message
        });
    }
};

module.exports = {
    searchProducts,
    matchProducts,
    optimizeBasket
};
