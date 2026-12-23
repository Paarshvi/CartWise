const Basket = require("../models/Basket");
const Product = require("../models/Product");

// Create or retrieve a user's basket
const getOrCreateBasket = async (req, res) => {
    try {
        const { user_id } = req.params;
        if (!user_id || !user_id.trim()) {
            return res.status(400).json({
                message: "User ID is required"
            });
        }

        let basket = await Basket.findOne({ user_id });

        if (!basket) {
            basket = await Basket.create({
                user_id,
                items: []
            });
        }

        res.status(200).json(basket);

    } catch (error) {
        res.status(500).json({
            message: "Failed to retrieve basket",
            error: error.message
        });
    }
};

// Add a product to the basket
const addItem = async (req, res) => {
    try {
        const { user_id } = req.params;
        if (!user_id || !user_id.trim()) {
            return res.status(400).json({
                message: "User ID is required"
            });
        }
        const { product_id, quantity = 1 } = req.body;

        if (typeof product_id !== "string" || !product_id.trim()) {
            return res.status(400).json({
                message: "Product ID is required"
            });
        }

        if (!Number.isInteger(quantity) || quantity < 1) {
            return res.status(400).json({
                message: "Quantity must be a positive integer"
            });
        }
        const normalizedProductId = product_id.trim();
        const product = await Product.findOne({
            product_id: normalizedProductId
        });

        if (!product) {
            return res.status(404).json({
                message: "Product not found in catalogue"
            });
        }

        let basket = await Basket.findOne({ user_id });

        if (!basket) {
            basket = await Basket.create({
                user_id,
                items: []
            });
        }

        const existingItem = basket.items.find(
            item => item.product_id === normalizedProductId
        );

        if (existingItem) {
            existingItem.quantity += quantity;
        } else {
            basket.items.push({
                product_id: product.product_id,
                product_name: product.product_name,
                platform: product.platform,
                quantity
            });
        }

        await basket.save();

        res.status(200).json(basket);

    } catch (error) {
        res.status(500).json({
            message: "Failed to add basket item",
            error: error.message
        });
    }
};

// Update product quantity
const updateItem = async (req, res) => {
    try {
        const { user_id, product_id } = req.params;
        if (!user_id || !user_id.trim()) {
            return res.status(400).json({
                message: "User ID is required"
            });
        }
        const { quantity } = req.body;

        if (!Number.isInteger(quantity) || quantity < 1) {
            return res.status(400).json({
                message: "Quantity must be a positive integer"
            });
        }

        const basket = await Basket.findOne({ user_id });

        if (!basket) {
            return res.status(404).json({
                message: "Basket not found"
            });
        }

        const item = basket.items.find(
            item => item.product_id === product_id
        );

        if (!item) {
            return res.status(404).json({
                message: "Product not found in basket"
            });
        }

        item.quantity = quantity;

        await basket.save();

        res.status(200).json(basket);

    } catch (error) {
        res.status(500).json({
            message: "Failed to update basket item",
            error: error.message
        });
    }
};

// Remove product from basket
const removeItem = async (req, res) => {
    try {
        const { user_id, product_id } = req.params;
        if (!user_id || !user_id.trim()) {
            return res.status(400).json({
                message: "User ID is required"
            });
        }

        const basket = await Basket.findOne({ user_id });

        if (!basket) {
            return res.status(404).json({
                message: "Basket not found"
            });
        }

        const itemExists = basket.items.some(
            item => item.product_id === product_id
        );

        if (!itemExists) {
            return res.status(404).json({
                message: "Product not found in basket"
            });
        }

        basket.items = basket.items.filter(
            item => item.product_id !== product_id
        );

        await basket.save();

        res.status(200).json(basket);

    } catch (error) {
        res.status(500).json({
            message: "Failed to remove basket item",
            error: error.message
        });
    }
};

// Clear basket
const clearBasket = async (req, res) => {
    try {
        const { user_id } = req.params;
        if (!user_id || !user_id.trim()) {
            return res.status(400).json({
                message: "User ID is required"
            });
        }

        const basket = await Basket.findOne({ user_id });

        if (!basket) {
            return res.status(404).json({
                message: "Basket not found"
            });
        }

        basket.items = [];

        await basket.save();

        res.status(200).json({
            message: "Basket cleared successfully",
            basket
        });

    } catch (error) {
        res.status(500).json({
            message: "Failed to clear basket",
            error: error.message
        });
    }
};

module.exports = {
    getOrCreateBasket,
    addItem,
    updateItem,
    removeItem,
    clearBasket
};