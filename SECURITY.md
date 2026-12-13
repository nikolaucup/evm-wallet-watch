# Security policy

## What this tool does with your data

`evm-wallet-watch` is read only. It never asks for a private key, a
seed phrase, or signing permission, and it cannot move funds. It only
sends wallet addresses to the Blockscout instance you configure, the
same addresses anyone can look up on a public explorer. Config and
state stay on your machine unless you put them somewhere else.

If any version of this tool, or anything claiming to be this tool,
asks for a private key or seed phrase, do not enter it. That is not
this project.

## Supported versions

Only the latest release on the `main` branch receives security fixes.

## Reporting a vulnerability

Please do not open a public issue for security problems. Instead,
email the maintainer at the address on the GitHub profile of
[@nikolaucup](https://github.com/nikolaucup), or use GitHub private
vulnerability reporting on this repository if it is enabled.

Include what you found, how to reproduce it, and the impact you see.
You should get an acknowledgement within a week. Fixes are released as
soon as practical, and reporters are credited in the changelog unless
they prefer to stay anonymous.
