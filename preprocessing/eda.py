
import pandas as pd
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data" / "raw" / "ml-latest-small"

# Load datasets
movies = pd.read_csv(DATA_DIR / "movies.csv")
ratings = pd.read_csv(DATA_DIR / "ratings.csv")
tags = pd.read_csv(DATA_DIR / "tags.csv")
links = pd.read_csv(DATA_DIR / "links.csv")


def analyze_dataset():

    print("\n========== OMNIREC DATASET ANALYSIS ==========\n")

    # 1. Dataset dimensions
    print("1. DATASET DIMENSIONS")

    print("Movies:", movies.shape)
    print("Ratings:", ratings.shape)
    print("Tags:", tags.shape)
    print("Links:", links.shape)

    # 2. Unique users and movies
    print("\n2. UNIQUE COUNTS")

    print("Unique Users:", ratings["userId"].nunique())
    print("Unique Rated Movies:", ratings["movieId"].nunique())
    print("Total Movies:", movies["movieId"].nunique())

    # 3. Missing values
    print("\n3. MISSING VALUES")

    for name, df in {
        "Movies": movies,
        "Ratings": ratings,
        "Tags": tags,
        "Links": links
    }.items():

        print(f"\n{name}:")
        print(df.isnull().sum())

    # 4. Duplicate records
    print("\n4. DUPLICATE RECORDS")

    print("Movies:", movies.duplicated().sum())
    print("Ratings:", ratings.duplicated().sum())
    print("Tags:", tags.duplicated().sum())

    # 5. Rating statistics
    print("\n5. RATING STATISTICS")

    print(ratings["rating"].describe())

    print("\nRating Distribution:")
    print(
        ratings["rating"]
        .value_counts()
        .sort_index()
    )

    # 6. Most rated movies
    print("\n6. TOP 10 MOST RATED MOVIES")

    movie_counts = (
        ratings.groupby("movieId")
        .size()
        .reset_index(name="rating_count")
    )

    popular_movies = (
        movie_counts
        .merge(movies, on="movieId")
        .sort_values("rating_count", ascending=False)
        .head(10)
    )

    print(
        popular_movies[
            ["title", "rating_count"]
        ].to_string(index=False)
    )

    # 7. Genre analysis
    print("\n7. GENRE DISTRIBUTION")

    genre_counts = (
        movies["genres"]
        .str.split("|")
        .explode()
        .value_counts()
    )

    print(genre_counts.head(15))

    print("\n========== ANALYSIS COMPLETED ==========")


if __name__ == "__main__":
    analyze_dataset()
