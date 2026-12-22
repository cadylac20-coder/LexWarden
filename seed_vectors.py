"""Optional manual seeding. NOT needed on Render: the app seeds Pinecone
automatically on startup. Run `python seed_vectors.py` only if you want to do it by hand."""
from app.services.seed_service import ensure_seeded

if __name__ == "__main__":
    print(ensure_seeded(force=True))
