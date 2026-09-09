from django.core import signing

SALT = 'accounts.email-verification'


def verification_token(user):
    return signing.dumps({'user_id': user.pk, 'email': user.email}, salt=SALT)
