from getpass import getpass

from auth import hash_password, verify_password


def main():
    password = getpass("Create administrator password: ")
    confirmation = getpass("Confirm administrator password: ")

    if len(password) < 12:
        raise SystemExit("Use at least 12 characters.")

    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    hashed = hash_password(password)

    assert verify_password(password, hashed)

    print("\nAdministrator password hash:")
    print(hashed)


if __name__ == "__main__":
    main()