import sys


def credential_store():
    if sys.platform != "win32":
        raise RuntimeError("Windows Credential Manager is unavailable on this host.")
    from keyring.backends.Windows import WinVaultKeyring
    return WinVaultKeyring()


def read_credential(provider):
    return credential_store().get_password("JarvisAI", provider)


def store_credential(provider, key):
    credential_store().set_password("JarvisAI", provider, key)
