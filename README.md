<h1 align="center">Knack II — Native PC Port</h1>
<p align="center"><strong>An independent, experimental native port of Knack II for Windows and Linux (x86-64).</strong></p>
<p align="center">
  <a href="https://github.com/Hyant4/Knack-II-pc-port/releases/latest"><img src="https://img.shields.io/badge/release-v0.24.0-0969da?style=flat-square" alt="Release v0.24.0" /></a>
  <img src="https://img.shields.io/badge/Windows-x64-555?style=flat-square" alt="Windows x64" />
  <img src="https://img.shields.io/badge/Linux-AppImage%20experimental-555?style=flat-square" alt="Linux experimental" />
  <img src="https://img.shields.io/badge/Vulkan-1.3%2B-555?style=flat-square" alt="Vulkan 1.3+" />
  <a href="https://buymeacoffee.com/hyant4"><img src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-FFDD00?style=flat-square&logo=buymeacoffee&logoColor=000000" alt="Support on Buy Me a Coffee" /></a>
</p>
<p align="center"><strong><a href="https://github.com/Hyant4/Knack-II-pc-port/releases/latest">Download the latest release</a></strong> · <a href="RELEASE-NOTES.md">Release notes for 0.24.0</a> · <a href="https://github.com/Hyant4/Knack-II-pc-port/issues">Report an issue</a></p>
<p align="center"><strong>English</strong> · <a href="README.pt-BR.md">Português (Brasil)</a></p>

<p align="center">
  <img src="docs/screenshots/knack-ii-title-screen.png" alt="Knack II title screen running on the PC port" width="48%" />
  <img src="docs/screenshots/knack-ii-combat.png" alt="Knack II gameplay on the PC port" width="48%" />
</p>

[简体中文使用指南](docs/GUIA_ZH_CN.md)

