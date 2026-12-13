# Changelog

[Italian](CHANGELOG.md) · [English](CHANGELOG_EN.md)

## 0.1.18 · December 13, 2026

- Completed static UI translations for tools, brushes, selection, wand, video, dialogs and messages in all 11 languages; added a test that checks catalog coverage.
- Added the brush library, importable and editable presets, segmented brushes, dynamics, color combinations, gradients and stroke stabilization.
- Added copyable layer styles, project history archives, fill gradients, more export formats, and improvements to Puppet Warp and panels.
- Registered the app to open common image formats and added the app badge to thumbnails when AutomAzioneHC is selected as the handler; Windows' default-app choice remains under the user's control.

## 0.1.17 · December 4, 2026

- Completed remaining translations in the Donate window, tooltips, component descriptions, context menus and compact toolbar.
- History stays visible in the main toolbar; Properties and Selection tabs use full labels in all languages.
- Generated frame and panel labels follow the selected language; the AutomAzioneHC product name remains unchanged.
- The uninstaller restores the chosen language, and the initial language picker is translated in all 11 languages.
- Added bilingual guides for maintaining translations and building/publishing the Release variant.

## 0.1.16 · December 4, 2026 · test candidate

- Completed localization of the “Copy Full Layers” menu item and installer error and uninstall messages in all 11 languages.
- The Start menu uninstall shortcut follows the selected language and is also cleaned up when upgrading an older installation.
- This is not a public release. Test the installer before publication.

## 0.1.15 · December 4, 2026 · test candidate

- Completed localization of history entries, image-folder lists, file-dialog filters and text drawn on the canvas.
- Localized context menus, Liquify and AI-tool descriptions, docking previews and tabs; window titles now follow language changes.
- The AutomAzioneHC product name remains unchanged in every language.
- Changing the app language also updates existing canvas labels; user file names, layer names and project content remain unchanged.
- This candidate is not a public release. Test the installer before publication.

## 0.1.14 · December 4, 2026 · test candidate

- Added language selection during setup and from the **Language** menu: Italian, English, Simplified Chinese, Hindi, Spanish, Arabic, French, Bengali, Brazilian Portuguese, Indonesian and Urdu.
- Fixed setup language selection so it applies from the first installer screen and is also saved for the app interface.
- Translated the main setup and uninstall screens into Bengali and Urdu; uncommon NSIS messages may use English.
- The language preference is saved per user; file names, layer names and project content are not translated.
- Localized the guide, shortcuts and command palette; search accepts both Italian source text and the displayed translation.
- Added right alignment for text fields and help text in Arabic and Urdu.
- Added English GitHub documentation alongside the Italian files.
- This candidate is not a public release. The installer must be tested before publication.

## 0.1.13 · December 3, 2026

- Added the purple **☕ Donate** button to the action bar. It opens a large window with a prominent PayPal QR code, a clickable link and the full support message.

## 0.1.12 · December 3, 2026

- Added a notice to the generation and structural-edit windows: generative AI features have not yet been thoroughly tested and may have issues.
- Added tools for moving selections and selected pixels beyond the canvas boundaries, with undo and redo support.
- Generative models remain optional and are not included with the installer. End-to-end generative workflows have not been tested.

## 0.1.11 · December 3, 2026

- Added moving selections beyond the canvas and the **Move Selected Pixels** tool.
- The installer was built but not published as a separate release.
