# RealmsLauncher releases

## Creating a stable release

1. Merge the release-ready changes into `main`.
2. Create and push a tag in `MAJOR.MINOR.PATCH` format, such as `11.0.4`.
3. The `Build Application and Make Release` workflow builds the supported platform matrix.
4. The workflow creates a draft GitHub release, uploads the installers and archives, generates the macOS Sparkle appcasts, and publishes the release only after those steps succeed.

A manual release can be started from **Actions → Build Application and Make Release**, but the workflow only publishes when dispatched from `main`. The direct build workflow also rejects release creation from feature branches.

## Required macOS update-signing secret

Before the first signed macOS release, configure the repository Actions secret:

- `SPARKLE_ED25519_KEY`: a PEM-encoded Ed25519 private signing key.

Keep the private key in GitHub Actions secrets. Never commit it, put it in a workflow file, or paste it into an issue or pull request. The macOS build derives the public key from this secret and embeds that public key in the app. The packaging action signs each macOS update archive. The release workflow derives the matching public key again, cryptographically verifies both Ed25519 signatures, checks the archive sizes, and generates the architecture-specific appcasts. The appcast minimum OS version is read from the packaged app's Info.plist rather than hard-coded.

The macOS updater follows the latest **stable** GitHub release. Pre-releases are published separately and are not offered through the stable `releases/latest` update feed. The universal macOS preset does not currently enable Sparkle because it needs a universal feed strategy.

## Optional Winget publishing

Winget publishing remains disabled until the RealmsLauncher manifest is accepted into `winget-pkgs`. After that:

- Set the repository Actions variable `WINGET_PACKAGE_ID` to the accepted RealmsLauncher package identifier.
- Set the repository Actions secret `WINGET_TOKEN` to a token permitted to submit the package update.

The workflow only runs for stable releases and deliberately does not publish under PrismLauncher's package identifier.

## Local and CI builds

Ordinary builds do not require the Sparkle signing secret. Without it, macOS update support remains disabled in that build. Release builds fail early if the signing secret is missing, rather than publishing an unsigned or unverifiable update feed.
