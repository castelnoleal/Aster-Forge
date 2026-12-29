"""Optional authenticated encryption for profile and release records.
The passphrase and derived key are held only in the process; never stored in SQLite.
"""
import base64
import hashlib
import json
import secrets

class Vault:
    def __init__(self, passphrase, salt):
        from cryptography.fernet import Fernet
        if len(passphrase) < 12:
            raise ValueError("Use an encryption passphrase at least 12 characters long")
        key = hashlib.scrypt(passphrase.encode(), salt=salt, n=2**15, r=8, p=1, dklen=32, maxmem=64*1024*1024)
        self.cipher = Fernet(base64.urlsafe_b64encode(key))

    def encode(self, value):
        return self.cipher.encrypt(json.dumps(value,ensure_ascii=False).encode()).decode()

    def decode(self, value):
        from cryptography.fernet import InvalidToken
        try:
            return json.loads(self.cipher.decrypt(value.encode()))
        except InvalidToken:
            raise ValueError("Incorrect vault passphrase or damaged record") from None

    @classmethod
    def initialize(cls, db, passphrase):
        db.execute("create table if not exists vault_meta (name text primary key, value text not null)")
        meta = dict(db.execute("select name,value from vault_meta"))
        if meta:
            if passphrase is None:
                raise ValueError("This vault is encrypted. Start Forge with --encrypted and enter its passphrase.")
            vault = cls(passphrase,bytes.fromhex(meta["salt"]))
            if vault.decode(meta["check"]) != "aster-forge-vault-v1":
                raise ValueError("Vault verification failed")
            return vault
        if passphrase is None:
            return None
        if db.execute("select count(*) from profiles").fetchone()[0] or db.execute("select count(*) from revisions").fetchone()[0]:
            raise ValueError("Refusing in-place encryption of an existing plaintext workspace. Use a new --data directory and import profiles.")
        salt=secrets.token_bytes(16)
        vault=cls(passphrase,salt)
        db.executemany("insert into vault_meta values (?,?)",[("salt",salt.hex()),("check",vault.encode("aster-forge-vault-v1"))])
        return vault
