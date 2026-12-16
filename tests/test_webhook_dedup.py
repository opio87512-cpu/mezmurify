from app.services import claim_telegram_update,release_telegram_update

def test_webhook_update_deduplication(db):
    assert claim_telegram_update(db,700001) is True
    assert claim_telegram_update(db,700001) is False
    release_telegram_update(db,700001)
    assert claim_telegram_update(db,700001) is True
