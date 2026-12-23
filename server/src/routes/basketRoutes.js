const express = require("express");

const {
    getOrCreateBasket,
    addItem,
    updateItem,
    removeItem,
    clearBasket
} = require("../controllers/basketController");

const router = express.Router();

router.get("/:user_id", getOrCreateBasket);

router.post("/:user_id/items", addItem);

router.patch("/:user_id/items/:product_id", updateItem);

router.delete("/:user_id/items/:product_id", removeItem);

router.delete("/:user_id", clearBasket);

module.exports = router;