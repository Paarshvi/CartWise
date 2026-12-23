const mongoose = require("mongoose");

const basketItemSchema = new mongoose.Schema(
    {
        product_id: {
            type: String,
            required: true
        },
        product_name: {
            type: String,
            required: true
        },
        platform: {
            type: String,
            required: true
        },
        quantity: {
            type: Number,
            default: 1,
            min: 1
        }
    },
    {
        _id: false
    }
);

const basketSchema = new mongoose.Schema(
    {
        user_id: {
            type: String,
            required: true,
            index: true
        },
        items: {
            type: [basketItemSchema],
            default: []
        }
    },
    {
        timestamps: true,
        collection: "baskets"
    }
);

module.exports = mongoose.model("Basket", basketSchema);