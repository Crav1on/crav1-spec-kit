"""The one secret pattern set (2.0.0-alpha.14). Synthetic values only, built at run time."""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.redact import redact_bytes, redact_text, secret_kinds
from crav1_2.schema import REDACTION_KINDS


def fake(prefix: str, length: int, alphabet: str = "Ab3Xy9Qz") -> str:
    """A synthetic value of the right shape, never a real one."""
    return prefix + (alphabet * (length // len(alphabet) + 1))[:length]


VALUE = fake("", 40)
CASES = {
    "connection string": (f"Server=db.example.test;Database=app;User Id=svc;Password={VALUE};", "secret"),
    "storage connection": (f"DefaultEndpointsProtocol=https;AccountName=demo;AccountKey={VALUE}==;", "secret"),
    "service bus": (f"Endpoint=sb://demo.example.test/;SharedAccessKeyName=root;SharedAccessKey={VALUE}=", "secret"),
    "url credential": (f"postgres://svc:{VALUE}@db.example.test:5432/app", "secret"),
    "sas url": (f"https://demo.example.test/c/file?sv=2024-01-01&se=2027-01-01&sp=r&sig={VALUE}%3D", "token"),
    "wireguard": (f"[Interface]\nAddress = 10.0.0.2/32\nPrivateKey = {VALUE}=\n", "private-key"),
    "openvpn": (f"client\nremote vpn.example.test 1194\n<tls-auth>\n{VALUE}\n</tls-auth>\n", "private-key"),
    "ipsec psk": (f'%any %any : PSK "{VALUE}"\n', "secret"),
    "code host token": (f"push with {fake('gh' + 'p_', 36)} today", "token"),
    "code host pat": (f"use {fake('github' + '_pat_', 40)}", "token"),
    "gitlab token": (f"use {fake('gl' + 'pat-', 20)}", "token"),
    "cloud key": (f"key {fake('AI' + 'za', 35)} here", "access-key"),
    "temporary access key": (f"id {fake('AS' + 'IA', 16, 'ABC234XYZ')} here", "access-key"),
    "payment key": (f"set {fake('sk' + '_live_', 24)}", "token"),
    "package token": (f"//registry/:_authToken={fake('np' + 'm_', 36)}", "token"),
    "model provider key": (f"key {fake('sk' + '-ant-api03-', 40)}", "token"),
    "signed jwt": ("id_token " + ".".join(["ey" + "J" + fake("", 20), "ey" + "J" + fake("", 30), fake("", 43)]), "token"),
    "env file": (f"DATABASE_PASSWORD={VALUE}\nexport STRIPE_SECRET_KEY={VALUE}\nAPP_NAME=demo\n", "secret"),
}


class Patterns(unittest.TestCase):
    def test_every_shape_is_found_and_the_value_removed(self):
        for name, (text, kind) in CASES.items():
            redacted, kinds = redact_text(text)
            self.assertIn(kind, kinds, name)
            self.assertNotIn(VALUE, redacted, name)
            self.assertIn(f"[redacted: {kind}]", redacted, name)
            self.assertTrue(set(kinds) <= set(REDACTION_KINDS), name)
            self.assertEqual(secret_kinds(text), kinds, name)

    def test_context_around_a_secret_is_kept(self):
        redacted, _kinds = redact_text(CASES["connection string"][0])
        self.assertIn("Server=db.example.test;Database=app;User Id=svc;Password=", redacted)
        env, _kinds = redact_text(CASES["env file"][0])
        self.assertIn("APP_NAME=demo", env)
        self.assertIn("DATABASE_PASSWORD=[redacted: secret]", env)

    def test_one_find_is_counted_once(self):
        _text, kinds = redact_text(f"API_TOKEN={fake('gh' + 'p_', 36)}\n")
        self.assertEqual(kinds, ["token"])

    def test_plain_prose_has_no_false_hit(self):
        prose = (
            "The team keeps the session in a shared cache, see https://docs.example.test/cache.\n"
            "Ask the owner which key rotation schedule applies. The signing service issues short tokens.\n"
            "Skip the PSK step until the network team has decided. Use sk-learn style names for models.\n"
            "The private key never leaves the vault; the connection string lives in the deploy settings.\n"
            "Mail person A at the shared address. The SAS policy is described in the runbook, sig= is a field.\n"
            "eyJ is how an encoded header starts. ghp_ is a prefix. AIza is a prefix too.\n"
        )
        self.assertEqual(redact_text(prose), (prose, []))

    def test_binary_is_left_to_the_caller(self):
        data = b"\x89PNG\r\n\x1a\n\x00\xff"
        self.assertEqual(redact_bytes(data), (data, []))


if __name__ == "__main__":
    unittest.main()
