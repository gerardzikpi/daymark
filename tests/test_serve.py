import os
import unittest
from unittest.mock import patch

import serve
from app import app


class ServeConfigTestCase(unittest.TestCase):
    def test_default_server_config(self):
        with patch.dict(os.environ, {}, clear=True):
            config = serve.get_server_config()
        self.assertEqual(
            config,
            {
                "host": "0.0.0.0",
                "port": 5000,
                "threads": 4,
                "connection_limit": 1000,
                "channel_timeout": 120,
            },
        )

    def test_custom_server_config(self):
        env = {
            "HOST": "127.0.0.1",
            "PORT": "8080",
            "WAITRESS_THREADS": "8",
            "WAITRESS_CONNECTION_LIMIT": "500",
            "WAITRESS_CHANNEL_TIMEOUT": "60",
        }
        with patch.dict(os.environ, env, clear=True):
            config = serve.get_server_config()
        self.assertEqual(
            config,
            {
                "host": "127.0.0.1",
                "port": 8080,
                "threads": 8,
                "connection_limit": 500,
                "channel_timeout": 60,
            },
        )

    def test_whitespace_env_uses_defaults(self):
        env = {
            "HOST": "   ",
            "PORT": " ",
            "WAITRESS_THREADS": "\t",
        }
        with patch.dict(os.environ, env, clear=True):
            config = serve.get_server_config()
        self.assertEqual(config["host"], "0.0.0.0")
        self.assertEqual(config["port"], 5000)
        self.assertEqual(config["threads"], 4)

    def test_invalid_integer_raises_clear_error(self):
        with patch.dict(os.environ, {"PORT": "not-a-port"}, clear=True):
            with self.assertRaises(ValueError) as ctx:
                serve.get_server_config()
        self.assertIn("PORT", str(ctx.exception))

    def test_out_of_range_values_raise_clear_error(self):
        invalid_envs = [
            ({"PORT": "0"}, "PORT"),
            ({"PORT": "65536"}, "PORT"),
            ({"WAITRESS_THREADS": "0"}, "WAITRESS_THREADS"),
            ({"WAITRESS_CONNECTION_LIMIT": "-5"}, "WAITRESS_CONNECTION_LIMIT"),
            ({"WAITRESS_CHANNEL_TIMEOUT": "0"}, "WAITRESS_CHANNEL_TIMEOUT"),
        ]
        for env, key in invalid_envs:
            with self.subTest(env=env):
                with patch.dict(os.environ, env, clear=True):
                    with self.assertRaises(ValueError) as ctx:
                        serve.get_server_config()
                self.assertIn(key, str(ctx.exception))

    def test_main_invokes_waitress_serve(self):
        with patch.dict(os.environ, {}, clear=True), patch("serve.serve") as mock_serve:
            serve.main()
        mock_serve.assert_called_once_with(
            app,
            host="0.0.0.0",
            port=5000,
            threads=4,
            connection_limit=1000,
            channel_timeout=120,
        )

    def test_main_exits_on_invalid_config(self):
        with patch.dict(os.environ, {"WAITRESS_THREADS": "bad"}, clear=True):
            with self.assertRaises(SystemExit) as ctx:
                serve.main()
        self.assertEqual(ctx.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
