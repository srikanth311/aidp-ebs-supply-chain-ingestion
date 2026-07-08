# Local Oracle wallet location

Copy the wallet ZIP downloaded from your Autonomous Database into this directory, for example:

```text
wallet/Wallet_MYDATABASE.zip
```

Then set this value in the untracked `.env` file:

```text
ORACLE_WALLET_ZIP=wallet/Wallet_MYDATABASE.zip
```

Do not commit the wallet ZIP or any extracted wallet files. The repository `.gitignore` excludes everything in this directory except this README, as well as common wallet and private-key file extensions.

The Python connection helper safely extracts the ZIP into an operating-system temporary directory for the duration of a command and removes the extracted files when the command finishes.
