# ISO Forger X — Hard Limits

> **Read this first.** This page exists so nobody — including us — oversells what this tool can do.

## The hard truth: there is no zero-cost Windows

A real Windows system running inside any program **must** use the host machine's CPU and RAM. There is no way around this. Any tool, tutorial or video that promises a full Windows running "without using any resources", "with 0 MB of RAM" or "for free inside the browser" is either:

- running a **simulation** (pictures of a desktop, not a real OS), or
- running a real VM/emulator and **hiding** the resource cost, or
- running Windows on **someone else's server** (cloud), which still costs resources — just not yours.

ISO Forger X does **not** claim otherwise. It is honest about which of its three modes costs what.

## What ISO Forger X actually does

### (a) ISO inspection and editing — almost no resources

Opening an ISO, listing its contents, checking which programs are inside `install.wim`, and rebuilding a modified ISO are **file operations**, not booting an OS.

- Reading the ISO9660 filesystem and parsing the WIM image catalog uses a few dozen MB of RAM at most, briefly, while parsing.
- No Windows code executes. Nothing boots. Nothing runs in the background.
- This is the mode ISO Forger X uses by default, and it is the only mode that is genuinely cheap.

### (b) SIMULATED preview — zero OS cost, because nothing real runs

The "Run" / preview button shows a **mock desktop**: an animated, scripted simulation of what the modified system *would* look like after installation (Start menu, desktop icons, removed apps absent from the list).

- It is clearly labelled **SIMULATION** everywhere it appears.
- No Windows kernel, no drivers, no real programs execute.
- It cannot run your programs, open your files, or prove that a real install will work. It only shows the *intended result* of your edits.
- Cost: the same as any small desktop app rendering a window.

### (c) Optional QEMU test-boot — real, and therefore expensive, with a strict cap

If you want to actually boot the modified ISO, ISO Forger X can launch it in **QEMU** — a real virtual machine. That means:

- It **does** use host CPU and RAM, like any VM. There is no way to avoid it.
- RAM is **adjustable: 1 / 2 / 4 / 8 GB, 2 GB by default, 8 GB maximum**. Pick the amount in the "RAM do teste" selector next to the Test boot button — ISO Forger X lets the test VM stretch, it does not lock it at 1 GB.
- More RAM selected = more host RAM used while the test VM runs. The 8 GB ceiling is a maximum, not a free lunch: an 8 GB test VM needs 8 GB of real host RAM for as long as it runs.
- The test-boot is optional, slow on weak machines, and intended only to verify that the ISO boots and the installer starts. It is not a way to "use Windows for free".
- If your machine has 4 GB of RAM total, do not pick 8 GB — a 2 GB VM will leave you with ~2 GB. Plan accordingly.

| Mode | Real Windows running? | Host CPU/RAM used? | What it proves |
|---|---|---|---|
| ISO inspection / editing | No | Negligible (file I/O only) | What's inside the ISO, what was removed |
| Simulated preview | No — mock desktop | Negligible (UI only) | What the result should look like |
| QEMU test-boot | **Yes** | **Yes — up to the RAM you pick (1–8 GB)** | That the ISO actually boots |

## Other hard limits

- **Removing AppX / built-in apps from `install.wim` needs real tooling:** on Windows, DISM (`dism /Mount-Wim` + `/Remove-ProvisionedAppxPackage`); on Linux, `wimlib-imagex`. ISO Forger X shells out to one of these — it does not reimplement WIM servicing. If neither is installed, removal of provisioned apps is unavailable and ISO Forger X says so instead of pretending.
- **64-bit programs never run on 32-bit Windows XP.** A 64-bit binary requires a 64-bit OS. No compatibility layer, shim or "patch" changes this. ISO Forger X will refuse to inject 64-bit software into a 32-bit image and will tell you why.
- **Windows XP support ended on 8 April 2014.** No security updates have shipped since. XP images can be inspected and (where technically possible) edited, but ISO Forger X will never present XP as a safe, supported target, and it will not help bypass activation or licensing.
- **Rebuilding a bootable ISO needs a real ISO builder:** `oscdimg` (Windows ADK) or `xorriso`/`genisoimage` (Linux). Without one, ISO Forger X can prepare the file tree but cannot produce a bootable `.iso`.
- **Removing the wrong component breaks the install.** The presets only remove items known to be safe to remove for that Windows version. Custom removals are your responsibility; always test-boot (mode c) before installing on real hardware.
- **Licensing is yours.** Modifying a Windows ISO does not change its license. You still need a valid Windows license to install and use it. ISO Forger X contains no Windows code and ships no Microsoft files.

## Summary

> Editing an ISO is cheap. Pretending to run Windows is cheap. Actually running Windows costs real CPU and RAM — always, in every tool, including this one. ISO Forger X is built around that fact instead of hiding it.
