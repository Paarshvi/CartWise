
import pandas as pd

from sklearn.metrics import precision_score, recall_score, f1_score
from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from rapidfuzz import fuzz


# --------------------------------------------------
# 1. LOAD DATA
# --------------------------------------------------

def load_data(path="data/processed/cartwise_normalized.csv"):
    df = pd.read_csv(path)
    print("Dataset shape:", df.shape)
    return df.reset_index(drop=True)


# --------------------------------------------------
# 2. PREPARE MATCHER
# --------------------------------------------------

def prepare_matcher(df):
    required_columns = [
        "normalized_name",
        "brand",
        "quantity_value",
        "quantity_unit",
        "pack_count",
        "category",
        "subcategory"
    ]

    missing_columns = [
        col for col in required_columns if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    df = df.copy().reset_index(drop=True)

    names = df["normalized_name"].fillna("").astype(str)

    vectorizer = TfidfVectorizer(ngram_range=(1, 2))
    tfidf_matrix = vectorizer.fit_transform(names)

    model = SentenceTransformer("all-MiniLM-L6-v2")
    embeddings = model.encode(names.tolist())

    print("Embedding shape:", embeddings.shape)

    return {
        "df": df,
        "vectorizer": vectorizer,
        "tfidf_matrix": tfidf_matrix,
        "model": model,
        "embeddings": embeddings
    }


# --------------------------------------------------
# 3. HELPER FUNCTIONS
# --------------------------------------------------

def fuzzy_similarity(name_1, name_2):
    return fuzz.ratio(str(name_1), str(name_2)) / 100


def brand_match(brand_1, brand_2):

    if pd.isna(brand_1) or pd.isna(brand_2):
        return 0

    brand_1 = str(brand_1).strip().lower()
    brand_2 = str(brand_2).strip().lower()

    if not brand_1 or not brand_2:
        return 0

    return int(brand_1 == brand_2)


def quantity_match(row_1, row_2):

    columns = [
        "quantity_value",
        "quantity_unit",
        "pack_count"
    ]

    for col in columns:
        if pd.isna(row_1[col]) or pd.isna(row_2[col]):
            return 0

    value_match = (
        float(row_1["quantity_value"]) ==
        float(row_2["quantity_value"])
    )

    unit_match = (
        str(row_1["quantity_unit"]).strip().lower() ==
        str(row_2["quantity_unit"]).strip().lower()
    )

    pack_match = (
        float(row_1["pack_count"]) ==
        float(row_2["pack_count"])
    )

    if value_match and unit_match and pack_match:
        return 1

    return -1


def category_similarity(cat_1, subcat_1, cat_2, subcat_2):

    def combine_categories(category, subcategory):
        parts = []

        for value in [category, subcategory]:
            if pd.isna(value):
                continue

            value = str(value).strip().lower()

            if value and value not in {
                "nan", "none", "unknown", "uncategorized"
            }:
                parts.append(value)

        return " ".join(parts)

    text_1 = combine_categories(cat_1, subcat_1)
    text_2 = combine_categories(cat_2, subcat_2)

    # Missing category information gets a neutral score.
    if not text_1 or not text_2:
        return 0.5

    return fuzz.token_set_ratio(text_1, text_2) / 100


# --------------------------------------------------
# 4. PRODUCT MATCHING
# --------------------------------------------------

def match_products(matcher, index_1, index_2):

    df = matcher["df"]
    embeddings = matcher["embeddings"]
    tfidf_matrix = matcher["tfidf_matrix"]

    if not (0 <= index_1 < len(df) and 0 <= index_2 < len(df)):
        raise IndexError("Product index is outside the dataset.")

    row_1 = df.iloc[index_1]
    row_2 = df.iloc[index_2]

    embedding_score = cosine_similarity(
        embeddings[index_1].reshape(1, -1),
        embeddings[index_2].reshape(1, -1)
    )[0][0]

    tfidf_score = cosine_similarity(
        tfidf_matrix[index_1],
        tfidf_matrix[index_2]
    )[0][0]

    fuzzy_score = fuzzy_similarity(
        row_1["normalized_name"],
        row_2["normalized_name"]
    )

    brand_score = brand_match(
        row_1["brand"],
        row_2["brand"]
    )

    quantity_score = quantity_match(row_1, row_2)

    category_score = category_similarity(
        row_1["category"],
        row_1["subcategory"],
        row_2["category"],
        row_2["subcategory"]
    )

    final_score = (
        0.55 * embedding_score +
        0.20 * tfidf_score +
        0.10 * fuzzy_score +
        0.15 * category_score
    )

    if quantity_score != 1:
        prediction = 0
    else:
        prediction = int(final_score >= 0.70)

    return {
        "embedding_score": embedding_score,
        "tfidf_score": tfidf_score,
        "fuzzy_score": fuzzy_score,
        "brand_score": brand_score,
        "quantity_score": quantity_score,
        "category_score": category_score,
        "final_score": final_score,
        "prediction": prediction
    }


# --------------------------------------------------
# 5. EVALUATION
# --------------------------------------------------

def evaluate_matcher(
    matcher,
    eval_path="data/processed/entity_matching_eval.csv"
):

    df = matcher["df"]
    eval_df = pd.read_csv(eval_path)

    y_true = []
    y_pred = []
    correct = 0

    print("\nHybrid evaluation:")

    for _, row in eval_df.iterrows():

        product_1 = df[
            (df["product_name"].str.strip().str.lower() ==
             str(row["product_1"]).strip().lower()) &
            (df["platform"].str.strip().str.lower() ==
             str(row["platform_1"]).strip().lower())
        ]

        product_2 = df[
            (df["product_name"].str.strip().str.lower() ==
             str(row["product_2"]).strip().lower()) &
            (df["platform"].str.strip().str.lower() ==
             str(row["platform_2"]).strip().lower())
        ]

        if product_1.empty or product_2.empty:
            continue

        index_1 = product_1.index[0]
        index_2 = product_2.index[0]

        scores = match_products(
            matcher,
            index_1,
            index_2
        )

        prediction = scores["prediction"]
        actual = int(row["label"])

        y_true.append(actual)
        y_pred.append(prediction)

        if prediction == actual:
            correct += 1

        print(
            f"{row['product_1']} <-> {row['product_2']} "
            f"| embedding={scores['embedding_score']:.3f} "
            f"| tfidf={scores['tfidf_score']:.3f} "
            f"| fuzzy={scores['fuzzy_score']:.3f} "
            f"| brand={scores['brand_score']} "
            f"| category={scores['category_score']:.3f} "
            f"| quantity={scores['quantity_score']} "
            f"| final={scores['final_score']:.3f} "
            f"| actual={actual} "
            f"| predicted={prediction}"
        )

    if not y_true:
        print("No evaluation pairs could be matched.")
        return

    print("\nHybrid evaluation summary:")
    print("Pairs evaluated:", len(y_true))
    print("Correct predictions:", correct)

    print(
        f"Accuracy: {correct / len(y_true) * 100:.2f}%"
    )

    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)

    print(f"Precision: {precision * 100:.2f}%")
    print(f"Recall: {recall * 100:.2f}%")
    print(f"F1 Score: {f1 * 100:.2f}%")


# --------------------------------------------------
# 6. MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    df = load_data()

    matcher = prepare_matcher(df)

    evaluate_matcher(matcher)
