# Enyutech Curated Payloads — Watched Payloads Documentation

> **Auto-generated file:** Maintained automatically by `scripts/sync_payloads.py` and `.github/workflows/sync.yml`.
> Stays strictly in sync with [`sources.json`](./sources.json) and [`payloads.json`](./payloads.json) whenever upstream releases update or watched sources change.

**Total Watched Payloads:** 20

## Summary Table

| Payload | Version | Description | Last Updated | Source | Direct Download |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **ps5upload** | `v13.1.16` | Fast, reliable transfers from your computer or phone to your PS5 (requires companion app) | `2026-12-08` | [Source](https://github.com/phantomptr/ps5upload/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5upload_v13.1.16.elf) |
| **PS5SX3 Installer (Fast)** | `TB24.1` | Speed-optimized build installer and auto-updater for PS5SX3 (RPCS3 PS3 emulator for PS5), compiled for higher performance; tracks the fast update channel | `2026-12-06` | [Source](https://ps5sx3-updates.ps5sx2.workers.dev/latest-fast.json) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5sx3-installer-fast_TB24.1.elf) |
| **PS5SX3 Installer** | `TB24.1` | Standard build installer and auto-updater for PS5SX3 (RPCS3 PS3 emulator for PS5); run to install or switch back from the Fast build | `2026-12-06` | [Source](https://ps5sx3-updates.ps5sx2.workers.dev/latest.json) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5sx3-installer_TB24.1.elf) |
| **PS5 Backup Center** | `v3.3.0` | Back up, compare, sync, and install PS5 games, saves, apps, and DLC across PS5s, USB, NAS, and browser | `2026-12-05` | [Source](https://github.com/consolecenterstudio/ps5-backup-center/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-backup-center_v3.3.0.elf) |
| **kstuff-ng** | `v1.04` | Next-generation kstuff payload for jailbroken PS5 consoles (FW 1.00-13.60) | `2026-12-04` | [Source](https://github.com/EchoStretch/kstuff-ng/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/kstuff-ng_v1.04.elf) |
| **Tailscale** | `v0.7.6` | Tailscale for jailbroken PS5: reach your console over your tailnet for Remote Play or Moonlight/Sunshine | `2026-12-02` | [Source](https://github.com/holdmysocks/ps5-tailscale/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-tailscale_v0.7.6.elf) |
| **PS5 Medic** | `v0.6.3` | System check-up, plain-language diagnosis, and safe repair app with backup and undo for jailbroken PS5 | `2026-12-01` | [Source](https://github.com/strongt1me/ps5-medic-ui-tool/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-medic_v0.6.3.elf) |
| **RecompStore** | `v3.0.0` | Homebrew app store for jailbroken PS5: installs and updates recompiled game ports, emulators, apps, and tools | `2026-11-30` | [Source](https://github.com/elripalda/RecompStore/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/recompstore_v3.0.0.elf) |
| **PS5SX2 Installer** | `vk-285-355` | Installer and auto-updater payload for PS5SX2 (native Vulkan PCSX2 port for PS5) | `2026-11-29` | [Source](https://github.com/Swordpdf/PS5SX2/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5sx2-installer_vk-285-355.elf) |
| **PS5SX2 Helper** | `vk-285-355` | Runtime helper payload for PS5SX2 (native Vulkan PCSX2 port); pair with PS5SX2 Installer in Autoload | `2026-11-29` | [Source](https://github.com/Swordpdf/PS5SX2/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5sx2-helper_vk-285-355.elf) |
| **PrefBar** | `v0.3.1` | On-screen performance overlay: FPS, CPU/GPU usage, temperatures, fan speed, and memory | `2026-11-24` | [Source](https://github.com/X1NONs/PrefBar/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/prefbar_v0.3.1.elf) |
| **elfldr** | `v0.28` | An ELF loader for jailbroken PS5s that accepts payloads on port 9021 | `2026-11-19` | [Source](https://github.com/ps5-payload-dev/elfldr/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/elfldr_v0.28.elf) |
| **ShadowMountPlus** | `1.7beta12` | Automated background auto-mounter for PS5 game backups from internal or external storage | `2026-11-08` | [Source](https://github.com/drakmor/ShadowMountPlus/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/shadowmountplus_1.7beta12.elf) |
| **PS5 Thermal Doctor** | `v0.2.3` | Background cooling health monitor comparing fan speed, temperature, and power against console baseline | `2026-11-07` | [Source](https://github.com/Jlozde/PS5-Thermal-Doctor/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-thermal-doctor_v0.2.3.elf) |
| **PS5 Themes (Stop)** | `v1.80` | Cleanly stops the PS5 Themes overlay daemon and restores the stock PS5 home screen | `2026-10-30` | [Source](https://github.com/Blaze414/ps5-theme/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-theme-stop_v1.80.elf) |
| **PS5 Themes** | `v1.80` | Custom read-only home-screen themes (backgrounds, icons, sounds, fonts, and home music) with web UI | `2026-10-30` | [Source](https://github.com/Blaze414/ps5-theme/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-theme_v1.80.elf) |
| **PS5 Discord RPC** | `v2` | Console-native Discord Rich Presence & Voice Chat daemon with web dashboard (port 6767) | `2026-10-24` | [Source](https://github.com/itsthepoopooman/ps5-discord-rpc/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-discord-rpc_v2.elf) |
| **nanoDNS** | `0.4` | Local DNS proxy server for PS5 | `2026-09-20` | [Source](https://github.com/drakmor/nanoDNS/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/nanodns_0.4.elf) |
| **ps5-linux-loader** | `v2.5` | Linux payload implementing HV exploits to run a custom bootloader | `2026-09-05` | [Source](https://github.com/ps5-linux/ps5-linux-loader/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-linux-loader_v2.5.elf) |
| **BackPork** | `0.1` | Lets you sideload system libraries into PS5 games | `2026-04-30` | [Source](https://github.com/BestPig/BackPork/releases) | [Download `.elf`](https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/backpork_0.1.elf) |

---

## Detailed Payload Reference

### System & Jailbreak

#### kstuff-ng (`v1.04`)

Next-generation kstuff payload for jailbroken PS5 consoles (FW 1.00-13.60)

- **Payload ID:** `kstuff-ng`
- **Author:** `EchoStretch`
- **Version:** `v1.04`
- **Last Updated:** `2026-12-04`
- **Mirrored Filename:** `kstuff-ng_v1.04.elf`
- **SHA-256 Checksum:** `e026e08c000faba8a9efc22e37380f689f4978133ed2bfaff7f2f7d863bb0d00`
- **Source Repository:** https://github.com/EchoStretch/kstuff-ng/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/kstuff-ng_v1.04.elf
- **Upstream Release Asset:** https://github.com/EchoStretch/kstuff-ng/releases/download/v1.04/kstuff.elf

### Loaders

#### elfldr (`v0.28`)

An ELF loader for jailbroken PS5s that accepts payloads on port 9021

- **Payload ID:** `elfldr`
- **Author:** `ps5-payload-dev`
- **Version:** `v0.28`
- **Last Updated:** `2026-11-19`
- **Mirrored Filename:** `elfldr_v0.28.elf`
- **SHA-256 Checksum:** `66968bae6159d8fb06125fcd43fb99cf64d6bfdf730c70f37a6f5d056ff63458`
- **Source Repository:** https://github.com/ps5-payload-dev/elfldr/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/elfldr_v0.28.elf
- **Upstream Release Asset:** https://github.com/ps5-payload-dev/elfldr/releases/download/v0.28/elfldr-ps5.elf

#### ps5-linux-loader (`v2.5`)

Linux payload implementing HV exploits to run a custom bootloader

- **Payload ID:** `ps5-linux-loader`
- **Author:** `ps5-linux`
- **Version:** `v2.5`
- **Last Updated:** `2026-09-05`
- **Mirrored Filename:** `ps5-linux-loader_v2.5.elf`
- **SHA-256 Checksum:** `9fc48733077145d1d204a4c9cdb879baaab1e711a604dd73af0dd4a807d6bc49`
- **Source Repository:** https://github.com/ps5-linux/ps5-linux-loader/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-linux-loader_v2.5.elf
- **Upstream Release Asset:** https://github.com/ps5-linux/ps5-linux-loader/releases/download/v2.5/ps5-linux-loader.elf

### Games

#### PS5SX3 Installer (Fast) (`TB24.1`)

Speed-optimized build installer and auto-updater for PS5SX3 (RPCS3 PS3 emulator for PS5), compiled for higher performance; tracks the fast update channel

- **Payload ID:** `ps5sx3-installer-fast`
- **Author:** `Swordpdf`
- **Version:** `TB24.1`
- **Last Updated:** `2026-12-06`
- **Mirrored Filename:** `ps5sx3-installer-fast_TB24.1.elf`
- **SHA-256 Checksum:** `7a8824d0109de8a15ff9cbe1ea56a61412983f9beec435a2f098113a58643ce4`
- **Source Repository:** https://ps5sx3-updates.ps5sx2.workers.dev/latest-fast.json
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5sx3-installer-fast_TB24.1.elf
- **Upstream Release Asset:** https://ps5sx3-updates.ps5sx2.workers.dev/builds/PS5SX3-TB24.1-fast.zip

#### PS5SX3 Installer (`TB24.1`)

Standard build installer and auto-updater for PS5SX3 (RPCS3 PS3 emulator for PS5); run to install or switch back from the Fast build

- **Payload ID:** `ps5sx3-installer`
- **Author:** `Swordpdf`
- **Version:** `TB24.1`
- **Last Updated:** `2026-12-06`
- **Mirrored Filename:** `ps5sx3-installer_TB24.1.elf`
- **SHA-256 Checksum:** `906fe2373a513702e573e7d1a1ecdeb875b6e7f62366580f413db0a2415cda2c`
- **Source Repository:** https://ps5sx3-updates.ps5sx2.workers.dev/latest.json
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5sx3-installer_TB24.1.elf
- **Upstream Release Asset:** https://ps5sx3-updates.ps5sx2.workers.dev/builds/PS5SX3-TB24.1.zip

#### RecompStore (`v3.0.0`)

Homebrew app store for jailbroken PS5: installs and updates recompiled game ports, emulators, apps, and tools

- **Payload ID:** `recompstore`
- **Author:** `elripalda`
- **Version:** `v3.0.0`
- **Last Updated:** `2026-11-30`
- **Mirrored Filename:** `recompstore_v3.0.0.elf`
- **SHA-256 Checksum:** `daa791f5cec0db4f259f30f5d8f951619deaf029acf5a656c1786d8427b35345`
- **Source Repository:** https://github.com/elripalda/RecompStore/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/recompstore_v3.0.0.elf
- **Upstream Release Asset:** https://github.com/elripalda/RecompStore/releases/download/v3.0.0/RecompStore-Installer.elf

#### PS5SX2 Installer (`vk-285-355`)

Installer and auto-updater payload for PS5SX2 (native Vulkan PCSX2 port for PS5)

- **Payload ID:** `ps5sx2-installer`
- **Author:** `Swordpdf`
- **Version:** `vk-285-355`
- **Last Updated:** `2026-11-29`
- **Mirrored Filename:** `ps5sx2-installer_vk-285-355.elf`
- **SHA-256 Checksum:** `efdec4f8d968ef4a7c1880e75d26b96d212a042a6c208de46f0a859609f6224c`
- **Source Repository:** https://github.com/Swordpdf/PS5SX2/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5sx2-installer_vk-285-355.elf
- **Upstream Release Asset:** https://github.com/Swordpdf/PS5SX2/releases/download/vk-285-355/PS5SX2Installer.elf

#### PS5SX2 Helper (`vk-285-355`)

Runtime helper payload for PS5SX2 (native Vulkan PCSX2 port); pair with PS5SX2 Installer in Autoload

- **Payload ID:** `ps5sx2-helper`
- **Author:** `Swordpdf`
- **Version:** `vk-285-355`
- **Last Updated:** `2026-11-29`
- **Mirrored Filename:** `ps5sx2-helper_vk-285-355.elf`
- **SHA-256 Checksum:** `ae833a6d11002dab008a04c217f24e73cec8327101eab87d5e7bd67876e428f8`
- **Source Repository:** https://github.com/Swordpdf/PS5SX2/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5sx2-helper_vk-285-355.elf
- **Upstream Release Asset:** https://github.com/Swordpdf/PS5SX2/releases/download/vk-285-355/PS5SXHelper.elf

#### ShadowMountPlus (`1.7beta12`)

Automated background auto-mounter for PS5 game backups from internal or external storage

- **Payload ID:** `shadowmountplus`
- **Author:** `drakmor`
- **Version:** `1.7beta12`
- **Last Updated:** `2026-11-08`
- **Mirrored Filename:** `shadowmountplus_1.7beta12.elf`
- **SHA-256 Checksum:** `8755172ec9bef1bff5453ea75606e0caf7c41b5963f94f5a1087e7e8c6d9b1bd`
- **Source Repository:** https://github.com/drakmor/ShadowMountPlus/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/shadowmountplus_1.7beta12.elf
- **Upstream Release Asset:** https://github.com/drakmor/ShadowMountPlus/releases/download/1.7beta12/shadowmountplus.elf

#### BackPork (`0.1`)

Lets you sideload system libraries into PS5 games

- **Payload ID:** `backpork`
- **Author:** `BestPig`
- **Version:** `0.1`
- **Last Updated:** `2026-04-30`
- **Mirrored Filename:** `backpork_0.1.elf`
- **SHA-256 Checksum:** `d74e4cd119b2bb1fd423f2f5b1c9a7f096b3e588c753af1ab48b983d56216a52`
- **Source Repository:** https://github.com/BestPig/BackPork/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/backpork_0.1.elf
- **Upstream Release Asset:** https://github.com/BestPig/BackPork/releases/download/0.1/ps5-backpork.elf

### Networking & Servers

#### ps5upload (`v13.1.16`)

Fast, reliable transfers from your computer or phone to your PS5 (requires companion app)

- **Payload ID:** `ps5upload`
- **Author:** `phantomptr`
- **Version:** `v13.1.16`
- **Last Updated:** `2026-12-08`
- **Mirrored Filename:** `ps5upload_v13.1.16.elf`
- **SHA-256 Checksum:** `209362502fe3dc85ba5c64d83be0e75310b3bbab1b2b3fdf97a9f859eb6b5454`
- **Source Repository:** https://github.com/phantomptr/ps5upload/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5upload_v13.1.16.elf
- **Upstream Release Asset:** https://github.com/phantomptr/ps5upload/releases/download/v13.1.16/ps5upload-13.1.16.elf

#### Tailscale (`v0.7.6`)

Tailscale for jailbroken PS5: reach your console over your tailnet for Remote Play or Moonlight/Sunshine

- **Payload ID:** `ps5-tailscale`
- **Author:** `holdmysocks`
- **Version:** `v0.7.6`
- **Last Updated:** `2026-12-02`
- **Mirrored Filename:** `ps5-tailscale_v0.7.6.elf`
- **SHA-256 Checksum:** `00bfee616f4969ed8dbbb456c43111a3ceac4929148da42130498dbe3de1f66a`
- **Source Repository:** https://github.com/holdmysocks/ps5-tailscale/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-tailscale_v0.7.6.elf
- **Upstream Release Asset:** https://github.com/holdmysocks/ps5-tailscale/releases/download/v0.7.6/tailscale-0.7.6.elf

#### PS5 Discord RPC (`v2`)

Console-native Discord Rich Presence & Voice Chat daemon with web dashboard (port 6767)

- **Payload ID:** `ps5-discord-rpc`
- **Author:** `itsthepoopooman`
- **Version:** `v2`
- **Last Updated:** `2026-10-24`
- **Mirrored Filename:** `ps5-discord-rpc_v2.elf`
- **SHA-256 Checksum:** `b87c047ea9de977ff6aed1a2fbd8c06a7ca753f8db5b21d8c7a181bf853117c4`
- **Source Repository:** https://github.com/itsthepoopooman/ps5-discord-rpc/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-discord-rpc_v2.elf
- **Upstream Release Asset:** https://github.com/itsthepoopooman/ps5-discord-rpc/releases/download/v2/discord_rpc.elf

#### nanoDNS (`0.4`)

Local DNS proxy server for PS5

- **Payload ID:** `nanodns`
- **Author:** `drakmor`
- **Version:** `0.4`
- **Last Updated:** `2026-09-20`
- **Mirrored Filename:** `nanodns_0.4.elf`
- **SHA-256 Checksum:** `fcfb7d47c3b295560ea1603dc015f7c4950353ef0faca16428bd425680ef1fc5`
- **Source Repository:** https://github.com/drakmor/nanoDNS/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/nanodns_0.4.elf
- **Upstream Release Asset:** https://github.com/drakmor/nanoDNS/releases/download/0.4/nanodns.elf

### Files & Saves

#### PS5 Backup Center (`v3.3.0`)

Back up, compare, sync, and install PS5 games, saves, apps, and DLC across PS5s, USB, NAS, and browser

- **Payload ID:** `ps5-backup-center`
- **Author:** `consolecenterstudio`
- **Version:** `v3.3.0`
- **Last Updated:** `2026-12-05`
- **Mirrored Filename:** `ps5-backup-center_v3.3.0.elf`
- **SHA-256 Checksum:** `2d7b3e66f0fb05dc0ac36c743bf5cecbcf2164e175d1aafa3c59f4a82cc7826f`
- **Source Repository:** https://github.com/consolecenterstudio/ps5-backup-center/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-backup-center_v3.3.0.elf
- **Upstream Release Asset:** https://github.com/consolecenterstudio/ps5-backup-center/releases/download/v3.3.0/ps5-backup-center-3.3.0-engine.elf

### Monitoring & Debugging

#### PS5 Medic (`v0.6.3`)

System check-up, plain-language diagnosis, and safe repair app with backup and undo for jailbroken PS5

- **Payload ID:** `ps5-medic`
- **Author:** `strongt1me`
- **Version:** `v0.6.3`
- **Last Updated:** `2026-12-01`
- **Mirrored Filename:** `ps5-medic_v0.6.3.elf`
- **SHA-256 Checksum:** `8cb79439744606785a0100f4c4bdef15818bd88d806dee4ad132d97664b19fa4`
- **Source Repository:** https://github.com/strongt1me/ps5-medic-ui-tool/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-medic_v0.6.3.elf
- **Upstream Release Asset:** https://github.com/strongt1me/ps5-medic-ui-tool/releases/download/v0.6.3/ps5medic-launcher.elf

#### PrefBar (`v0.3.1`)

On-screen performance overlay: FPS, CPU/GPU usage, temperatures, fan speed, and memory

- **Payload ID:** `prefbar`
- **Author:** `X1NONs`
- **Version:** `v0.3.1`
- **Last Updated:** `2026-11-24`
- **Mirrored Filename:** `prefbar_v0.3.1.elf`
- **SHA-256 Checksum:** `b876836d4597e28e519ae6bc80df0eeceefde2e8648491c66d4983a779dff134`
- **Source Repository:** https://github.com/X1NONs/PrefBar/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/prefbar_v0.3.1.elf
- **Upstream Release Asset:** https://github.com/X1NONs/PrefBar/releases/download/v0.3.1/Prefbar_V0.3.1.elf

#### PS5 Thermal Doctor (`v0.2.3`)

Background cooling health monitor comparing fan speed, temperature, and power against console baseline

- **Payload ID:** `ps5-thermal-doctor`
- **Author:** `Jlozde`
- **Version:** `v0.2.3`
- **Last Updated:** `2026-11-07`
- **Mirrored Filename:** `ps5-thermal-doctor_v0.2.3.elf`
- **SHA-256 Checksum:** `85515c794acd32258fcfbeeef55519043f9834fce048497b957a4a6697616210`
- **Source Repository:** https://github.com/Jlozde/PS5-Thermal-Doctor/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-thermal-doctor_v0.2.3.elf
- **Upstream Release Asset:** https://github.com/Jlozde/PS5-Thermal-Doctor/releases/download/v0.2.3/ps5-thermal-doctor.elf

### Utilities & Tools

#### PS5 Themes (Stop) (`v1.80`)

Cleanly stops the PS5 Themes overlay daemon and restores the stock PS5 home screen

- **Payload ID:** `ps5-theme-stop`
- **Author:** `Blaze414`
- **Version:** `v1.80`
- **Last Updated:** `2026-10-30`
- **Mirrored Filename:** `ps5-theme-stop_v1.80.elf`
- **SHA-256 Checksum:** `90a1ee926eba4277e1ed2827191151872e4d113de0c566614db51d1b4506230c`
- **Source Repository:** https://github.com/Blaze414/ps5-theme/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-theme-stop_v1.80.elf
- **Upstream Release Asset:** https://github.com/Blaze414/ps5-theme/releases/download/v1.80/ps5-theme-stop.elf

#### PS5 Themes (`v1.80`)

Custom read-only home-screen themes (backgrounds, icons, sounds, fonts, and home music) with web UI

- **Payload ID:** `ps5-theme`
- **Author:** `Blaze414`
- **Version:** `v1.80`
- **Last Updated:** `2026-10-30`
- **Mirrored Filename:** `ps5-theme_v1.80.elf`
- **SHA-256 Checksum:** `e27473f0f5d3a9c544ed075f3f0a0e831377e0ab5e6316dce81ad732a99c04eb`
- **Source Repository:** https://github.com/Blaze414/ps5-theme/releases
- **Direct Download (Mirror):** https://github.com/enyutech/ps5-payload-repo/releases/download/payloads-mirror/ps5-theme_v1.80.elf
- **Upstream Release Asset:** https://github.com/Blaze414/ps5-theme/releases/download/v1.80/ps5-theme.elf
