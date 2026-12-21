"""Reviews, favourites and notifications."""
from django.db import transaction

from .models import Favorite, Review


@transaction.atomic
def save_review(user, parking, rating, comment):
    """One review per user and parking: a second review replaces the first."""
    review, created = Review.objects.update_or_create(
        user=user, parking=parking, defaults={"rating": rating, "comment": comment})
    return review, created


@transaction.atomic
def toggle_favorite(user, parking):
    """Returns True if the parking is now in favourites."""
    deleted, _ = Favorite.objects.filter(user=user, parking=parking).delete()
    if deleted:
        return False
    Favorite.objects.create(user=user, parking=parking)
    return True
