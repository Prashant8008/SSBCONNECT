"""Feed storage: Django SQL tables (Supabase PostgreSQL in production)."""
from .sql_storage import (  # noqa: F401
    add_comment, count_posts, create_post, delete_comment, delete_post, get_comment,
    get_comments, get_feed, get_post, toggle_like, toggle_save, update_post,
)
