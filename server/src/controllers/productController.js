const Product = require("../models/Product");

// Get all products
const getAllProducts = async (req, res) => {
    try {
        const { platform, limit = 50 } = req.query;

        const filter = {};

        if (platform) {
            filter.platform = new RegExp(`^${platform}$`, "i");
        }

        const products = await Product.find(filter)
            .limit(Math.min(Number(limit) || 50, 200))
            .lean();

        res.status(200).json({
            count: products.length,
            products
        });

    } catch (error) {
        res.status(500).json({
            message: "Failed to fetch products",
            error: error.message
        });
    }
};

// Search products
const searchProducts = async (req, res) => {
    try {
        const { q } = req.query;

        if (!q || !q.trim()) {
            return res.status(400).json({
                message: "Search query is required"
            });
        }

        const products = await Product.find({
            $or: [
                { product_name: { $regex: q.trim(), $options: "i" } },
                { brand: { $regex: q.trim(), $options: "i" } }
            ]
        })
        .limit(20)
        .lean();

        res.status(200).json({
            query: q,
            count: products.length,
            products
        });

    } catch (error) {
        res.status(500).json({
            message: "Product search failed",
            error: error.message
        });
    }
};

module.exports = {
    getAllProducts,
    searchProducts
};