**[Downloads publicados](https://github.com/Hyant4/Knack-II-pc-port/releases/latest)** ·
[Notas da V0.18](RELEASE-NOTES.md) · [Créditos e licenças](docs/CREDITS.md)

O jogo não acompanha o pacote. Use seu próprio dump completo de **CUSA08014
01.00 ou 01.01**, ou **CUSA07670 01.01**, e driver com **Vulkan 1.3+**.
A base americana 01.00 não exige update. O código também inclui um perfil
experimental para **CUSA08096 01.01** (edição chinesa), pendente de teste com
o dump real. A validação confere região, versão, executáveis e módulos.
Outros dumps reconhecidos de Knack II podem abrir em modo experimental, com
aviso de compatibilidade ainda não verificada.
[Compatibilidade e evidências](docs/COMPATIBILIDADE_REGIONAL.md).

- **Linux support:** native launcher and runtime, plus an experimental x86-64 AppImage.
- **Windows installation tools:** extract a base-game `.pkg` and install an update `.pkg` from the launcher's **Installation** tab, with validation, update backup and restore.
- **US base version 01.00:** runs through the normal launcher workflow without requiring the 01.01 update.
- **More GPU compatibility work:** interpolation fallback for GPUs without native barycentric support; additional graphics diagnostics; GTX 1060 performance and experimental RX 580 presets.
- **More graphics control:** toggle native antialiasing independently of FSR and internal rendering resolution.
- **Better multilingual errors:** more launcher errors and messages now follow the selected interface language (Portuguese, English or Russian). Some messages may still be untranslated.
- **Optional audio path:** firmware-backed NGS2 via `--firmware-ngs2` with a module supplied by the user; HLE remains the default.

Existing features include independent window/internal resolutions, native QHD/4K rendering, FSR, experimental ultrawide, local two-player co-op, controller guide, shader preloading and validated direct launch.

See the [v0.18 release](https://github.com/Hyant4/Knack-II-pc-port/releases/tag/knack2-Version-0.18) for details and limitations.

## Download & set up

### Windows (x64)

1. Download `Knack-II-Windows-x64-V0.24.0.zip` from [Releases](https://github.com/Hyant4/Knack-II-pc-port/releases/latest) and extract the **entire ZIP into a new folder**.
2. Launch **`Knack II.exe`** (do not run it from inside the ZIP). Python, Qt and the required runtime are bundled; you do not need to install Python or MSYS2.
3. Select the folder of your extracted game containing `eboot.bin`, `game.elf`, `sce_sys` and `sce_module`.
4. Click **Validate**, configure your preferences and click **Play**.

**Need to extract your own PKG?** Use **Installation → Extract base game (.pkg)**. The files are extracted **beside the selected PKG**, without overwriting an existing installation. **Installation → Install update (.pkg)** includes version/region checks and update backup/restore. See the [PKG extraction guide](docs/EXTRACAO_PKG_BASE.md) (Portuguese).

After the first setup, **`Play Knack II.exe`** can launch using saved preferences while retaining installation validation. For a shortcut, Steam or another frontend, `"Knack II.exe" --play` does the same; on Linux, pass `--play` to the AppImage. The launcher stays hidden and closes with the game; its window only appears when something needs your attention, such as the first setup or an error.

The keyboard works without a controller; keys are listed in **Settings → Controls**. The mouse is off by default: enable **Mouse on right stick** there. It sends right-stick input, which may trigger dodges; it is not a free camera.

### Linux (experimental, x86-64)

Download `Knack-II-x86_64-0.24.0.AppImage` from [Linux AppImage](https://github.com/Hyant4/Knack-II-pc-port/releases/tag/knack2-Version-0.24.0), then run:

```bash
chmod +x Knack-II-x86_64-0.24.0.AppImage
./Knack-II-x86_64-0.24.0.AppImage
```

Without FUSE, use `./Knack-II-x86_64-0.24.0.AppImage --appimage-extract-and-run`.

**Linux requirements:** Vulkan 1.3+ and **glibc 2.43+**. This AppImage is built on Ubuntu 26.04; it does **not** bundle glibc or graphics drivers and does not support older-glibc systems. Linux Mint compatibility has not been certified. The Linux package opens the launcher but **does not include the Windows PKG extractor**: select your own already-extracted game dump.

See the [Linux development guide](docs/DESENVOLVIMENTO_LINUX.md) and [AppImage notes](docs/APPIMAGE_LINUX.md).

## Supported game versions

| Region | Title ID | Game version | Status |
| --- | --- | --- | --- |
| US | `CUSA08014` | `01.00` | Supported; update not required |
| US | `CUSA08014` | `01.01` | Supported |
| Europe | `CUSA07670` | `01.01` | Supported |

**Europe 01.00 is outside the supported profiles.** In the listed profiles, executables with unknown hashes can be launched after structural checks and an unverified-version warning. See the [validation policy](docs/VALIDACAO_DE_VERSOES.md). Do not mix updates from different regions. All builds require a GPU driver supporting **Vulkan 1.3+**.

For details, see [regional compatibility and validation evidence](docs/COMPATIBILIDADE_REGIONAL.md).

## Settings, saves & troubleshooting

- The launcher lets you configure rendering resolution, FSR, antialiasing, experimental ultrawide and local co-op. The GTX 1060 preset targets performance; the RX 580 compatibility preset is **experimental**, with optional barrier merging **disabled by default**. It is **not** a confirmed universal fix for `Device lost`.
- Choose your preferred launcher language in the interface. Additional error messages and installation prompts are localized, helping English-speaking users avoid Portuguese-only errors.
- Saves and preferences live **outside** the extracted package:
  - **Windows:** `%LOCALAPPDATA%\KnackII-PC`
  - **Linux:** `$XDG_DATA_HOME/knack-ii-pc` or `~/.local/share/knack-ii-pc`
- On Windows, the launcher offers new versions and installs them for you. To update by hand, or on Linux, extract the new release to **another folder**, keep your user data and validate the game installation again. **You do not need to delete caches.**
- If something fails, open **Logs & Diagnostics**, then [submit an issue](https://github.com/Hyant4/Knack-II-pc-port/issues) with your GPU, OS, game region/version, steps to reproduce and relevant sanitized logs. Remove personal paths before sharing; do not upload game files, firmware or memory dumps.

**Compatibility note:** automated tests and successful launcher startup are not proof of full-campaign support on every GPU. Linux and hardware-specific fixes remain experimental.

## Credits & development

This port builds on [HayatoG/iss_pc](https://github.com/HayatoG/iss_pc) and includes a graphics backend derived from [shadPS4](https://github.com/shadps4-emu/shadPS4). Thanks to **SkippySteve** for the Linux contributions in [PR #19](https://github.com/Hyant4/Knack-II-pc-port/pull/19), with original commits preserved.

[Full credits, provenance & licenses](docs/CREDITS.md) · [Build on Windows](docs/DESENVOLVIMENTO_WINDOWS.md) · [Build on Linux](docs/DESENVOLVIMENTO_LINUX.md)

This project is not affiliated with Sony. Knack II and its assets belong to their respective owners.

If you would like to support continued development: [Buy Me a Coffee](https://buymeacoffee.com/hyant4).
