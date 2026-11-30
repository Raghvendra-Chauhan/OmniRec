
import os
import joblib
import numpy as np
import pandas as pd

from scipy.sparse import load_npz
from sklearn.metrics.pairwise import cosine_similarity


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MODEL_DIR = os.path.join(BASE_DIR, "models")
DATA_DIR = os.path.join(BASE_DIR, "data", "processed")


# Load trained content model
tfidf = joblib.load(
    os.path.join(MODEL_DIR, "tfidf_vectorizer.joblib")
)

tfidf_matrix = load_npz(
    os.path.join(MODEL_DIR, "tfidf_matrix.npz")
)

# Load processed movie dataset
movies = pd.read_csv(
    os.path.join(DATA_DIR, "movies.csv")
)

ratings = pd.read_csv(
    os.path.join(DATA_DIR, "ratings.csv")
)


def recommend_content(movie_title, top_n=10):

    matches = movies[
        movies["title"].str.contains(
            movie_title, case=False, na=False
        )
    ]

    if matches.empty:
        return pd.DataFrame()

    movie_index = matches.index[0]

    scores = cosine_similarity(
        tfidf_matrix[movie_index],
        tfidf_matrix
    ).flatten()

    similar_indices = np.argsort(scores)[::-1][1:top_n + 1]

    result = movies.iloc[similar_indices][
        ["movieId", "title", "genres"]
    ].copy()

    result["content_score"] = scores[similar_indices]

    return result.reset_index(drop=True)


# Build user-item matrix for collaborative filtering
user_item_matrix = ratings.pivot_table(
    index="userId",
    columns="movieId",
    values="rating"
)

# Calculate user similarity
user_similarity = cosine_similarity(
    user_item_matrix.fillna(0)
)

user_similarity_df = pd.DataFrame(
    user_similarity,
    index=user_item_matrix.index,
    columns=user_item_matrix.index
)


def recommend_collaborative(user_id, top_n=10):

    if user_id not in user_item_matrix.index:
        return pd.DataFrame()

    similar_scores = user_similarity_df[user_id].drop(user_id)

    top_users = similar_scores.nlargest(20)
    top_users = top_users[top_users > 0]

    if top_users.empty:
        return pd.DataFrame()

    recommendations = user_item_matrix.loc[top_users.index]

    weighted_scores = recommendations.fillna(0).T.dot(top_users)

    weights = recommendations.notna().astype(float).T.dot(
        top_users.abs()
    )

    predicted = weighted_scores / weights.mask(weights == 0)

    rating_support = recommendations.notna().sum(axis=0)

    predicted = predicted[rating_support >= 3]

    watched = user_item_matrix.loc[user_id].dropna().index
    predicted = predicted.drop(index=watched, errors="ignore")

    top_movies = predicted.nlargest(top_n)

    result = movies[
        movies["movieId"].isin(top_movies.index)
    ][["movieId", "title", "genres"]].copy()

    result["predicted_rating"] = result["movieId"].map(top_movies)
    result["rating_support"] = result["movieId"].map(rating_support)

    return result.sort_values(
        "predicted_rating", ascending=False
    ).reset_index(drop=True)


def recommend_hybrid(user_id, top_n=10):

    if user_id not in user_item_matrix.index:
        return pd.DataFrame()

    user_ratings = user_item_matrix.loc[user_id].dropna()
    liked = user_ratings[user_ratings >= 4]

    if liked.empty:
        return pd.DataFrame()

    movie_indices = {
        movie_id: idx
        for idx, movie_id in enumerate(movies["movieId"])
    }

    valid_ids = [
        movie_id for movie_id in liked.index
        if movie_id in movie_indices
    ]

    liked_indices = [movie_indices[mid] for mid in valid_ids]
    liked_weights = liked.loc[valid_ids].values

    similarities = cosine_similarity(
        tfidf_matrix[liked_indices],
        tfidf_matrix
    )

    content_scores = np.average(
        similarities, axis=0, weights=liked_weights
    )

    content_df = pd.DataFrame({
        "movieId": movies["movieId"],
        "content_score": content_scores
    })

    cf = recommend_collaborative(user_id, top_n=len(movies))

    hybrid = content_df.merge(
        cf[["movieId", "predicted_rating", "rating_support"]],
        on="movieId",
        how="left"
    )

    hybrid["collaborative_score"] = (
        (hybrid["predicted_rating"] - 0.5) / 4.5
    ).clip(0, 1)

    hybrid["hybrid_score"] = np.where(
        hybrid["collaborative_score"].notna(),
        0.60 * hybrid["content_score"]
        + 0.40 * hybrid["collaborative_score"],
        hybrid["content_score"]
    )

    hybrid = hybrid[
        ~hybrid["movieId"].isin(user_ratings.index)
    ]

    result = hybrid.nlargest(top_n, "hybrid_score").merge(
        movies[["movieId", "title", "genres"]],
        on="movieId",
        how="left"
    )

    return result[
        [
            "movieId", "title", "genres",
            "content_score", "collaborative_score",
            "hybrid_score", "rating_support"
        ]
    ].reset_index(drop=True)
