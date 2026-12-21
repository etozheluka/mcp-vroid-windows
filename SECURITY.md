# Security policy

## Reporting a vulnerability

Please **don't open a public issue**. Report it privately through
**[Security → Report a vulnerability](https://github.com/etozheluka/mcp-vroid-windows/security/advisories/new)**.

Include what an attacker could do, the steps to reproduce, and the version or
commit you tested.

## Supported versions

Only the latest commit on `main` gets fixes.

## Scope

This server sends real mouse and keyboard input to your desktop and saves
screenshots to disk (see [Security](README.md#security) in the README). In
scope, for example:

* input reaching a window that isn't VRoid Studio
* a file written outside the chosen path, or an existing file overwritten
* captures or exports written somewhere other than the configured folders

Bugs in VRoid Studio, Tesseract or the MCP client go to their own projects.
