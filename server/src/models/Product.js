const mongoose = require("mongoose");

const productSchema = new mongoose.Schema(
    {
        canonical_product_id: {
            type: String,
            default: null
        },
        product_id: {
            type: String,
            required: true,
            unique: true
        },
        platform: {
            type: String,
            required: true
        },
        product_name: {
            type: String,
            required: true
        },
        brand: String,
        variant: String,
        price: Number,
        mrp: Number,
        available: mongoose.Schema.Types.Mixed,
        inventory: mongoose.Schema.Types.Mixed,
        eta: mongoose.Schema.Types.Mixed,
        quantity: mongoose.Schema.Types.Mixed,
        quantity_value: Number,
        quantity_unit: String,
        pack_count: Number,
        quantity_type: String,
        category: String,
        subcategory: String,
        normalized_name: String,
        deeplink: String,
        image_url: String,
        timestamp: String
    },
    {
        collection: "product_listings",
        versionKey: false
    }
);

module.exports = mongoose.model("Product", productSchema);
