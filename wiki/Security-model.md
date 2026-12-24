# Security model

Recipes are executable and untrusted until reviewed. Pull Request CI never executes contributor build scripts. The build workflow is manually triggered from the default branch and requires bubblewrap. Read docs/security.md and docs/building.md before building packages.
