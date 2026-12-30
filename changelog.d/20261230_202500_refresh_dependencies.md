---
bump: patch
---

### Fixed
- Restore a shared Python resolution, keep CodeQL steps on one revision and apply the Dependabot cooldown to hooks and vcpkg.
- Keep terminal color codes out of GitHub API data so the status gate can identify hosted runner shortages.

### Changed
- Refresh CI tools and actions, use Secretlint's bundled rules and replace the local Benchmark port with the upstream vcpkg port.
