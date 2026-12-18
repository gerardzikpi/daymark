import unittest

from app import TodoItem, TodoList, create_app, db


class TodoAppTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
            }
        )
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def csrf(self, response):
        text = response.get_data(as_text=True)
        marker = 'name="csrf_token" value="'
        return text.split(marker, 1)[1].split('"', 1)[0]

    def post(self, url, data=None, follow_redirects=True):
        response = self.client.get("/login", follow_redirects=True)
        payload = dict(data or {})
        payload["csrf_token"] = self.csrf(response)
        return self.client.post(url, data=payload, follow_redirects=follow_redirects)

    def signup(self, email):
        return self.post("/signup", {"email": email, "password": "password123"})

    def test_authentication_and_server_persisted_list_workflow(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.signup("person@example.com")
        self.assertIn(b"Your next chapter starts here", self.client.get("/").data)
        self.post("/lists", {"name": "Home"})
        detail = self.client.get("/lists/1")
        self.assertIn(b"Home", detail.data)
        self.post("/lists/1/items", {"text": "Water the plants"})
        self.assertIn(b"Water the plants", self.client.get("/lists/1").data)
        self.post("/logout")
        self.assertEqual(self.client.get("/lists/1").status_code, 302)
        self.post("/login", {"email": "person@example.com", "password": "password123"})
        self.assertIn(b"Water the plants", self.client.get("/lists/1").data)

    def test_duplicate_account_and_bad_credentials_show_errors(self):
        empty_signup = self.post("/signup", {"email": "", "password": ""})
        self.assertIn(b"Enter both your email and password", empty_signup.data)
        self.signup("person@example.com")
        self.post("/logout")
        duplicate = self.signup("PERSON@example.com")
        self.assertIn(b"already exists", duplicate.data)
        empty_login = self.post("/login", {"email": "", "password": ""})
        self.assertIn(b"Enter both your email and password", empty_login.data)
        bad_login = self.post(
            "/login", {"email": "person@example.com", "password": "incorrect"}
        )
        self.assertIn(b"incorrect", bad_login.data)

    def test_users_cannot_access_another_users_lists_or_items(self):
        self.signup("owner@example.com")
        self.post("/lists", {"name": "Private"})
        self.post("/lists/1/items", {"text": "Secret task"})
        with self.client.session_transaction() as browser_session:
            browser_session.clear()
        self.signup("visitor@example.com")
        self.assertEqual(self.client.get("/lists/1").status_code, 404)
        self.assertEqual(self.post("/items/1/toggle", follow_redirects=False).status_code, 404)
        self.assertNotIn(b"Private", self.client.get("/").data)
        with self.app.app_context():
            item = db.session.get(TodoItem, 1)
            self.assertFalse(item.is_done)
            self.assertEqual(db.session.query(TodoList).count(), 1)

    def test_list_and_item_mutations(self):
        self.signup("person@example.com")
        self.post("/lists", {"name": "Old"})
        self.post("/lists/1/rename", {"name": "New"})
        self.post("/lists/1/items", {"text": "Draft"})
        self.post("/items/1/edit", {"text": "Edited"})
        self.post("/items/1/toggle")
        self.assertIn(b"is-done", self.client.get("/lists/1").data)
        self.post("/items/1/toggle")
        self.post("/items/1/delete")
        self.post("/lists/1/delete")
        self.assertIn(b"Your next chapter", self.client.get("/").data)
        with self.app.app_context():
            self.assertEqual(db.session.query(TodoItem).count(), 0)
            self.assertEqual(db.session.query(TodoList).count(), 0)


if __name__ == "__main__":
    unittest.main()
