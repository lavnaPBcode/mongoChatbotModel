"""Regression tests for the security, reliability and multi-worker fixes."""
import hashlib
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from .services import chat_memory, embedding_store, token_service
from .services.exceptions import AuthError
from .throttles import AskThrottle

SECRET = "regression-test-secret-that-is-at-least-32-bytes"


class TokenServiceTests(SimpleTestCase):
    @override_settings(CHAT_JWT_SECRET=SECRET, CHAT_JWT_ALGORITHM="HS256",
                       CHAT_JWT_TTL_SECONDS=3600)
    def test_round_trip_uses_mongo_id_as_subject(self):
        token = token_service.issue_chat_token(
            {"_id": "64b7f0c2a1b2c3d4e5f60718", "email": "a@example.com", "role": "admin"})
        claims = token_service.decode_chat_token(token)
        self.assertEqual(token_service.user_id_from_claims(claims), "64b7f0c2a1b2c3d4e5f60718")
        self.assertEqual(claims["email"], "a@example.com")

    @override_settings(CHAT_JWT_SECRET=SECRET, CHAT_JWT_ALGORITHM="HS256")
    def test_rejects_token_signed_with_another_secret(self):
        forged = jwt.encode({"id": "u1"}, "y" * 32, algorithm="HS256")
        with self.assertRaises(AuthError):
            token_service.decode_chat_token(forged)

    @override_settings(CHAT_JWT_SECRET="")
    def test_missing_secret_is_a_config_error(self):
        with self.assertRaises(AuthError):
            token_service.decode_chat_token("anything")


class AskThrottleTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _request(self):
        return SimpleNamespace(headers={}, META={"REMOTE_ADDR": "203.0.113.7"})

    @override_settings(RATE_LIMIT_ENABLED=True, RATE_LIMIT_ASK_ANON="1/min",
                       RATE_LIMIT_ASK_USER="10/min")
    def test_anonymous_budget_is_enforced_per_client(self):
        self.assertTrue(AskThrottle().allow_request(self._request(), None))
        self.assertFalse(AskThrottle().allow_request(self._request(), None))

    @override_settings(RATE_LIMIT_ENABLED=False, RATE_LIMIT_ASK_ANON="1/min")
    def test_disabled_flag_bypasses_limits(self):
        self.assertTrue(AskThrottle().allow_request(self._request(), None))
        self.assertTrue(AskThrottle().allow_request(self._request(), None))


class ChatMemoryOwnershipTests(SimpleTestCase):
    def test_account_and_guest_owner_keys_match_web_layer_storage(self):
        account_hash = hashlib.sha256(b"u1").hexdigest()[:56]
        self.assertIn("account:" + account_hash, chat_memory._owner_keys("u1:account"))
        self.assertIn("guestkey", chat_memory._owner_keys("guest:guestkey"))

    def test_db_owner_match_uses_anon_key_and_user_id(self):
        anon = SimpleNamespace(user_id=None, anon_key="guestkey")
        self.assertTrue(chat_memory._db_owner_matches(anon, "guest:guestkey"))
        self.assertFalse(chat_memory._db_owner_matches(anon, "guest:other"))
        user = SimpleNamespace(user_id=7, anon_key="")
        self.assertTrue(chat_memory._db_owner_matches(user, "7:account"))

    def test_local_session_denies_other_owner(self):
        session_id = "regression-chat-1"
        chat_memory.add(session_id, "q", "a", owner_id="owner-a")
        self.addCleanup(chat_memory.clear, session_id, owner_id="owner-a")
        self.assertTrue(chat_memory.can_access(session_id, owner_id="owner-a"))
        self.assertFalse(chat_memory.can_access(session_id, owner_id="owner-b"))

    def test_unknown_session_without_db_access_is_not_cached_grant(self):
        self.assertTrue(chat_memory.can_access("never-seen-session", owner_id="owner-b"))


class ReferencingBatchTests(SimpleTestCase):
    def test_groups_results_from_a_single_scroll(self):
        docs = [
            {"_id": "d1", "relationships": [{"ref_id": "p1", "ref_collection": "tasks"}]},
            {"_id": "d2", "relationships": [{"ref_id": "p1", "ref_collection": "tasks"},
                                            {"ref_id": "p2", "ref_collection": "tasks"}]},
        ]
        with patch.object(embedding_store, "_scroll", return_value=iter(docs)) as scroll:
            grouped = embedding_store.find_referencing_batch(["p1", "p2"], limit_per_id=1)
        self.assertEqual(scroll.call_count, 1)
        self.assertEqual([doc["_id"] for doc in grouped["p1"]], ["d1"])
        self.assertEqual([doc["_id"] for doc in grouped["p2"]], ["d2"])

    def test_empty_allowed_ids_short_circuits(self):
        with patch.object(embedding_store, "_scroll") as scroll:
            grouped = embedding_store.find_referencing_batch(["p1"], allowed_ids=[])
        scroll.assert_not_called()
        self.assertEqual(grouped, {"p1": []})


class DistinctModelsTests(SimpleTestCase):
    def test_scans_all_pages_and_projects_only_model(self):
        pages = [{"metadata": {"model": "model-a"}}, {"metadata": {"model": "model-b"}},
                 {"metadata": {"model": "model-a"}}]
        with patch.object(embedding_store, "_scroll", return_value=iter(pages)) as scroll:
            self.assertEqual(embedding_store.distinct_models(), ["model-a", "model-b"])
        self.assertEqual(scroll.call_args.kwargs["payload_fields"], ["metadata.model"])
