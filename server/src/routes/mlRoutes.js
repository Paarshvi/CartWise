const express = require("express");

const {
    searchProducts,
    matchProducts,
    optimizeBasket
} = require("../controllers/mlController");

const router = express.Router();

router.get("/search", searchProducts);
router.post("/match", matchProducts);
router.post("/basket/optimize", optimizeBasket);

module.exports = router;
