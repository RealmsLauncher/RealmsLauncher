# Sandboxing Design (RealmsLauncher)

**Status:** Design / early implementation  
**Branch:** `feature/sandboxing`  
**Goal:** Prevent malicious mods from reading sensitive user data (tokens, cookies, SSH keys, other launcher accounts, etc.) while remaining usable for normal Minecraft play.

## Constraints (locked)

- Cross-platform: Windows, Linux, macOS
- No administrator / root required for normal operation
- Fail closed when the sandbox cannot be established
- Must not be a false sense of security
- Own implementation (not a blind copy of Modrinth’s crate)
- Integration point: `LauncherPartLaunch::executeTask()` → process start

## Architecture

```
launcher/sandbox/
  Sandbox.hpp / Sandbox.cpp       // public facade used by launch code
  SandboxConfig.hpp               // paths, capabilities, toggles
  ISandboxBackend.hpp             // platform interface
  backends/
    LinuxBubblewrap.hpp/.cpp      // first implementation
    WindowsAppContainer.hpp/.cpp
    MacOSSeatbelt.hpp/.cpp
    NullBackend.hpp/.cpp          // explicit no-op with loud logging
```

### Public flow

1. Launch code builds a `SandboxConfig` (instance dir, Java home, natives, libraries, optional allowlist).
2. `Sandbox::create(config)` picks the platform backend.
3. Backend prepares the restricted environment.
4. Launch code asks the sandbox to start the process (or falls back with a clear error).
5. After start, optional verification that the process is actually restricted.

### Path policy (default deny outside granted set)

Always granted (read/write as appropriate):
- Instance directory
- Java runtime directory
- Natives directory
- Libraries / classpath jars that the launcher already resolved

Never granted by default:
- `~/.config`, `~/.local/share`, browser profiles, Discord, other launchers
- SSH / GPG keys
- Arbitrary user home contents

Optional user-controlled allowlist (Downloads, Documents, custom folders).

### Platform notes

**Linux (first)**  
- Prefer `bwrap` (bubblewrap).  
- No root required when configured correctly.  
- Clear error if `bwrap` is missing.  
- Keep network, input devices, and necessary `/dev` nodes available so the game stays playable.

**Windows**  
- AppContainer.  
- Capability SIDs + filesystem virtualization.  
- Must not require elevation for the game process.

**macOS**  
- Seatbelt profile.  
- Restrict filesystem while keeping the game functional.

## Settings

- Global default: off initially (same conservative approach Modrinth took)
- Per-instance override
- Warning when disabling after it has been enabled

## Safety checks

- Backend availability check at launch time
- Log the granted path set
- Prefer fail-closed over silent degradation
- Future: post-start verification where the platform allows it

## Implementation order

1. Abstraction + Null backend + design docs (this file)
2. Linux bubblewrap backend
3. Hook into `LauncherPartLaunch`
4. Settings UI + instance option
5. Windows AppContainer
6. macOS Seatbelt
7. Hardening + tests + documentation

## Non-goals (for now)

- Full network isolation
- Blocking all possible side-channel escapes
- Replacing OS security models with a custom one

This is a layered defense on top of content review and user caution, not a complete security boundary against a determined local attacker with other privileges.
