# Security and responsible publication

LaunchGuard: Proof of Rug Making does not require a visitor wallet connection. API requests are made by the server; keys must not be embedded in browser content.

**Never commit:** production `.env` files, `.jupiter-key`, API credentials, SSH material, private server configuration, database snapshots, transaction logs or other sensitive data.

The public source repository and production server are separate. Deployment credentials remain private.

Please report security issues privately to the repository owner rather than publishing exploitable details in an issue.
